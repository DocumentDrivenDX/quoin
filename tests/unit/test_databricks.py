"""The App's entry point, as far as it runs without a workspace or a database."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from pathlib import Path

import httpx2 as httpx
import pytest
from batten.contracts import Actor
from batten.tether import AgentRequest
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from novirhyza_quoin import databricks, release
from novirhyza_quoin.research_agent import AGENT_ID as RESEARCH

WEB = Path(__file__).resolve().parents[2] / "web"


class Batten:
    """Stands in for the embedded host: a gate that wants a person, and one route."""

    def __init__(self) -> None:
        self.opened = False

    async def api(self, scope: Scope, receive: Receive, send: Send) -> None:
        await JSONResponse({"api": scope["path"]})(scope, receive, send)

    def gate(self, app: ASGIApp) -> ASGIApp:
        async def gated(scope: Scope, receive: Receive, send: Send) -> None:
            named = dict(scope.get("headers", []))
            if scope["type"] == "http" and b"x-forwarded-email" not in named:
                await JSONResponse({}, status_code=401)(scope, receive, send)
            else:
                await app(scope, receive, send)

        return gated

    @asynccontextmanager
    async def open(self) -> AsyncGenerator[None]:
        self.opened = True
        yield


@pytest.fixture
async def client(tmp_path: Path) -> AsyncGenerator[httpx.AsyncClient]:
    for name in (*databricks.ASSETS, "index.html"):
        source = WEB / name
        text = source.read_text() if source.exists() else "// built"
        (tmp_path / name).write_text(text)
    (tmp_path / "other.txt").write_text("not for the page")
    batten = Batten()
    app = databricks.create_app(batten, tmp_path)
    async with (
        app.router.lifespan_context(app),
        httpx.AsyncClient(
            transport=httpx.ASGITransport(app=app), base_url="https://quoin.example"
        ) as found,
    ):
        assert batten.opened
        yield found


async def test_the_page_and_the_api_are_behind_the_gate(
    client: httpx.AsyncClient,
) -> None:
    paths = ("/", "/assets/app.js", "/assets/style.css", "/api/session")
    for path in paths:
        assert (await client.get(path)).status_code == 401
    client.headers["x-forwarded-email"] = "robin@example.org"
    for path in paths:
        found = await client.get(path)
        assert found.status_code == 200, path
        if not path.startswith("/api"):
            assert found.headers["cache-control"] == "no-store"
            assert "default-src 'self'" in found.headers["content-security-policy"]
    for path in ("/assets/other.txt", "/assets/index.html", "/assets/..%2Fquoin.bab"):
        assert (await client.get(path)).status_code == 404


def test_the_bindings_are_what_engagement_qa_declares(tmp_path: Path) -> None:
    bound = databricks.bindings("workspace.example.org", "chat", 100_000)
    release.write(tmp_path, ["engagement-qa"])
    declared = json.loads((tmp_path / "capabilities.json").read_text())
    assert set(bound.hooks) == set(declared["hooks"])
    assert bound.model is not None and bound.agents is not None
    aliases = {alias["id"] for alias in declared["model"]["aliases"]}
    assert set(bound.model.aliases) == aliases
    assert {a.identity for a in bound.model.aliases.values()} == {"caller"}
    assert {a.budget.tokens for a in bound.model.aliases.values()} == {100_000}
    assert bound.agents.binding.storage is None  # the host uses its own store
    facts = {
        fact
        for agent in declared["agents"]["agents"]
        for state in agent["states"]
        for fact in state.get("when", [])
    }
    assert facts <= set(bound.agents.facts)


async def test_a_request_that_cannot_be_read_is_not_allowed() -> None:
    """Without batten PR 131 a request has no `query`, and with it an unbound one refuses."""
    agents = databricks.bindings("workspace.example.org", "chat", 100_000).agents
    assert agents is not None and agents.authorize is not None
    request = AgentRequest(
        Actor("user:robin@example.org"),
        "dispatch",
        "tool",
        agent=RESEARCH,
        session_id="s-1",
    )
    with pytest.raises((AttributeError, PermissionError)):
        await agents.authorize(request)
