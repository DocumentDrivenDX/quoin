"""A session whose agent entry could not be written does no more work.

Batten writes the host's own rows (an operation, a model call) in the call, and refuses the call
when the row cannot be written. The agent's entries (turn, tool call, model-call count,
authorization, approval, session close) go through a background queue, and batten logs a failed
write and goes on (ADR-010 decision 2). The owner's rule is one rule for the whole record: the turn
stops. Batten has no switch for that, so Quoin notices the failure where it can: the `capture`
batten writes through. The session is then refused its next model call and tool call, by the
`authorize` hook batten asks before each. Reading the session stays open, so the person can see
where it stopped.

This runs where Quoin builds the agent runtime (the local host). On Databricks the runtime and its
`capture` are batten's, and Quoin cannot put this there."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable
from typing import Protocol

from batten.contracts import Actor
from batten.tether import AgentRequest

LOG = logging.getLogger("novirhyza_quoin.audit")
AGENT = "agent:"
# What starts work. Every other action only reads or resumes what a session already holds.
WORK = frozenset({"call_model", "call_tool", "dispatch"})


class Capture(Protocol):
    async def capture(
        self, actor: Actor, operation: str, invocation: str, status: str, mutation: bool
    ) -> None: ...


class AuditGate:
    """Notices which sessions lost an entry, and refuses them more work."""

    def __init__(self, inner: Capture) -> None:
        self.inner = inner
        self.stopped = dict[str, str]()  # session id -> the kind of entry that was lost

    async def capture(
        self, actor: Actor, operation: str, invocation: str, status: str, mutation: bool
    ) -> None:
        try:
            await self.inner.capture(actor, operation, invocation, status, mutation)
        except Exception as error:
            if operation.startswith(AGENT) and invocation not in self.stopped:
                kind = operation.split(":")[1]
                self.stopped[invocation] = kind
                LOG.warning(
                    "agent entry not written, session stopped: %s %s",
                    kind,
                    type(error).__name__,
                )
            raise

    def authorize(
        self, then: Callable[[AgentRequest], Awaitable[bool]]
    ) -> Callable[[AgentRequest], Awaitable[bool]]:
        async def authorize(request: AgentRequest) -> bool:
            if request.action in WORK and request.session_id in self.stopped:
                return False
            return await then(request)

        return authorize
