"""The workspace smoke test, against the real operations and agent on the local host.

The local host has no readiness route, no token and no model scope, so those three answers come
from `Deployed` below, which gives the documented answers of batten's Databricks host.
"""

from __future__ import annotations

import asyncio
from collections.abc import AsyncGenerator

import pytest
import smoke_workspace
import uvicorn
from conftest import Quoin
from smoke_workspace import Answer, App, Smoke
from turns import Script

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]
READY = {
    "ready": True,
    "host": "running",
    "audit": "ready",
    "agent_store": "open",
    "identity": "token",
}


def model(status: str) -> Answer:
    scope = {"scope": "model-serving", "status": status}
    return Answer(200, {"purposes": {"model": scope}})


class Deployed(App):
    """The local host, with what only a deployed one answers."""

    readiness = Answer(200, READY)
    purposes = model("unknown")

    def ask(self, method: str, path: str, body: object = None) -> Answer:
        if path == "readiness":
            return self.readiness
        return (
            self.purposes if path == "credentials" else super().ask(method, path, body)
        )


class Gated(App):
    """The proxy in front of an App sends a stranger to sign in."""

    def ask(self, method: str, path: str, body: object = None) -> Answer:
        return Answer(302, None)


@pytest.fixture(scope="module")
async def served(quoin: Quoin) -> AsyncGenerator[str]:
    port = quoin.local.settings.port
    config = uvicorn.Config(
        quoin.local.asgi(), "127.0.0.1", port, lifespan="off", log_level="warning"
    )
    server = uvicorn.Server(config)
    running = asyncio.create_task(server.serve())
    while not server.started:
        await asyncio.sleep(0.02)
    yield f"http://127.0.0.1:{port}/apps/quoin"
    server.should_exit = True
    await running


def person(quoin: Quoin, url: str, name: str, kind: type[App] = Deployed) -> App:
    origin = url.removesuffix("/apps/quoin")
    cookie = f"batten_local={quoin.local.identities.login(name)}"
    return kind(url, {"cookie": cookie, "origin": origin})


async def run(smoke: Smoke) -> tuple[bool, dict[str, str]]:
    """Whether it passed, and what it said of each check."""
    lines: list[str] = []
    held = await asyncio.to_thread(smoke.run, lines.append)
    return held, {line[9:].partition(":")[0]: line for line in lines}


async def test_a_working_quoin_passes_every_check(quoin: Quoin, served: str) -> None:
    quoin.switch.model = Script(("list_documents", {"engagement_id": "eng-harbor"}))
    first, second = (person(quoin, served, name) for name in ("lead", "reviewer"))
    held, said = await run(Smoke(first, Gated(served, {}), second, pause=0.05))
    assert held, said
    assert len(said) == 11
    assert all(line.startswith("pass ") for line in said.values()), said
    everything = "\n".join(said.values())
    for hidden in ("lead", "Harbor", "eng-harbor", "batten_local"):
        assert hidden not in everything


async def test_a_run_with_one_person_says_what_it_did_not_check(
    quoin: Quoin, served: str
) -> None:
    quoin.switch.model = Script(("list_documents", {"engagement_id": "eng-harbor"}))
    first = person(quoin, served, "lead")
    held, said = await run(Smoke(first, Gated(served, {}), pause=0.05))
    assert held
    for check in ("refused document", "other people's sessions"):
        assert said[check].startswith("not run"), said


async def test_a_long_history_is_read_to_its_end(
    quoin: Quoin, served: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(smoke_workspace, "PAGE", 2)
    quoin.switch.model = Script(("list_documents", {"engagement_id": "eng-harbor"}))
    held, said = await run(
        Smoke(person(quoin, served, "lead"), Gated(served, {}), pause=0.05)
    )
    assert held, said


async def test_a_refusal_counts_only_when_the_second_person_can_read_something(
    quoin: Quoin, served: str
) -> None:
    quoin.switch.model = Script(("list_documents", {"engagement_id": "eng-harbor"}))
    first, second = (person(quoin, served, name) for name in ("lead", "guest"))
    held, said = await run(Smoke(first, Gated(served, {}), second, pause=0.05))
    assert not held
    failed = [name for name, line in said.items() if line.startswith("FAIL")]
    assert failed == ["refused document"], said


async def test_each_thing_that_is_wrong_fails_its_own_check(
    quoin: Quoin, served: str
) -> None:
    class Broken(Deployed):
        readiness = Answer(503, {**READY, "ready": False, "audit": "unavailable"})
        purposes = model("missing")

        def ask(self, method: str, path: str, body: object = None) -> Answer:
            if path == "operations/get_watch":  # the raw command answers
                return Answer(200, {"status": "succeeded", "result": {"rows": []}})
            if path == "operations/run-watch":  # the host fails, which refuses nothing
                return Answer(503, {"status": "unavailable"})
            return super().ask(method, path, body)

    quoin.switch.model = Script()  # it answers and calls no tool
    first = person(quoin, served, "lead", Broken)
    # A stranger who is let in, and a "second person" who is the first one again.
    held, said = await run(Smoke(first, first, first, pause=0.05))
    assert not held
    failed = {name for name, line in said.items() if line.startswith("FAIL")}
    assert failed == {
        "signed out",
        "readiness",
        "model scope",
        "table commands",
        "scheduled operation",
        "agent turn",
    }, said
    assert said["other people's sessions"].startswith("not run")


async def test_a_token_is_sent_over_https_only() -> None:
    with pytest.raises(SystemExit):
        App("http://quoin.example", {"authorization": "Bearer fabricated"})
