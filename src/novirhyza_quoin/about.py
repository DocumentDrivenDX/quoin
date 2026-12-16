"""What Quoin tells batten about an agent's session, on every host: the facts that choose a state,
which record a tool may touch, and what each audit record names."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable, Mapping
from typing import cast

from batten.contracts import OperationOutcome
from batten.tether import AgentCall, AgentRequest

from . import research_agent, watch, watch_agent, workflows

# Runs one of Quoin's queries as the person the call or request is about.
Ask = Callable[
    [AgentCall | AgentRequest, str, Mapping[str, object]], Awaitable[OperationOutcome]
]
VERSIONS = {
    workflows.AGENT_ID: workflows.VERSION,
    research_agent.AGENT_ID: research_agent.VERSION,
    watch_agent.AGENT_ID: watch_agent.VERSION,
}
FACTS = {**workflows.FACTS, **research_agent.FACTS, **watch_agent.FACTS}
MAX_REMEMBERED = 4096  # sessions; the oldest is asked for again
NONE_SECONDS = 5.0  # how long a session that holds none is believed to, outside a turn


def _remember[K, V](kept: dict[K, V], key: K, value: V) -> None:
    if len(kept) >= MAX_REMEMBERED:
        del kept[next(iter(kept))]
    kept[key] = value


def authorize(ask: Ask) -> Callable[[AgentRequest], Awaitable[bool]]:
    async def authorize(request: AgentRequest) -> bool:
        """Research and watch tools work on the session's own subject or watch only. Tether
        has already checked the rest, and every record is read as the person."""
        if request.action == "dispatch" and request.agent == watch_agent.AGENT_ID:
            own = watch.watch_id(request.actor.subject, request.session_id or "")
            return (request.arguments or {}).get("watch_id") == own
        if request.action != "dispatch" or request.agent != research_agent.AGENT_ID:
            return True
        outcome = await ask(
            request, "research_progress", {"session_id": request.session_id}
        )
        if outcome.status != "succeeded":
            raise RuntimeError(outcome.status)
        return research_agent.about_subject(request, outcome.result["subject"])

    return authorize


def attributes(
    ask: Ask,
    versions: Mapping[str, str] = VERSIONS,
    clock: Callable[[], float] = time.monotonic,
) -> Callable[[AgentCall], Awaitable[Mapping[str, object]]]:
    """What every record of an agent's work names besides the person: ids, never text.

    Batten asks for each frame, about thirty in a short turn. A session holds one engagement and
    no rule lets anyone change that, so it is read once and then remembered. A record made after
    the person lost access still names it. A session that holds none is asked about again in its
    next turn, because the person chooses between turns, and outside a turn after a few seconds."""
    held: dict[tuple[str, str], str] = {}
    none: dict[
        tuple[str, str, str | None], float
    ] = {}  # held nothing in that turn, when
    reading = asyncio.Lock()  # frames that come together wait for one answer

    def known(about: tuple[str, str], turn: str | None) -> bool:
        asked = none.get((*about, turn))
        return about in held or (
            asked is not None and (turn is not None or clock() - asked < NONE_SECONDS)
        )

    async def engagement(call: AgentCall) -> str | None:
        about = (call.actor.subject, call.session)
        if known(about, call.turn):
            return held.get(about)
        async with reading:
            if known(about, call.turn):
                return held.get(about)
            outcome = await ask(call, "held_engagement", {"session_id": call.session})
            if outcome.status != "succeeded":
                raise RuntimeError(outcome.status)
            found = outcome.result["engagement"]
            if isinstance(found, Mapping):
                _remember(held, about, str(found["id"]))
            else:
                _remember(none, (*about, call.turn), clock())
            return held.get(about)

    async def attributes(call: AgentCall) -> Mapping[str, object]:
        # Batten does not know the agent of a request about a session that it checks outside a
        # turn (batten PR 112), whatever this version's types say.
        agent = cast("str | None", call.agent)
        found: dict[str, object] = {}
        if agent is not None:
            found = {"workflow": agent, "workflow_version": versions[agent]}
        # Only this workflow's sessions hold an engagement.
        if agent in {None, workflows.AGENT_ID} and (about := await engagement(call)):
            found["engagement"] = about
        return found

    return attributes
