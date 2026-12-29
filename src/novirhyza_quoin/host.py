"""Quoin on one machine: batten's local host, its PostgreSQL server, and the agent on Tether."""

from __future__ import annotations

import asyncio
import uuid
from collections import Counter
from collections.abc import AsyncGenerator, Callable, Mapping, Sequence
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import psycopg
from batten.agent import parse_agents
from batten.capabilities import ModelBindingConfig
from batten.contracts import Actor, OperationCall, OperationOutcome
from batten.hosting.local import LocalApplication, LocalRuntime, LocalSettings
from batten.model import AliasBinding, Budget, parse_aliases
from batten.tether import (
    AgentCall,
    AgentRequest,
    AgentRuntime,
    HostAuthenticator,
    TetherBackend,
    agent_store,
    declared_grants,
    mount_api,
    provision_agent_store,
    tether_actor,
)
from psycopg import sql
from psycopg.conninfo import make_conninfo
from starlette.requests import Request
from tether.client import (
    ExecutionDenied,
    ModelPort,
)
from tether.client.postgres import PostgresResources, StorageLimits

from . import about, search
from .app import AGENTS, QuoinApplication
from .audit import AuditGate
from .collect import JOB, STARTS
from .grants import write_person_rows
from .limits import TURN_ENTRIES, agent_binding
from .model import SERVICE
from .sessions import route
from .workflows import ALIAS, MODEL_SETTINGS, SCREENING

# The agent's database in the local server, and the login that runs it and owns nothing in it.
STORE = "quoin_agent"


def demo_binding(model: ModelPort) -> ModelBindingConfig:
    backend = TetherBackend(model)
    return ModelBindingConfig(
        {
            alias: AliasBinding("demo", backend, Budget(10**7))
            for alias in (ALIAS, SCREENING)
        }
    )


def _create(admin: str) -> None:
    """The store's login and database, once per installation."""
    name = sql.Identifier(STORE)
    with psycopg.connect(admin, autocommit=True) as connection:
        for query, statement in (
            ("SELECT 1 FROM pg_roles WHERE rolname = %s", "CREATE ROLE {} LOGIN"),
            ("SELECT 1 FROM pg_database WHERE datname = %s", "CREATE DATABASE {}"),
        ):
            if connection.execute(query, (STORE,)).fetchone() is None:
                connection.execute(sql.SQL(statement).format(name))


@asynccontextmanager
async def _sessions(
    local: LocalRuntime, lease_seconds: float
) -> AsyncGenerator[PostgresResources]:
    """Tether's store in the local host's own server. The host runs as a role that cannot
    change the schema (batten ADR-021)."""
    admin = local.tables.server.get_uri()
    await asyncio.to_thread(_create, admin)
    await provision_agent_store(make_conninfo(admin, dbname=STORE), runtime_role=STORE)
    async with agent_store(
        make_conninfo(admin, dbname=STORE, user=STORE),
        limits=StorageLimits(lease_seconds=lease_seconds, page_limit=TURN_ENTRIES),
    ) as resources:
        yield resources


def _ask(local: LocalRuntime) -> about.Ask:
    async def ask(
        of: AgentCall | AgentRequest, operation: str, inputs: Mapping[str, object]
    ) -> OperationOutcome:
        return await local.host.invoke(OperationCall(operation, inputs, of.actor))

    return ask


async def install(application: LocalApplication, settings: LocalSettings) -> None:
    """Create the database from the seed, then the search index."""
    vectors = application.vectors
    if vectors is None:
        raise ValueError("document search needs a vector binding")
    await LocalRuntime(application, settings).initialize()
    await search.index(vectors)


@dataclass(frozen=True)
class Host:
    local: LocalRuntime
    agents: AgentRuntime
    sessions: PostgresResources
    audit: AuditGate


async def run_watches(host: Host, cadence: str) -> dict[str, int]:
    """One firing of a schedule, as the platform's scheduler would start it, and the runs it
    started. Returns how many ended in each state."""
    local, jobs = host.local, host.local.jobs
    actor = local.identities.service(SERVICE)
    if jobs is None or actor is None:
        raise RuntimeError("scheduled runs have no identity")
    since, key = datetime.now(UTC), uuid.uuid4().hex
    scope = await local.host.open_scope(actor, key)
    try:
        started = await local.host.invoke(
            OperationCall(STARTS[cadence], {}, actor, key, scope=scope)
        )
    finally:
        await local.host.close_scope(scope)
        local.identities.release(actor)
    while not all(run.final for run in await jobs.backend.runs(JOB, 200)):
        await jobs.tick()
        await jobs.supervisor.drain()
    runs = await jobs.backend.runs(JOB, 200)
    if started.status != "succeeded":
        raise RuntimeError(started.code or started.status)
    return Counter(run.state for run in runs if run.created_at >= since)


@asynccontextmanager
async def opened(
    application: QuoinApplication,
    settings: LocalSettings,
    *,
    lease_seconds: float = 10.0,
) -> AsyncGenerator[Host]:
    """An installed Quoin, with the agent's web API mounted at `/api/agent`."""
    models = application.models
    if models is None:
        raise ValueError("the agent needs a model binding")
    local = LocalRuntime(application, settings)
    application.access.teams = application.memberships
    await local.open()
    try:
        # The seed holds no person row; they are written as the batch role now the host is open.
        ids = {
            login: found
            for login in application.people
            if (found := local.person_id(login)) is not None
        }
        await write_person_rows(local.tables, ids)
        async with _sessions(local, lease_seconds) as sessions:
            audit = AuditGate(local.observations)
            agents = await _agents(local, models, sessions, audit)
            recovery = asyncio.create_task(_recover(local, sessions, lease_seconds))
            try:
                yield Host(local, agents, sessions, audit)
            finally:
                recovery.cancel()
                with suppress(asyncio.CancelledError):
                    await recovery
                await agents.aclose()
    finally:
        await local.aclose()


async def _agents(
    local: LocalRuntime,
    models: ModelBindingConfig,
    sessions: PostgresResources,
    audit: AuditGate,
) -> AgentRuntime:
    aliases = parse_aliases(MODEL_SETTINGS)
    runtime = await AgentRuntime.open(
        host=local.host,
        application=local.application.artifact.id,
        operations=local.application.operations,
        settings=AGENTS,
        model=models,
        aliases=aliases,
        capture=audit,
        binding=replace(
            agent_binding("demo", model_seconds=30, turn_entries=TURN_ENTRIES),
            storage=sessions.storage,
        ),
        guard=local.capabilities.permissions.operation_guard
        or declared_grants(parse_agents(AGENTS), aliases),
        facts=about.FACTS,
        authorize=audit.authorize(about.authorize(_ask(local))),
        attributes=about.attributes(_ask(local)),
    )

    def person(request: Request) -> Actor | None:
        return local.identities.resolve(request.cookies.get("batten_local"))

    origin = f"http://127.0.0.1:{local.settings.port}"
    local.mount(
        route(_Starts(local, runtime, person)),  # first: it is under /api too
        mount_api(runtime, HostAuthenticator(person), origin=origin),
    )
    return runtime


@dataclass(frozen=True)
class _Starts:
    """What batten's embedded host does for `sessions.py`, with the local sign-in."""

    local: LocalRuntime
    agents: AgentRuntime
    resolve: Callable[[Request], Actor | None]

    def _person(self, request: Request) -> Actor:
        """As batten's own local routes do: a page that was opened by someone else is refused."""
        found = self.resolve(request)
        sent = request.headers.getlist("x-batten-actor")
        if found is None:
            raise ExecutionDenied("unauthenticated")
        if sent and sent != [found.subject]:
            raise ExecutionDenied("actor_changed")
        return found

    async def start_session(
        self,
        request: Request,
        agent: str,
        held: Mapping[str, Sequence[str]],
        *,
        ref: str | None = None,
    ) -> str:
        return await self.agents.start_session(
            self._person(request), agent, held, ref=ref
        )

    async def invoke(
        self,
        request: Request,
        operation: str,
        inputs: dict[str, object],
        *,
        key: str | None = None,
    ) -> OperationOutcome:
        return await self.local.host.invoke_scoped(
            OperationCall(operation, inputs, self._person(request), key)
        )


async def _recover(
    local: LocalRuntime, sessions: PostgresResources, lease_seconds: float
) -> None:
    """Mark the turns a killed process left running as interrupted, once their lease is over."""
    await asyncio.sleep(lease_seconds)
    for subject in local.application.people:
        await sessions.recover_owner(tether_actor(Actor(subject)))
