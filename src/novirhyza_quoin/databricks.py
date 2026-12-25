"""Quoin as a Databricks App: `python -m novirhyza_quoin.databricks`, in the App's source directory.

The directory holds `quoin.bab`, `page/` and `deployment/` (docs/helix/05-deploy/runbook.md).
Batten's embedded host does the sign-in checks, permissions, audit, database and agents; this
gives it Quoin's code and serves the page.

It binds what the release declares, for engagement-qa and for company-research, in one path.
Batten refuses to start a release that declares what is not bound, so a release with company
research needs a research provider's transport, and this refuses it at once, in words, when none
is given. The topic watch needs a mail channel and the jobs' entry point, which are not bound here.
"""

from __future__ import annotations

import json
import os
import zipfile
from collections.abc import AsyncGenerator, Mapping
from contextlib import AbstractAsyncContextManager, asynccontextmanager
from pathlib import Path
from typing import Any, Protocol

from batten.capabilities import ModelBindingConfig
from batten.contracts import OperationOutcome
from batten.hosting.databricks.embedded import (
    AgentOperator,
    DatabricksBindings,
    EmbeddedHost,
    serving_alias,
)
from batten.model import Budget
from batten.network.egress import Transport
from batten.tables import TablePort
from batten.tether import AgentCall, AgentRequest
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import FileResponse, Response
from starlette.routing import Mount, Route
from starlette.types import ASGIApp, Receive, Scope, Send

from . import (
    about,
    fabricated,
    public_web,
    research,
    search,
    sessions,
    watch,
    workflows,
)
from .access import CHANGE, REFRESH, AccessHooks
from .app import QuoinOperations
from .limits import (
    DEFAULT_TURN_ENTRIES,
    RESEARCH_TURN_ENTRIES,
    agent_binding,
    model_limits,
)

NO_PROVIDER = (
    "this release declares the public-web connection (company-research or topic-watch), which"
    " needs a research provider's host and transport, and none is configured: bind the"
    " transport in main(), or build the release without those workflows"
)
ENDPOINT = "QUOIN_MODEL_ENDPOINT"
TOKENS = "QUOIN_MODEL_TOKENS"  # a day, for everyone together; batten refuses more
MODEL_SECONDS = 120.0  # one model call; a long answer is streamed within it
ASSETS = ("app.js", "style.css")
HEADERS = {
    "cache-control": "no-store",
    "content-security-policy": "default-src 'self'; base-uri 'none'; form-action 'self';"
    " frame-ancestors 'none'; object-src 'none'",
    "referrer-policy": "no-referrer",
    "x-content-type-options": "nosniff",
}


async def _ask(
    of: AgentCall | AgentRequest, operation: str, inputs: Mapping[str, object]
) -> OperationOutcome:
    """As the session's person, through the host's own checks."""
    return await of.query(operation, inputs)


def bindings(
    workspace: str,
    endpoint: str,
    tokens: int,
    *,
    operations: frozenset[str] = frozenset({*search.HOOKS, CHANGE.id, REFRESH.id}),
    transport: Any = None,
    web: Transport | None = None,
) -> DatabricksBindings:
    """Quoin's code and its model. `workspace` is the bare host name, `tokens` the model's
    budget for a day, and `transport` replaces the network in a test. `operations`
    are the release's: batten wants exactly the hooks that it declares. `web` is the research
    provider's transport, which a release that declares the public-web connection must have."""
    searches = operations >= set(search.HOOKS)
    web_hooks = research.WebHooks()
    researching = {o.id for o in research.OPERATIONS} <= operations
    # The hooks that call the public-web connection are the release's sign that it declares it.
    web_declared = bool(operations & {*web_hooks.hooks(), *watch.WatchHooks().hooks()})
    if web_declared and web is None:
        raise ValueError(NO_PROVIDER)
    loader = fabricated.Loader(indexes=searches)
    access = AccessHooks()  # it knows no team: a host cannot list a group's members yet
    version = workflows.VERSION if searches else workflows.WITHOUT_SEARCH
    hooks = {**search.HOOKS, **access.hooks(), **loader.hooks(), **web_hooks.hooks()}

    def execution(tables: TablePort, people: Mapping[str, str]) -> QuoinOperations:
        loader.people = access.people = people
        found = QuoinOperations(tables)
        web_hooks.records = found.records  # a hook gets no table port from batten
        return found

    assistant = serving_alias(
        endpoint,
        Budget(tokens),
        model_limits(MODEL_SECONDS),
        workspace=workspace,
        identity="caller",  # the person's own token, never the App's
        transport=transport,
    )
    return DatabricksBindings(
        execution=execution,
        hooks={name: hook for name, hook in hooks.items() if name in operations},
        model=ModelBindingConfig({workflows.ALIAS: assistant}),
        egress=public_web.binding(web) if web_declared and web is not None else None,
        agents=AgentOperator(
            agent_binding(
                endpoint,
                model_seconds=MODEL_SECONDS,
                turn_entries=RESEARCH_TURN_ENTRIES
                if researching
                else DEFAULT_TURN_ENTRIES,
            ),
            about.FACTS,
            about.authorize(_ask),
            about.attributes(_ask, {**about.VERSIONS, workflows.AGENT_ID: version}),
        ),
    )


class Embedded(sessions.Starts, Protocol):
    """The part of `EmbeddedHost` the App uses."""

    async def api(self, scope: Scope, receive: Receive, send: Send) -> None: ...
    def gate(self, app: ASGIApp) -> ASGIApp: ...
    def open(self) -> AbstractAsyncContextManager[object]: ...


def create_app(batten: Embedded, page: Path) -> Starlette:
    """The page at `/`, batten's routes at `/api` with the one Quoin adds. Nobody gets any of them
    without signing in."""

    async def home(_request: Request) -> Response:
        return FileResponse(page / "index.html", headers=HEADERS)

    async def asset(request: Request) -> Response:
        name = request.path_params["name"]
        if name not in ASSETS:
            return Response(status_code=404, headers=HEADERS)
        return FileResponse(page / name, headers=HEADERS)

    @asynccontextmanager
    async def lifespan(_app: Starlette) -> AsyncGenerator[None]:
        async with batten.open():
            yield

    app = Starlette(
        lifespan=lifespan,
        routes=[
            Route("/", home),
            Route("/assets/{name}", asset),
            sessions.route(batten),
            Mount("/api", app=batten.api),
        ],
    )
    app.add_middleware(batten.gate)  # last, so that it runs first
    return app


def declared(bundle: Path) -> frozenset[str]:
    """The operations of this release. It may leave out the search, or add the one that loads
    the fabricated records."""
    with zipfile.ZipFile(bundle) as release:
        found = json.loads(release.read("manifest.json"))["operations"]
    return frozenset(operation["id"] for operation in found)


def main() -> None:
    source = Path.cwd()
    # Apps sets DATABRICKS_HOST, with or without the scheme.
    workspace = os.environ["DATABRICKS_HOST"].removeprefix("https://").rstrip("/")
    batten = EmbeddedHost.from_environment(
        source / "quoin.bab",
        source / "deployment",
        bindings=bindings(
            workspace,
            os.environ[ENDPOINT],
            int(os.environ[TOKENS]),
            operations=declared(source / "quoin.bab"),
            web=None,  # the research provider's transport goes here once one is chosen (D3)
        ),
    )
    batten.serve(create_app(batten, source / "page"))


if __name__ == "__main__":
    main()
