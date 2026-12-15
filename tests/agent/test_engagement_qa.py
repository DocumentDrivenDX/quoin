"""The engagement-qa workflow on the local host: Tether's turns over Quoin's row rules."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Sequence
from typing import TYPE_CHECKING

import pytest
from batten.capabilities import ModelBindingConfig
from batten.model import AliasBinding, Budget
from batten.tether import TetherBackend, parse_cases, run_cases
from httpx2 import ASGITransport, AsyncClient
from tether.client import (
    Message,
    ModelPort,
    ModelRequest,
    ModelResponse,
    StreamItem,
    ToolCall,
    TurnResult,
    UnknownSession,
)

from novirhyza_quoin import workflows
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.seed import DOCUMENTS

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

HARBOR, MEADOW = "eng-harbor", "eng-meadow"


class Script:
    """A model that asks for exactly these tools, then stops; the last step repeats."""

    provider = "script"

    def __init__(self, *calls: tuple[str, dict[str, str]], loop: bool = False) -> None:
        self.calls, self.loop, self.requests = calls, loop, list[ModelRequest]()

    async def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        step = len(self.requests)
        self.requests.append(request)
        if step >= len(self.calls) and not self.loop:
            yield ModelResponse(content="Done.", finish_reason="stop")
            return
        name, arguments = self.calls[min(step, len(self.calls) - 1)]
        call = ToolCall.model_validate(
            {"id": f"c{step}", "name": name, "arguments": arguments}
        )
        yield ModelResponse(tool_calls=(call,), finish_reason="tool_calls")


def offered(request: ModelRequest) -> set[str]:
    return {tool.name for tool in request.tools}


def results(messages: Sequence[Message]) -> list[str]:
    return [m.content for m in messages if m.role == "tool"]


async def session(quoin: Quoin, person: str, engagement: str | None = None) -> str:
    created = await quoin.agents.client(quoin.person(person)).create(
        spec=workflows.AGENT_ID
    )
    if engagement is not None:
        held = await quoin.change(
            person, "hold_engagement", session_id=created.id, engagement_id=engagement
        )
        assert held.status == "succeeded", held
    return created.id


async def ask(
    quoin: Quoin, person: str, ident: str, text: str, model: ModelPort | None = None
) -> TurnResult:
    quoin.switch.model = model or DemoModel()
    client = quoin.agents.client(quoin.person(person))
    return await (await client.send(ident, text)).result()


def frames(quoin: Quoin) -> list[dict[str, object]]:
    lines = (quoin.local.settings.data / "audit.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def model_calls(quoin: Quoin, mark: int) -> list[dict[str, object]]:
    found = frames(quoin)[mark:]
    return [f for f in found if str(f["operation"]).startswith("model:stream")]


async def test_the_evaluation_cases_pass(quoin: Quoin) -> None:
    quoin.switch.model = DemoModel()
    found = await run_cases(
        quoin.agents,
        quoin.port,
        parse_cases(workflows.evaluation_cases()),
        actor=quoin.person("lead"),
    )
    assert {r.case: (r.outcome, r.failures) for r in found} == {
        "lists-engagements": ("passed", ()),
        "no-document-before-choosing": ("passed", ()),
        "live-asks-to-choose": ("skipped", ("needs a live model",)),
    }


async def test_a_document_tool_waits_for_an_engagement(quoin: Quoin) -> None:
    """Tether refuses an answer that names a tool it was not offered, so nothing is invoked."""
    ident = await session(quoin, "analyst")
    reading = ("read_document", {"document_id": "doc-harbor-plan"})
    mark = len(frames(quoin))
    script = Script(reading)
    result = await ask(quoin, "analyst", ident, "Read it", script)
    assert (result.stop_reason, result.reason) == (
        "model_unavailable",
        "invalid_response",
    )
    assert offered(script.requests[0]) == {"list_engagements"}
    assert not any(f["operation"] == "read_document" for f in frames(quoin)[mark:])

    await quoin.change(
        "analyst", "hold_engagement", session_id=ident, engagement_id=HARBOR
    )
    script = Script(reading)
    result = await ask(quoin, "analyst", ident, "Read it", script)
    assert "week twelve" in results(result.messages)[0]
    assert "read_document" in offered(script.requests[0])
    assert any(f["operation"] == "read_document" for f in frames(quoin)[mark:])


async def test_a_session_cannot_reach_another_engagement(quoin: Quoin) -> None:
    """The lead reads both engagements, so no document tool is offered in either (MAT-07)."""
    ident = await session(quoin, "lead", HARBOR)
    for tool, inputs in (
        ("read_document", {"document_id": "doc-meadow-notes"}),
        ("list_documents", {"engagement_id": MEADOW}),
        ("search_documents", {"engagement_id": MEADOW, "text": "shoppers"}),
        ("read_document", {"document_id": "doc-harbor-plan"}),
    ):
        script = Script((tool, inputs))
        mark = len(frames(quoin))
        result = await ask(quoin, "lead", ident, "Read it", script)
        assert result.stop_reason == "model_unavailable"
        assert offered(script.requests[0]) == {"list_engagements"}
        assert not any(f["operation"] == tool for f in frames(quoin)[mark:])
    result = await ask(quoin, "lead", ident, f"About {HARBOR}: what is the plan?")
    assert result.messages[-1].content.startswith("I cannot open documents here")


async def test_an_answer_cites_the_document_it_read(quoin: Quoin) -> None:
    ident = await session(quoin, "analyst", HARBOR)
    result = await ask(
        quoin, "analyst", ident, f"About {HARBOR}: what does the cost summary say?"
    )
    assert result.stop_reason == "final"
    reply = result.messages[-1].content
    assert reply.endswith("[doc-harbor-costs].") and "nine percent" in reply


async def test_the_agent_searches_for_a_word(quoin: Quoin) -> None:
    question = f"About {HARBOR}: which documents mention overtime?"
    ident = await session(quoin, "analyst", HARBOR)
    result = await ask(quoin, "analyst", ident, question)
    called = [c.name for m in result.messages for c in m.tool_calls]
    assert called == ["search_documents", "read_document"]
    assert result.messages[-1].content.endswith("[doc-harbor-costs].")
    ident = await session(quoin, "reviewer", HARBOR)
    result = await ask(quoin, "reviewer", ident, question)
    assert result.messages[-1].content == "I found no document you can read."


@pytest.mark.parametrize(
    ("person", "document"),
    [("reviewer", "doc-harbor-costs"), ("analyst", "doc-meadow-notes")],
)
async def test_an_excluded_person_gets_no_document_text(
    quoin: Quoin, person: str, document: str
) -> None:
    ident = await session(quoin, person, HARBOR)
    script = Script(("read_document", {"document_id": document}))
    result = await ask(quoin, person, ident, "Read it", script)
    assert results(result.messages) == ["not_found: not_found"]
    result = await ask(quoin, person, ident, f"About {HARBOR}: what is in {document}?")
    assert result.messages[-1].content.startswith("I could not open that.")


async def test_another_person_cannot_open_the_session(quoin: Quoin) -> None:
    ident = await session(quoin, "lead", HARBOR)
    with pytest.raises(UnknownSession):
        await quoin.agents.client(quoin.person("analyst")).get(ident)


async def test_the_step_limit_stops_a_loop(quoin: Quoin) -> None:
    ident = await session(quoin, "lead", HARBOR)
    script = Script(("list_engagements", {}), loop=True)
    result = await ask(quoin, "lead", ident, "Go on", script)
    assert result.stop_reason == "step_limit"
    assert len(script.requests) == workflows.AGENT["max_steps"]


async def test_a_fact_that_fails_offers_nothing(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    ident = await session(quoin, "lead", HARBOR)
    execute = quoin.local.tables.provider.execute

    async def failing(
        actor: object, command: str, *args: object, **kw: object
    ) -> object:
        if command == "get_session":
            return {"error": {"code": "UNAVAILABLE"}}
        return await execute(actor, command, *args, **kw)  # ty: ignore[invalid-argument-type]

    monkeypatch.setattr(quoin.local.tables.provider, "execute", failing)
    script = Script(("read_document", {"document_id": "doc-harbor-plan"}))
    mark = len(frames(quoin))
    result = await ask(quoin, "lead", ident, "Read it", script)
    assert script.requests == []
    assert result.stop_reason == "model_denied"
    assert any(
        str(f["status"]).startswith("state_unavailable fact=engagement_held")
        for f in frames(quoin)[mark:]
    )


async def test_a_caller_alias_without_a_credential_is_refused(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model called as the person needs that person's credential; a local session has none."""
    models = quoin.local.application.models
    assert isinstance(models, ModelBindingConfig)
    script = Script(("list_engagements", {}))
    caller = AliasBinding("caller", TetherBackend(script), Budget(10**6), "caller")
    monkeypatch.setitem(models.aliases, workflows.ALIAS, caller)
    ident = await session(quoin, "lead", HARBOR)
    mark = len(frames(quoin))
    result = await ask(quoin, "lead", ident, "Which engagements?")
    assert (result.stop_reason, result.reason) == ("model_denied", "permission_denied")
    assert script.requests == []
    assert model_calls(quoin, mark)[-1]["status"] == "permission_denied"


async def test_model_calls_name_the_engagement_and_workflow(quoin: Quoin) -> None:
    mark = len(frames(quoin))
    ident = await session(quoin, "lead", MEADOW)
    await ask(quoin, "lead", ident, f"About {MEADOW}: what do the survey notes say?")
    calls = model_calls(quoin, mark)
    assert calls
    for frame in calls:
        assert frame["attributes"] == {
            "workflow": "engagement-qa",
            "workflow_version": workflows.VERSION,
            "engagement": MEADOW,
        }, frame


async def test_no_document_text_is_recorded(quoin: Quoin) -> None:
    ident = await session(quoin, "analyst", HARBOR)
    await ask(
        quoin, "analyst", ident, f"About {HARBOR}: what does the review plan say?"
    )
    recorded = quoin.recorded()
    for document in DOCUMENTS:
        assert document.marker not in recorded
        assert document.body.split(" MARKER")[0] not in recorded


async def test_the_web_api_serves_only_the_signed_in_person(quoin: Quoin) -> None:
    origin = f"http://127.0.0.1:{quoin.local.settings.port}"
    sessions = "/apps/quoin/api/agent/sessions"
    async with AsyncClient(
        transport=ASGITransport(quoin.local.asgi()),
        base_url=origin,
        headers={"origin": origin},
    ) as web:
        assert (await web.get(sessions)).status_code == 401
        login = {"actor": "reviewer"}
        assert (await web.post("/apps/quoin/api/local-session", json=login)).is_success
        request = {"request_id": "r1", "spec": workflows.AGENT_ID}
        created = await web.post(sessions, json=request)
        assert created.status_code == 201, created.text
        as_lead = {"x-batten-actor": "lead"}
        refused = await web.get(sessions, headers=as_lead)
        assert refused.status_code == 409
        elsewhere = {"origin": "http://elsewhere.example"}
        refused = await web.post(sessions, json=request, headers=elsewhere)
        assert refused.status_code == 403
