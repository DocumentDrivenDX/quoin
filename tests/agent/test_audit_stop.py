"""An agent entry that cannot be written stops the turn, as a host row does (ADR-010, the owner's
decision on the open question): the local host, a real PostgreSQL, a write that fails."""

from __future__ import annotations

import asyncio
from typing import TYPE_CHECKING

import pytest
from batten.contracts import Actor
from turns import Script, ask, frames, results

from novirhyza_quoin import workflows
from novirhyza_quoin.audit import Capture

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

HARBOR = "eng-harbor"
READING = ("read_document", {"document_id": "doc-harbor-plan"})


class Failing:
    """The host's capture, except that frames of these operations cannot be written."""

    def __init__(self, inner: Capture, *, refuse: tuple[str, ...]) -> None:
        self.inner, self.refuse, self.lost = inner, refuse, list[str]()

    async def capture(
        self, actor: Actor, operation: str, invocation: str, status: str, mutation: bool
    ) -> None:
        if operation.startswith(self.refuse):
            self.lost.append(operation)
            raise OSError("the table is unavailable")
        await self.inner.capture(actor, operation, invocation, status, mutation)


async def session(quoin: Quoin) -> str:
    ident = await quoin.agents.start_session(
        quoin.person("lead"), workflows.AGENT_ID, {workflows.KIND: [HARBOR]}
    )
    held = await quoin.change(
        "lead", "hold_engagement", session_id=ident, engagement_id=HARBOR
    )
    assert held.status == "succeeded", held
    return ident


async def test_a_lost_agent_entry_stops_the_session(quoin: Quoin) -> None:
    gate = quoin.host.audit
    real = gate.inner
    ident = await session(quoin)
    failing = Failing(real, refuse=("agent:tool_call",))
    gate.inner = failing
    try:
        script, mark = Script(READING, READING), len(frames(quoin))
        result = await ask(quoin, "lead", ident, "Read it", script)
        assert failing.lost, "the tool call entry was not attempted"
        assert ident in gate.stopped
        # The first read ran; the entry about it was lost; nothing after it ran.
        # (the call's start and end rows are two frames)
        rows = [f for f in frames(quoin)[mark:] if f["operation"] == "read_document"]
        assert len(rows) == 2
        assert (result.stop_reason, result.reason) == ("model_denied", "policy_denied")
        assert len(script.requests) == 1  # the second model call was refused
    finally:
        gate.inner = real
        # Batten reports the loss again when the host closes, and fails that close. The test
        # has asserted it; the fixture's close must not.
        quoin.host.agents._audit.failed = 0  # type: ignore[attr-defined]

    # The table works again, and the session stays stopped: its record has a hole.
    script = Script(READING)
    mark = len(frames(quoin))
    result = await ask(quoin, "lead", ident, "Read it again", script)
    assert script.requests == []
    assert (result.stop_reason, result.reason) == ("model_denied", "policy_denied")
    assert not any(f["operation"] == "read_document" for f in frames(quoin)[mark:])
    async with asyncio.timeout(10):  # batten writes the refusal in the background
        while not any(
            str(f["status"]).startswith("policy_denied") or "denied" in str(f["status"])
            for f in frames(quoin)[mark:]
        ):
            await asyncio.sleep(0.05)


async def test_another_session_is_not_stopped(quoin: Quoin) -> None:
    ident = await session(quoin)
    assert ident not in quoin.host.audit.stopped
    result = await ask(quoin, "lead", ident, "Read it", Script(READING))
    assert "week twelve" in results(result.messages)[0]
