"""Scheduled runs of a watch: what they collect and find, and when they do nothing."""

from __future__ import annotations

from collections.abc import AsyncIterator
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from batten.contracts import Actor
from tether.client import ModelRequest, StreamItem
from turns import ask, frames
from watches import FEED, Verdict, revised, rows, running, started

from novirhyza_quoin.collect import JOB, OPERATIONS
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.host import run_watches
from novirhyza_quoin.model import SERVICE
from novirhyza_quoin.recorded import FEEDS, Recorded

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

OPENED, PAINT = FEEDS[FEED]
COLLECTED = ("add_run", "add_coverage", "add_item", "add_finding", "add_alert")
GONE = "https://nowhere.example/feed"


async def found(
    quoin: Quoin, watch: str, person: str = "analyst"
) -> list[dict[str, object]]:
    outcome = await quoin.call(person, "list_findings", watch_id=watch)
    findings = outcome.result["findings"]
    assert isinstance(findings, list)
    return findings


async def covered(quoin: Quoin, watch: str) -> list[dict[str, object]]:
    outcome = await quoin.call("analyst", "watch_coverage", watch_id=watch)
    runs = outcome.result["runs"]
    assert isinstance(runs, list)
    return runs


def asked_of(quoin: Quoin, mark: int) -> int:
    return len(quoin.web.sent) - mark


async def test_a_run_finds_what_is_new_once(quoin: Quoin) -> None:
    ident, watch = await running(quoin)
    assert await run_watches(quoin.host, "daily") == {"succeeded": 1}
    (finding,) = await found(quoin, watch)
    assert finding["title"] == OPENED.title
    assert finding["source"] == FEED
    assert str(finding["evidence"]) in f"{OPENED.title}\n{OPENED.text}"
    read = await quoin.call(
        "analyst", "read_finding", watch_id=watch, finding_id=finding["id"]
    )
    assert (read.result["text"], read.result["url"]) == (OPENED.text, OPENED.url)
    assert read.result["published"] == OPENED.published

    await run_watches(quoin.host, "daily")
    assert await found(quoin, watch) == [finding]
    second, first = await covered(quoin, watch)
    assert first["from"] == "" and second["from"] == first["to"]
    assert first["sources"] == [
        {"source": FEED, "result": "collected", "code": "", "found": 1, "unscreened": 0}
    ]
    assert second["sources"] == [
        {"source": FEED, "result": "collected", "code": "", "found": 0, "unscreened": 0}
    ]

    result = await ask(quoin, "analyst", ident, f"What is new in {watch}?")
    assert f"[{finding['id']}]" in result.messages[-1].content


async def test_an_item_is_judged_again_only_when_it_changes(quoin: Quoin) -> None:
    _ident, watch = await running(quoin)
    await run_watches(quoin.host, "daily")
    changed = replace(PAINT, text="Paint for a warehouse got dearer this week.")
    quoin.web.feeds[FEED] = (OPENED, changed)
    quoin.switch.model = model = Verdict(
        {"relevant": True, "evidence": "Paint for a warehouse got dearer this week."}
    )
    await run_watches(quoin.host, "daily")
    texts = [request.messages[-1].content for request in model.requests]
    assert texts and all("got dearer" in text for text in texts)
    assert {f["title"] for f in await found(quoin, watch)} == {
        OPENED.title,
        PAINT.title,
    }


async def test_new_topics_judge_the_same_items_again(quoin: Quoin) -> None:
    _ident, watch = await running(quoin)
    await run_watches(quoin.host, "daily")
    await revised(quoin, watch, topics=["paint", "warehouse"])
    await run_watches(quoin.host, "daily")
    assert sorted(str(f["title"]) for f in await found(quoin, watch)) == sorted(
        [OPENED.title, PAINT.title]
    )


@pytest.mark.parametrize(
    "answer",
    [
        {"relevant": True, "evidence": "The company opened nine warehouses in May."},
        {"relevant": True, "evidence": "warehouse"},
        {"relevant": True, "evidence": "dustries opened a third warehouse this week."},
        {"relevant": "yes"},
        "nothing",
    ],
)
async def test_evidence_that_is_not_in_the_item_is_no_finding(
    quoin: Quoin, answer: object
) -> None:
    _ident, watch = await running(quoin)
    quoin.switch.model = Verdict(answer)
    await run_watches(quoin.host, "daily")
    assert await found(quoin, watch) == []
    (run,) = await covered(quoin, watch)
    assert run["sources"] == [
        {"source": FEED, "result": "collected", "code": "", "found": 0, "unscreened": 2}
    ]
    quoin.switch.model = DemoModel()
    await run_watches(quoin.host, "daily")
    assert len(await found(quoin, watch)) == 1


async def test_coverage_shows_a_source_that_fails(quoin: Quoin) -> None:
    _ident, watch = await running(quoin, sources=[GONE, FEED])
    quoin.web.feeds[FEED] = tuple(
        Recorded(f"https://shelf-trade.example/{n}", f"Paint {n}", "Nothing new.")
        for n in range(21)
    )
    await run_watches(quoin.host, "daily")
    (run,) = await covered(quoin, watch)
    sources = run["sources"]
    assert isinstance(sources, list)
    assert [(s["source"], s["result"], s["code"], s["found"]) for s in sources] == [
        (GONE, "failed", "page_not_readable", 0),
        (FEED, "collected", "more_items_than_read", 0),
    ]


async def test_a_change_during_a_run_stops_it(quoin: Quoin) -> None:
    page = "https://example-industries.example/about"
    _ident, watch = await running(quoin, sources=[FEED, page], topics=["pausing"])

    class Pausing(Verdict):
        async def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
            if "pausing" in request.messages[-1].content:
                await quoin.change("analyst", "pause_watch", watch_id=watch)
            async for item in super().stream(request):
                yield item

    quoin.switch.model = Pausing({"relevant": False, "evidence": ""})
    await run_watches(quoin.host, "daily")
    (run,) = await covered(quoin, watch)
    sources = run["sources"]
    assert isinstance(sources, list)
    assert [s["result"] for s in sources] == ["collected", "not_attempted"]


async def test_only_a_confirmed_watch_of_the_cadence_runs(quoin: Quoin) -> None:
    _ident, paused = await running(quoin, cadence="weekly")
    await quoin.change("analyst", "pause_watch", watch_id=paused)
    _ident, draft = await started(quoin)
    sent = len(quoin.web.sent)
    assert await run_watches(quoin.host, "weekly") == {}
    assert asked_of(quoin, sent) == 0
    assert await covered(quoin, paused) == await covered(quoin, draft) == []


async def test_what_a_run_keeps_belongs_to_the_owner(quoin: Quoin) -> None:
    _ident, watch = await running(quoin)
    await run_watches(quoin.host, "daily")
    (finding,) = await found(quoin, watch)
    for outcome in (
        await quoin.call("lead", "list_findings", watch_id=watch),
        await quoin.call("lead", "watch_coverage", watch_id=watch),
        await quoin.call(
            "lead", "read_finding", watch_id=watch, finding_id=finding["id"]
        ),
    ):
        assert (outcome.status, outcome.code) == ("not_found", "not_found")
    _ident, other = await running(quoin, cadence="weekly")
    crossed = await quoin.call(
        "analyst", "read_finding", watch_id=other, finding_id=finding["id"]
    )
    assert crossed.status == "not_found"


async def test_the_newest_findings_come_first(quoin: Quoin) -> None:
    """More than one page of the database's answer, and more than one answer holds."""
    _ident, watch = await running(quoin)
    rows(
        quoin,
        "INSERT INTO quoin_app.watch_findings SELECT md5(n::text), %s, 'quoin_analyst', "
        "'item', 'source', n::text, 'yes', 'evidence', lpad(n::text, 4, '0') "
        "FROM generate_series(1, 120) AS n",
        watch,
    )
    outcome = await quoin.call("analyst", "list_findings", watch_id=watch)
    assert outcome.result["more"] is True
    titles = [f["title"] for f in await found(quoin, watch)]
    assert titles == [str(n) for n in range(120, 70, -1)]


async def test_a_run_is_the_application_and_never_a_person(quoin: Quoin) -> None:
    _ident, watch = await running(quoin)
    mark, calls = len(frames(quoin)), len(quoin.web.headers)
    await run_watches(quoin.host, "daily")
    made = [
        f
        for f in frames(quoin)[mark:]
        if any(part in str(f["operation"]) for part in ("public-web", "model:", JOB))
    ]
    assert made
    assert {str(f["actor"]) for f in made} == {SERVICE}
    for headers in quoin.web.headers[calls:]:
        assert {name.lower() for name in headers} <= {"accept", "traceparent"}
    recorded = quoin.recorded()
    for text in (OPENED.text, OPENED.title, FEED):
        assert text not in recorded
    # A person cannot start a run, and neither can one who signs in as the service.
    for operation in OPERATIONS:
        inputs = {"watch_id": watch} if operation.id == JOB else {}
        for who in ("analyst", SERVICE):
            refused = await quoin.change(who, operation.id, **inputs)
            assert refused.status == "denied", (who, operation.id, refused)


async def test_a_run_reaches_tables_only_as_the_batch_role(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """In a job on Databricks the execution's table port refuses every call."""
    _ident, watch = await running(quoin)

    async def refuse(actor: Actor, command: str, *_: object, **__: object) -> object:
        raise AssertionError(f"{actor.kind} used {command} through the table port")

    mark = len(frames(quoin))
    with monkeypatch.context() as job:
        job.setattr(quoin.local.tables.provider, "execute", refuse)
        assert await run_watches(quoin.host, "daily") == {"succeeded": 1}
    assert len(await found(quoin, watch)) == 1
    used = {str(f["operation"]) for f in frames(quoin)[mark:]}
    assert {"tables:batch:get_watch", "tables:batch:add_finding"} <= used

    # Nobody makes a run's writes, and a person's read keeps to their own rows.
    for command in (*COLLECTED, "list_running_watches"):
        refused = await quoin.change("analyst", f"tables.{command}")
        assert refused.status == "denied", (command, refused)
    other = await quoin.call("lead", "watch_coverage", watch_id=watch)
    assert other.status == "not_found"


async def test_a_run_for_an_owner_who_left_is_skipped(quoin: Quoin) -> None:
    """Last in this file: nobody can be let back in."""
    _ident, watch = await running(quoin, person="guest", cadence="weekly")
    quoin.local.identities.revoke("guest")
    sent = len(quoin.web.sent)
    quoin.switch.model = model = Verdict({"relevant": False, "evidence": ""})
    await run_watches(quoin.host, "weekly")
    assert asked_of(quoin, sent) == 0
    assert model.requests == []
    kept = rows(
        quoin,
        "SELECT run_skipped FROM quoin_app.watch_runs WHERE run_watch = %s",
        watch,
    )
    assert kept == [("owner_not_active",)]
