"""What an agent's audit records name: read once for a session, then answered from memory."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
from typing import Any, cast

import pytest
from batten.contracts import Actor, OperationOutcome
from batten.tether import AgentCall, AgentRequest

from novirhyza_quoin import about, release, workflows

HELD = {"engagement": {"id": "eng-harbor", "title": "Harbor warehouse review"}}
NONE = {"engagement": None}


class Asked:
    def __init__(self, *answers: Mapping[str, object] | str) -> None:
        self.answers, self.calls = list(answers), 0

    async def __call__(
        self, _of: AgentCall | AgentRequest, operation: str, _inputs: object
    ) -> OperationOutcome:
        assert operation == "held_engagement"
        self.calls += 1
        await asyncio.sleep(0)
        answer = self.answers.pop(0)
        if isinstance(answer, str):
            return OperationOutcome(answer, "", {}, answer)
        return OperationOutcome("succeeded", "", answer)


def call(
    session: str = "s-1",
    person: str = "analyst",
    agent: str | None = "engagement-qa",
    turn: str | None = "t-1",
) -> AgentCall:
    """Batten PR 112 leaves the agent or the turn out when it does not know them."""
    known = (cast(str, agent), cast(str, turn))
    return AgentCall(Actor(person), known[0], session, known[1])


async def test_the_frames_of_a_turn_cost_one_read() -> None:
    ask = Asked(HELD)
    describe = about.attributes(ask)
    found = await asyncio.gather(*(describe(call()) for _ in range(30)))
    assert ask.calls == 1
    assert {str(f["engagement"]) for f in found} == {"eng-harbor"}
    assert set(found[0]) == {"workflow", "workflow_version", "engagement"}


async def test_a_session_that_holds_none_costs_one_read_a_turn() -> None:
    ask = Asked(NONE, NONE, "unavailable", HELD)
    describe = about.attributes(ask)
    for turn in (None, "t-1", None, "t-1", "t-1"):
        assert "engagement" not in await describe(call(turn=turn))
    assert ask.calls == 2
    with pytest.raises(RuntimeError, match="unavailable"):
        await describe(call(turn="t-2"))
    assert (await describe(call(turn="t-2")))["engagement"] == "eng-harbor"
    assert (await describe(call(turn=None)))["engagement"] == "eng-harbor"
    assert ask.calls == 4


async def test_outside_a_turn_a_session_is_asked_about_again_after_a_while() -> None:
    """Frames outside a turn come before the person chooses, and after."""
    ask, now = Asked(NONE, NONE, HELD), [0.0]
    describe = about.attributes(ask, clock=lambda: now[0])
    for seconds, calls in ((0.0, 1), (4.0, 1), (6.0, 2)):
        now[0] = seconds
        assert "engagement" not in await describe(call(turn=None))
        assert ask.calls == calls
    now[0] = 12.0
    assert (await describe(call(turn=None)))["engagement"] == "eng-harbor"


async def test_a_frame_that_names_no_agent_still_names_the_engagement() -> None:
    found = await about.attributes(Asked(HELD))(call(agent=None, turn=None))
    assert found == {"engagement": "eng-harbor"}


async def test_one_persons_answer_is_not_anothers() -> None:
    ask = Asked(HELD, NONE, NONE)
    describe = about.attributes(ask)
    assert "engagement" in await describe(call())
    assert "engagement" not in await describe(call(person="guest"))
    assert "engagement" not in await describe(call(session="s-2"))


async def test_the_oldest_session_is_forgotten_first(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(about, "MAX_REMEMBERED", 2)
    ask = Asked(HELD, HELD, HELD, HELD)
    describe = about.attributes(ask)
    for session in ("s-1", "s-2", "s-3", "s-3", "s-2", "s-1"):
        await describe(call(session))
    assert ask.calls == 4


@pytest.mark.parametrize("agent", ["company-research", "topic-watch"])
async def test_a_workflow_without_engagements_reads_nothing(agent: str) -> None:
    ask = Asked()
    found = await about.attributes(ask)(call(agent=agent))
    assert found == {"workflow": agent, "workflow_version": about.VERSIONS[agent]}


def test_every_tool_is_tied_to_a_record_of_its_session() -> None:
    """Batten compares a tool with its session only by the operation's `resource`, so a tool
    without one could reach other records. `authorize` checks the research and watch tools."""
    operations = {
        operation.id: operation
        for workflow in release.WORKFLOWS.values()
        for operation in workflow.operations
    }
    agent = cast("dict[str, Any]", workflows.AGENT)
    untied = {
        tool["operation"]
        for tool in agent["tools"]
        if operations[tool["operation"]].resource is None
    }
    assert untied == {"list_engagements"}
    # It names every engagement of the person: only before one is held, or when there is one.
    offering = {s["id"] for s in agent["states"] if untied & set(s["tools"])}
    assert offering == {"choose", "answer"}
