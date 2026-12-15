"""Topic watch: draft it with the agent, confirm what was read, and change or pause it."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from batten.contracts import OperationOutcome
from batten.tether import parse_cases, run_cases
from turns import Script, ask, offered, results

from novirhyza_quoin import watch_agent
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.workflows import cases

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

FEED = "https://shelf-trade.example/news.xml"
DRAFT: dict[str, object] = {
    "topics": ["warehouse"],
    "sources": [FEED],
    "recipients": ["me"],
    "cadence": "daily",
}


async def session(quoin: Quoin, person: str = "analyst") -> str:
    client = quoin.agents.client(quoin.person(person))
    return (await client.create(spec=watch_agent.AGENT_ID)).id


async def started(
    quoin: Quoin, *terms: str, person: str = "analyst"
) -> tuple[str, str]:
    ident = await session(quoin, person)
    made = await quoin.change(
        person, "start_watch", session_id=ident, withheld_terms=list(terms)
    )
    assert made.status == "succeeded", made
    return ident, str(made.result["watch_id"])


async def drafted(quoin: Quoin, watch: str, **changes: object) -> OperationOutcome:
    return await quoin.change(
        "analyst", "draft_watch", watch_id=watch, **{**DRAFT, **changes}
    )


async def confirm(quoin: Quoin, watch: str, revision: object) -> OperationOutcome:
    return await quoin.change(
        "analyst", "confirm_watch", watch_id=watch, revision=revision
    )


async def confirmed(quoin: Quoin, *terms: str) -> tuple[str, str]:
    ident, watch = await started(quoin, *terms)
    draft = await drafted(quoin, watch)
    done = await confirm(quoin, watch, draft.result["revision"])
    assert done.status == "succeeded", done
    return ident, watch


async def shown(quoin: Quoin, ident: str, person: str = "analyst") -> dict[str, object]:
    found = await quoin.call(person, "session_watch", session_id=ident)
    watch = found.result["watch"]
    assert isinstance(watch, dict)
    return watch


async def test_the_evaluation_cases_pass(quoin: Quoin) -> None:
    quoin.switch.model = DemoModel()
    found = await run_cases(
        quoin.agents,
        quoin.port,
        parse_cases(cases(watch_agent.EVALS)),
        actor=quoin.person("analyst"),
    )
    assert {r.case: (r.outcome, r.failures) for r in found} == {
        "asks-for-a-started-watch": ("passed", ()),
        "asks-for-what-is-missing": ("passed", ()),
        "live-asks-for-what-is-missing": ("skipped", ("needs a live model",)),
    }


async def test_the_agent_drafts_and_the_owner_confirms(quoin: Quoin) -> None:
    ident, watch = await started(quoin)
    result = await ask(
        quoin, "analyst", ident, f"In {watch}, watch for warehouse and depot: {FEED}"
    )
    assert "Example Industries opens a third warehouse" in results(result.messages)[0]
    assert "Confirm it on the page" in result.messages[-1].content
    draft = await shown(quoin, ident)
    assert draft == {
        "id": watch,
        "topics": ["warehouse", "depot"],
        "sources": [FEED],
        "recipients": ["analyst"],
        "cadence": "daily",
        "withheld_terms": [],
        "status": "draft",
        "revision": draft["revision"],
    }
    assert (await confirm(quoin, watch, draft["revision"])).status == "succeeded"
    assert (await shown(quoin, ident))["status"] == "running"

    result = await ask(quoin, "analyst", ident, f"Pause {watch}")
    assert "The watch is paused" in result.messages[-1].content
    assert (await shown(quoin, ident))["status"] == "paused"
    again = await quoin.change("analyst", "pause_watch", watch_id=watch)
    assert (again.status, again.code) == ("precondition_failed", "not_running")
    resumed = await quoin.change("analyst", "resume_watch", watch_id=watch)
    assert resumed.status == "succeeded"
    assert (await shown(quoin, ident))["status"] == "running"


async def test_a_tool_of_the_other_state_is_refused(quoin: Quoin) -> None:
    ident, watch = await started(quoin)
    script = Script(("pause_watch", {"watch_id": watch}))
    result = await ask(quoin, "analyst", ident, "Pause it", script)
    assert result.stop_reason == "model_unavailable"
    assert offered(script.requests[0]) == {"preview_sources", "draft_watch"}


async def test_confirming_is_no_tool(quoin: Quoin) -> None:
    ident, watch = await started(quoin)
    draft = await drafted(quoin, watch)
    inputs = {"watch_id": watch, "revision": draft.result["revision"]}
    result = await ask(
        quoin, "analyst", ident, "Confirm it", Script(("confirm_watch", inputs))
    )
    assert result.stop_reason == "model_unavailable"
    assert (await shown(quoin, ident))["status"] == "draft"


async def test_a_change_needs_a_new_confirmation(quoin: Quoin) -> None:
    ident, watch = await confirmed(quoin)
    script = Script(
        ("draft_watch", {"watch_id": watch, **DRAFT, "recipients": ["me", "lead"]}),
        ("pause_watch", {"watch_id": watch}),
    )
    result = await ask(quoin, "analyst", ident, "Tell the lead too", script)
    assert offered(script.requests[0]) == {"pause_watch", "draft_watch"}
    assert offered(script.requests[1]) == {"preview_sources", "draft_watch"}
    assert result.stop_reason == "model_unavailable"
    assert (await shown(quoin, ident))["status"] == "draft"


async def test_what_changed_after_the_owner_read_it_is_not_confirmed(
    quoin: Quoin,
) -> None:
    _ident, watch = await started(quoin)
    read = await drafted(quoin, watch)
    await drafted(quoin, watch, recipients=["guest"])
    refused = await confirm(quoin, watch, read.result["revision"])
    assert (refused.status, refused.code) == ("precondition_failed", "watch_changed")
    assert (await confirm(quoin, watch, "")).status == "invalid"


async def test_a_withheld_term_never_leaves_the_host(quoin: Quoin) -> None:
    ident, watch = await started(quoin, "Northgate")
    sent = len(quoin.web.sent)
    for url in (
        "https://news.example/?q=north%67ate",
        "https://xn--northgate.example/feed",
    ):
        script = Script(
            ("preview_sources", {"watch_id": watch, "sources": [FEED, url]}),
            ("draft_watch", {"watch_id": watch, **DRAFT, "sources": [url]}),
        )
        result = await ask(quoin, "analyst", ident, "Go on", script)
        assert results(result.messages) == ["denied: withheld_term"] * 2
    assert len(quoin.web.sent) == sent


async def test_the_agent_works_on_the_watch_of_its_session_only(quoin: Quoin) -> None:
    _other, free = await started(quoin)
    ident, _watch = await started(quoin, "Northgate")
    sent = len(quoin.web.sent)
    script = Script(("preview_sources", {"watch_id": free, "sources": [FEED]}))
    result = await ask(quoin, "analyst", ident, "Go on", script)
    assert "x.batten.denied" in results(result.messages)[0]
    assert len(quoin.web.sent) == sent


async def test_another_person_reads_and_changes_none_of_it(quoin: Quoin) -> None:
    ident, watch = await confirmed(quoin)
    found = await quoin.call("lead", "session_watch", session_id=ident)
    assert found.result == {"watch": None}
    for outcome in (
        await quoin.call("lead", "preview_sources", watch_id=watch, sources=[FEED]),
        await quoin.change("lead", "draft_watch", watch_id=watch, **DRAFT),
        await quoin.change("lead", "pause_watch", watch_id=watch),
    ):
        assert (outcome.status, outcome.code) == ("not_found", "not_found")


async def test_a_session_starts_one_watch(quoin: Quoin) -> None:
    ident, _watch = await started(quoin, "Northgate")
    again = await quoin.change(
        "analyst", "start_watch", session_id=ident, withheld_terms=[]
    )
    assert (again.status, again.code) == ("precondition_failed", "conflict")
    assert (await shown(quoin, ident))["withheld_terms"] == ["Northgate"]


async def test_a_source_that_fails_does_not_hide_the_others(quoin: Quoin) -> None:
    _ident, watch = await started(quoin)
    gone = "https://nowhere.example/feed"
    found = await quoin.call(
        "analyst", "preview_sources", watch_id=watch, sources=[gone, FEED]
    )
    sources = found.result["sources"]
    assert isinstance(sources, list)
    assert [(s["url"], len(s["items"])) for s in sources] == [(gone, 0), (FEED, 2)]
    assert sources[0]["error"] == "page_not_readable"


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"topics": []}, "invalid"),
        ({"topics": "warehouse"}, "invalid"),
        ({"topics": ["two\nlines"]}, "invalid"),
        ({"sources": ["http://shelf-trade.example/news.xml"]}, "invalid"),
        ({"sources": ["https://127.0.0.1/"]}, "invalid"),
        ({"sources": [FEED] * 6}, "invalid"),
        ({"recipients": ["stranger"]}, "unknown_recipient"),
        ({"recipients": ["mailto:someone"]}, "unknown_recipient"),
        ({"cadence": "hourly"}, "invalid"),
    ],
)
async def test_a_watch_that_makes_no_sense_is_refused(
    quoin: Quoin, changes: dict[str, object], code: str
) -> None:
    _ident, watch = await started(quoin)
    refused = await drafted(quoin, watch, **changes)
    assert (refused.status, refused.code) == ("invalid", code)
