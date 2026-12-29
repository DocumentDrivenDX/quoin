"""A session that lost an agent entry is refused work, and nothing else is."""

from __future__ import annotations

import logging

import pytest
from batten.contracts import Actor
from batten.tether import AgentRequest

from novirhyza_quoin.audit import AuditGate

PERSON = Actor("lead")


class Table:
    def __init__(self) -> None:
        self.down, self.rows = False, list[str]()

    async def capture(
        self, actor: Actor, operation: str, invocation: str, status: str, mutation: bool
    ) -> None:
        del actor, status, mutation
        if self.down:
            raise OSError("unavailable")
        self.rows.append(f"{operation} {invocation}")


async def allowed(request: AgentRequest) -> bool:
    del request
    return True


def request(action: str, session: str | None) -> AgentRequest:
    return AgentRequest(PERSON, action, "x", {}, session_id=session)


async def test_a_lost_agent_entry_refuses_that_sessions_model_and_tool_calls(
    caplog: pytest.LogCaptureFixture,
) -> None:
    table = Table()
    gate = AuditGate(table)
    authorize = gate.authorize(allowed)
    await gate.capture(PERSON, "agent:turn:qa", "s1", "turn", False)
    assert await authorize(request("call_model", "s1"))

    table.down = True
    with caplog.at_level(logging.WARNING), pytest.raises(OSError):
        await gate.capture(PERSON, "agent:tool_call:qa", "s1", "tool_call", False)
    assert "tool_call" in caplog.text and "s1" not in caplog.text

    table.down = False
    for action in ("call_model", "call_tool", "dispatch"):
        assert not await authorize(request(action, "s1"))
        assert await authorize(request(action, "s2"))
    # The person can still read where it stopped, and a later good write does not clear it.
    await gate.capture(PERSON, "agent:turn:qa", "s1", "turn", False)
    assert await authorize(request("read_session", "s1"))
    assert not await authorize(request("call_model", "s1"))


async def test_a_lost_host_row_is_the_hosts_to_refuse_and_stops_no_session() -> None:
    table = Table()
    gate = AuditGate(table)
    table.down = True
    for operation in ("read_document", "model:stream:demo"):
        with pytest.raises(OSError):
            await gate.capture(PERSON, operation, "s1", "started", False)
    assert gate.stopped == {}
