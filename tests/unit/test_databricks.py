"""The App's entry point, as far as it runs without a workspace or a database."""

from __future__ import annotations

import json
from collections.abc import AsyncGenerator, Mapping, Sequence
from contextlib import asynccontextmanager
from dataclasses import replace
from pathlib import Path
from typing import Any

import httpx2 as httpx
import pytest
from batten.capabilities import HostCapabilities
from batten.contracts import Actor, ExecutionScope, OperationOutcome
from batten.hosting.databricks.embedded import DatabricksBindings
from batten.network.egress import EgressError
from batten.network.egress.address import PUBLIC_ONLY
from batten.tether import AgentRequest
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Receive, Scope, Send

from novirhyza_quoin import (
    databricks,
    fabricated,
    limits,
    public_web,
    release,
    research,
)
from novirhyza_quoin.recorded import RecordedWeb
from novirhyza_quoin.research_agent import AGENT_ID as RESEARCH

WEB = Path(__file__).resolve().parents[2] / "web"


class Batten:
    """Stands in for the embedded host: a gate that wants a person, and one route."""

    def __init__(self) -> None:
        self.opened = False
        self.started: list[object] = []
        self.invoked: list[object] = []

    async def api(self, scope: Scope, receive: Receive, send: Send) -> None:
        await JSONResponse({"api": scope["path"]})(scope, receive, send)

    async def start_session(
        self,
        request: Request,
        agent: str,
        held: Mapping[str, Sequence[str]],
        *,
        ref: str | None = None,
    ) -> str:
        self.started.append((agent, held))
        return "s-1"

    async def invoke(
        self,
        request: Request,
        operation: str,
        inputs: dict[str, object],
        *,
        key: str | None = None,
    ) -> OperationOutcome:
        self.invoked.append((operation, inputs, key))
        return OperationOutcome("succeeded", "", {})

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
def batten() -> Batten:
    return Batten()


@pytest.fixture
async def client(tmp_path: Path, batten: Batten) -> AsyncGenerator[httpx.AsyncClient]:
    for name in (*databricks.ASSETS, "index.html"):
        source = WEB / name
        text = source.read_text() if source.exists() else "// built"
        (tmp_path / name).write_text(text)
    (tmp_path / "other.txt").write_text("not for the page")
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


async def test_the_app_starts_an_engagement_session_itself(
    client: httpx.AsyncClient, batten: Batten
) -> None:
    path, ref = "/api/engagement-sessions", "11111111-1111-1111-1111-111111111111"
    body = {"request_id": ref, "engagement_id": "eng-harbor"}
    assert (await client.post(path, json=body)).status_code == 401
    client.headers["x-forwarded-email"] = "robin@example.org"
    made = await client.post(path, json=body)
    assert (made.status_code, made.json()) == (201, {"id": "s-1"})
    assert batten.started == [("engagement-qa", {"engagement": ["eng-harbor"]})]
    hold = {"session_id": "s-1", "engagement_id": "eng-harbor"}
    assert batten.invoked == [("hold_engagement", hold, ref.replace("-", ""))]
    for wrong in (
        {},
        {**body, "held": {"engagement": ["eng-meadow"]}},
        {**body, "engagement_id": "x" * 2000},
        {**body, "request_id": "r-1"},
    ):
        assert (await client.post(path, json=wrong)).status_code == 400, wrong
    assert len(batten.started) == 1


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
    """A request that batten did not make reads nothing, so the check fails and refuses."""
    agents = databricks.bindings("workspace.example.org", "chat", 100_000).agents
    assert agents is not None and agents.authorize is not None
    request = AgentRequest(
        Actor("user:robin@example.org"),
        "dispatch",
        "tool",
        agent=RESEARCH,
        session_id="s-1",
    )
    with pytest.raises(PermissionError):
        await agents.authorize(request)


def _released(tmp_path: Path, *chosen: str) -> tuple[frozenset[str], dict[str, Any]]:
    release.write(
        tmp_path, list(chosen), loads=True
    )  # a test release, with no provider
    declared = json.loads((tmp_path / "capabilities.json").read_text())
    return databricks.declared(tmp_path / "quoin.bab"), declared


def _composed(bound: DatabricksBindings, declared: dict[str, Any]) -> HostCapabilities:
    """Batten's own admission of the release's capability settings against these bindings."""
    settings = {
        name: declared[name]
        for name in ("connections", "model", "agents")
        if name in declared
    }
    return HostCapabilities(
        _Open(),
        _Open(),
        settings,
        egress=bound.egress,
        model=bound.model,
    )


class _Open:
    def scope_active(self, scope: ExecutionScope) -> bool:
        return True

    async def capture(
        self, actor: Actor, operation: str, invocation: str, status: str, mutation: bool
    ) -> None:
        return None


def test_engagement_qa_is_bound_as_it_was(tmp_path: Path) -> None:
    operations, declared = _released(tmp_path, "engagement-qa")
    bound = databricks.bindings(
        "workspace.example.org", "chat", 100_000, operations=operations
    )
    assert set(bound.hooks) == set(declared["hooks"])
    assert not set(bound.hooks) & set(research.WebHooks().hooks())
    assert bound.egress is None
    assert bound.agents is not None
    assert bound.agents.binding.client_limits.max_lookup_entries == 1_000
    assert "connections" not in declared
    _composed(bound, declared)  # batten admits it with no egress


def test_company_research_is_bound_next_to_engagement_qa(tmp_path: Path) -> None:
    operations, declared = _released(tmp_path, "engagement-qa", "company-research")
    web = RecordedWeb()
    bound = databricks.bindings(
        "workspace.example.org", "chat", 100_000, operations=operations, web=web
    )
    assert set(bound.hooks) == set(declared["hooks"])
    assert set(research.WebHooks().hooks()) <= set(bound.hooks)
    assert bound.egress is not None and bound.egress.transport is web
    assert bound.egress.caps.approved_hosts == {public_web.HOST}
    assert {c["id"] for c in declared["connections"]} == {public_web.CONNECTION}
    assert bound.model is not None and bound.agents is not None
    # One model binding for both, as the person.
    assert {a.identity for a in bound.model.aliases.values()} == {"caller"}
    assert set(bound.agents.facts) >= {
        fact
        for agent in declared["agents"]["agents"]
        for state in agent["states"]
        for fact in state.get("when", [])
    }
    _composed(bound, declared)  # batten admits the declared connection


def test_a_release_with_research_and_no_provider_is_refused_at_once(
    tmp_path: Path,
) -> None:
    operations, declared = _released(tmp_path, "engagement-qa", "company-research")
    with pytest.raises(ValueError, match="needs a research provider"):
        databricks.bindings(
            "workspace.example.org", "chat", 100_000, operations=operations
        )
    # What batten itself would do with the connection declared and nothing bound.
    qa = databricks.bindings(
        "workspace.example.org",
        "chat",
        100_000,
        operations=operations,
        web=RecordedWeb(),
    )
    with pytest.raises(EgressError, match="capability_unavailable"):
        _composed(replace(qa, egress=None), declared)


def test_the_turn_entry_limit_reaches_the_agent_store(tmp_path: Path) -> None:
    operations, _ = _released(tmp_path, "engagement-qa", "company-research")
    bound = databricks.bindings(
        "workspace.example.org",
        "chat",
        100_000,
        operations=operations,
        web=RecordedWeb(),
    )
    assert bound.agents is not None
    limit = bound.agents.binding.client_limits
    assert limit.max_lookup_entries == limits.RESEARCH_TURN_ENTRIES
    # It is an explicit setting, so batten's store reads as many entries as it names.
    assert "max_lookup_entries" in limit.model_fields_set


def _declared_by(tmp_path: Path, fabricated: bool) -> frozenset[str]:
    folder = tmp_path / ("test" if fabricated else "real")
    if fabricated:
        release.write(folder, ["engagement-qa", "company-research"], loads=True)
    else:  # what a real release with research would be, once a provider host is chosen
        with pytest.MonkeyPatch.context() as patch:
            patch.setattr(public_web, "HOST", "provider.example")
            release.write(folder, ["engagement-qa", "company-research"])
    return databricks.declared(folder / "quoin.bab")


def test_a_fabricated_release_has_the_fabricated_provider(tmp_path: Path) -> None:
    web = databricks.provider(_declared_by(tmp_path, fabricated=True))
    assert isinstance(web, RecordedWeb)
    assert getattr(web, "address_policy", None) is PUBLIC_ONLY  # batten's start check
    assert databricks.provider(_declared_by(tmp_path, fabricated=False)) is None


def test_recordings_never_answer_for_a_chosen_provider_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    operations = _declared_by(tmp_path, fabricated=True)
    assert fabricated.OPERATION.id in operations
    monkeypatch.setattr(public_web, "HOST", "provider.example")
    assert databricks.provider(operations) is None  # not the loader alone


def test_main_starts_a_fabricated_research_release(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    operations = _declared_by(tmp_path, fabricated=True)
    seen: list[DatabricksBindings] = []

    class Host:
        def __init__(self, bindings: DatabricksBindings) -> None:
            seen.append(bindings)

        def serve(self, app: object) -> None:
            return None

    def from_environment(*_args: object, bindings: DatabricksBindings) -> Host:
        return Host(bindings)

    monkeypatch.setattr(databricks.EmbeddedHost, "from_environment", from_environment)
    monkeypatch.setattr(databricks, "create_app", lambda *_: object())
    monkeypatch.chdir(tmp_path / "test")
    monkeypatch.setenv("DATABRICKS_HOST", "workspace.example.org")
    monkeypatch.setenv(databricks.ENDPOINT, "chat")
    monkeypatch.setenv(databricks.TOKENS, "100000")
    databricks.main()
    (bound,) = seen
    assert bound.egress is not None
    assert getattr(bound.egress.transport, "address_policy", None) is PUBLIC_ONLY
    assert set(bound.hooks) >= set(research.WebHooks().hooks())
    assert operations >= set(bound.hooks)


def test_a_real_research_release_is_refused_in_plain_words(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _declared_by(tmp_path, fabricated=False)
    monkeypatch.chdir(tmp_path / "real")
    monkeypatch.setenv("DATABRICKS_HOST", "workspace.example.org")
    monkeypatch.setenv(databricks.ENDPOINT, "chat")
    monkeypatch.setenv(databricks.TOKENS, "100000")
    with pytest.raises(ValueError, match="needs a research provider"):
        databricks.main()


@pytest.fixture(autouse=True)
def release_authors(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Databricks start needs authors; these tests are about other things."""
    monkeypatch.setenv("BATTEN_MANIFEST_AUTHORS", "user:author@example.invalid")


AUTHORS_TEMPLATE = "fill in: run scripts/prepare_app_yaml.py, which writes the authors (or says there are none)"


@pytest.mark.parametrize(
    ("authors", "no_authors"),
    [
        (AUTHORS_TEMPLATE, None),  # the template's own line
        (None, None),  # no line at all
        ("author@example.invalid", None),  # a bare address
        ("user:a@example.invalid, user:b@example.invalid", None),
        ("user:<email>", None),
        ("user:" + "a" * 124, None),  # longer than batten's 128
        ("user:a\x01b@example.invalid", None),  # a control character
        ("user:a@example.invalid", True),  # both statements
        (None, "yes"),
    ],
)
def test_a_start_without_real_authors_is_refused_and_submits_nothing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    authors: str | None,
    no_authors: bool | str | None,
) -> None:
    _declared_by(tmp_path, fabricated=True)
    started: list[object] = []
    monkeypatch.setattr(
        databricks.EmbeddedHost, "from_environment", lambda *a, **k: started.append(a)
    )
    monkeypatch.chdir(tmp_path / "test")
    monkeypatch.setenv("DATABRICKS_HOST", "workspace.example.org")
    monkeypatch.setenv(databricks.ENDPOINT, "chat")
    monkeypatch.setenv(databricks.TOKENS, "100000")
    monkeypatch.delenv("BATTEN_MANIFEST_AUTHORS")
    if authors is not None:
        monkeypatch.setenv("BATTEN_MANIFEST_AUTHORS", authors)
    if no_authors is not None:
        deployment = tmp_path / "test" / "deployment"
        deployment.mkdir(exist_ok=True)
        (deployment / "quoin-settings.json").write_text(
            json.dumps({"release_has_no_authors": no_authors})
        )
    with pytest.raises(ValueError, match="scripts/prepare_app_yaml.py"):
        databricks.main()
    assert started == []  # the host was never composed, so nothing was submitted


@pytest.mark.parametrize(
    ("authors", "no_authors"),
    [
        ("user:a@example.invalid,user:B@example.invalid", None),
        (None, True),
        ("", True),
    ],
)
def test_a_start_with_real_authors_or_the_statement_proceeds(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    authors: str | None,
    no_authors: bool | str | None,
) -> None:
    _declared_by(tmp_path, fabricated=True)
    started: list[object] = []
    monkeypatch.setattr(
        databricks.EmbeddedHost,
        "from_environment",
        lambda *a, **k: type(
            "H", (), {"serve": lambda self, app: started.append(app)}
        )(),
    )
    monkeypatch.setattr(databricks, "create_app", lambda *_: object())
    monkeypatch.chdir(tmp_path / "test")
    monkeypatch.setenv("DATABRICKS_HOST", "workspace.example.org")
    monkeypatch.setenv(databricks.ENDPOINT, "chat")
    monkeypatch.setenv(databricks.TOKENS, "100000")
    monkeypatch.delenv("BATTEN_MANIFEST_AUTHORS")
    if authors is not None:
        monkeypatch.setenv("BATTEN_MANIFEST_AUTHORS", authors)
    if no_authors is not None:
        deployment = tmp_path / "test" / "deployment"
        deployment.mkdir(exist_ok=True)
        (deployment / "quoin-settings.json").write_text(
            json.dumps({"release_has_no_authors": no_authors})
        )
    databricks.main()
    assert len(started) == 1
