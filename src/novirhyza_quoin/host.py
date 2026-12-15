"""Quoin on one machine: batten's local host, its PostgreSQL server, and the agent on Tether."""

from __future__ import annotations

import asyncio
import uuid
from collections import Counter
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from contextlib import asynccontextmanager, suppress
from dataclasses import dataclass, replace
from datetime import UTC, datetime

import psycopg
from batten.agent import parse_agents
from batten.capabilities import ModelBindingConfig
from batten.contracts import Actor, OperationCall
from batten.hosting.local import LocalApplication, LocalRuntime, LocalSettings
from batten.model import AliasBinding, Budget, parse_aliases
from batten.tether import (
    AgentBindingConfig,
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
    ClientLimits,
    ContextConfig,
    ExecutionLimits,
    ModelExecutionLimits,
    ModelLimits,
    ModelPort,
    ModelRequest,
    TokenEstimate,
)
from tether.client.postgres import PostgresResources, StorageLimits

from . import research_agent, search, watch, watch_agent, workflows
from .app import AGENTS, QuoinApplication
from .collect import JOB, STARTS
from .model import SERVICE
from .workflows import ALIAS, MAX_OUTPUT_TOKENS, MODEL_SETTINGS, SCREENING

# The agent's database in the local server, and the login that runs it and owns nothing in it.
STORE = "quoin_agent"
HOOK_SECONDS = 10.0
# Tether reads a whole turn at once, with every permission check in it. Fifteen steps of
# company research made about 1,000 entries, which is its default limit.
TURN_ENTRIES = 5_000
VERSIONS = {
    workflows.AGENT_ID: workflows.VERSION,
    research_agent.AGENT_ID: research_agent.VERSION,
    watch_agent.AGENT_ID: watch_agent.VERSION,
}


class Estimator:
    """About four characters a token: enough for a demo model with no real window."""

    async def estimate(self, request: ModelRequest) -> TokenEstimate:
        return TokenEstimate(
            tokens=len(request.model_dump_json()) // 4 + 1,
            method="characters",
            revision="1",
            quality="approximate",
        )


def demo_binding(model: ModelPort) -> ModelBindingConfig:
    backend = TetherBackend(model)
    return ModelBindingConfig(
        {
            alias: AliasBinding("demo", backend, Budget(10**7))
            for alias in (ALIAS, SCREENING)
        }
    )


def _limits() -> AgentBindingConfig:
    window = ModelLimits(
        profile_id="demo",
        revision="1",
        context_window_tokens=100_000,
        output_tokens=MAX_OUTPUT_TOKENS,
        safety_margin_tokens=1024,
    )
    return AgentBindingConfig(
        context=ContextConfig(limits={ALIAS: window}),
        estimator=Estimator(),
        # A closed page keeps its place until Tether's next heartbeat, so leave room for reloads.
        client_limits=ClientLimits(max_followers=64, max_lookup_entries=TURN_ENTRIES),
        model_limits=ModelExecutionLimits(
            max_response_bytes=131_072,
            max_tool_argument_bytes=65_536,  # a whole research draft
            max_attempts=1,
            request_timeout_seconds=30,
            max_retry_delay_seconds=1,
        ),
        execution_limits=ExecutionLimits(hook_timeout_seconds=HOOK_SECONDS + 5),
        fact_timeout_seconds=HOOK_SECONDS,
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


def _attributes(
    local: LocalRuntime,
) -> Callable[[AgentCall], Awaitable[Mapping[str, object]]]:
    async def attributes(call: AgentCall) -> Mapping[str, object]:
        """What every model-call record names besides the person: ids, never text."""
        outcome = await local.host.invoke(
            OperationCall("held_engagement", {"session_id": call.session}, call.actor)
        )
        if outcome.status != "succeeded":
            raise RuntimeError(outcome.status)
        found: dict[str, object] = {
            "workflow": call.agent,
            "workflow_version": VERSIONS[call.agent],
        }
        held = outcome.result["engagement"]
        if isinstance(held, Mapping):
            found["engagement"] = held["id"]
        return found

    return attributes


def _authorize(local: LocalRuntime) -> Callable[[AgentRequest], Awaitable[bool]]:
    async def authorize(request: AgentRequest) -> bool:
        """Research and watch tools work on the session's own subject or watch only. Tether
        has already checked the rest, and every record is read as the person."""
        if request.action == "dispatch" and request.agent == watch_agent.AGENT_ID:
            own = watch.watch_id(request.actor.subject, request.session_id or "")
            return (request.arguments or {}).get("watch_id") == own
        if request.action != "dispatch" or request.agent != research_agent.AGENT_ID:
            return True
        outcome = await local.host.invoke(
            OperationCall(
                "research_progress", {"session_id": request.session_id}, request.actor
            )
        )
        if outcome.status != "succeeded":
            raise RuntimeError(outcome.status)
        return research_agent.about_subject(request, outcome.result["subject"])

    return authorize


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
    # A person the host no longer knows or lets confirm a watch owns no running one.
    application.collecting.active = lambda person: local.identities.can(
        person, "confirm_watch"
    )
    await local.open()
    try:
        async with _sessions(local, lease_seconds) as sessions:
            agents = await _agents(local, models, sessions)
            recovery = asyncio.create_task(_recover(local, sessions, lease_seconds))
            try:
                yield Host(local, agents, sessions)
            finally:
                recovery.cancel()
                with suppress(asyncio.CancelledError):
                    await recovery
                await agents.aclose()
    finally:
        await local.aclose()


async def _agents(
    local: LocalRuntime, models: ModelBindingConfig, sessions: PostgresResources
) -> AgentRuntime:
    aliases = parse_aliases(MODEL_SETTINGS)
    runtime = await AgentRuntime.open(
        host=local.host,
        application=local.application.artifact.id,
        operations=local.application.operations,
        settings=AGENTS,
        model=models,
        aliases=aliases,
        capture=local.observations,
        binding=replace(_limits(), storage=sessions.storage),
        guard=local.capabilities.permissions.operation_guard
        or declared_grants(parse_agents(AGENTS), aliases),
        facts={**workflows.FACTS, **research_agent.FACTS, **watch_agent.FACTS},
        authorize=_authorize(local),
        attributes=_attributes(local),
    )

    def person(request: Request) -> Actor | None:
        return local.identities.resolve(request.cookies.get("batten_local"))

    origin = f"http://127.0.0.1:{local.settings.port}"
    local.mount(mount_api(runtime, HostAuthenticator(person), origin=origin))
    return runtime


async def _recover(
    local: LocalRuntime, sessions: PostgresResources, lease_seconds: float
) -> None:
    """Mark the turns a killed process left running as interrupted, once their lease is over."""
    await asyncio.sleep(lease_seconds)
    for subject in local.application.people:
        await sessions.recover_owner(tether_actor(Actor(subject)))
