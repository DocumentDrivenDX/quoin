"""Alerts: each recipient hears of an item version at most once."""

from __future__ import annotations

from collections import Counter
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from batten.notify import NotifyError
from turns import frames
from watches import FEED, revised, rows, running

from novirhyza_quoin.collect import JOB
from novirhyza_quoin.host import run_watches
from novirhyza_quoin.recorded import FEEDS

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

OPENED, _PAINT = FEEDS[FEED]


@pytest.fixture(autouse=True)
def _fresh(quoin: Quoin, request: pytest.FixtureRequest) -> None:
    """An item version no other test has told anybody about."""
    item = replace(OPENED, text=f"{OPENED.text} Seen by {request.node.name}.")
    quoin.web.feeds[FEED] = (item,)


def told(quoin: Quoin) -> Counter[str]:
    return Counter(m.address.split("@")[0] for m in quoin.mail.messages)


async def alerts(quoin: Quoin, watch: str, person: str = "analyst") -> dict[str, int]:
    outcome = await quoin.call(person, "watch_coverage", watch_id=watch)
    counts = outcome.result["alerts"]
    assert isinstance(counts, dict)
    return {state: n for state, n in counts.items() if n}


async def test_each_recipient_is_told_once(quoin: Quoin) -> None:
    _ident, watch = await running(quoin, recipients=["me", "reviewer"])
    await run_watches(quoin.host, "daily")
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {"analyst": 1, "reviewer": 1}
    (message, _other) = quoin.mail.messages
    assert message.subject == f"New for your watch: {OPENED.title}"
    assert OPENED.url in message.body
    assert await alerts(quoin, watch) == {"sent": 2}
    for text in ("@people.example", OPENED.title):
        assert text not in quoin.recorded()


async def test_a_changed_item_is_told_again_once(quoin: Quoin) -> None:
    await running(quoin)
    await run_watches(quoin.host, "daily")
    (item,) = quoin.web.feeds[FEED]
    quoin.web.feeds[FEED] = (replace(item, text=f"{item.text} It is full already."),)
    await run_watches(quoin.host, "daily")
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {"analyst": 2}


async def test_two_watches_tell_one_person_once(quoin: Quoin) -> None:
    _ident, first = await running(quoin)
    _ident, second = await running(quoin, person="lead", recipients=["analyst", "me"])
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {"analyst": 1, "lead": 1}
    mine = await alerts(quoin, first)
    theirs = await alerts(quoin, second, "lead")
    assert Counter(mine) + Counter(theirs) == {"sent": 2}


async def test_an_alert_that_may_have_been_sent_is_not_sent_again(
    quoin: Quoin,
) -> None:
    _ident, watch = await running(quoin)
    quoin.mail.fail = True  # the provider breaks off without saying what it did
    await run_watches(quoin.host, "daily")
    quoin.mail.fail = False
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {}
    assert await alerts(quoin, watch) == {"unsure": 1}
    # Both runs say so in the audit log, so it stays in sight.
    ended = [
        (f["status"], f["code"])
        for f in frames(quoin)
        if f["operation"] == JOB
        and f.get("attributes") == {"watch": watch}
        and f["status"] != "started"
    ]
    assert ended == [("succeeded", "alerts_unsure:1")] * 2


async def test_an_alert_that_was_held_back_goes_out_later(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ident, watch = await running(quoin)

    async def full(_message: object) -> str:
        raise NotifyError("backpressure")

    with monkeypatch.context() as patch:
        patch.setattr(quoin.mail, "deliver", full)
        await run_watches(quoin.host, "daily")
    assert await alerts(quoin, watch) == {"waiting": 1}
    # Its watch stops, and another finds the same item.
    await quoin.change("analyst", "pause_watch", watch_id=watch)
    _ident, other = await running(quoin, person="lead", recipients=["analyst"])
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {"analyst": 1}
    assert await alerts(quoin, other, "lead") == {"sent": 1}


async def test_a_recipient_taken_off_the_watch_is_not_told(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ident, watch = await running(quoin, recipients=["me", "lead"])

    async def full(_message: object) -> str:
        raise NotifyError("backpressure")

    with monkeypatch.context() as patch:
        patch.setattr(quoin.mail, "deliver", full)
        await run_watches(quoin.host, "daily")
    await revised(quoin, watch, recipients=["me"])
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {"analyst": 1}


async def test_a_run_for_an_owner_who_left_tells_nobody(quoin: Quoin) -> None:
    """Last in this file: nobody can be let back in."""
    _ident, watch = await running(quoin, person="guest", recipients=["me", "analyst"])
    _ident, other = await running(quoin, recipients=["guest", "me"])
    quoin.local.identities.revoke("guest")
    await run_watches(quoin.host, "daily")
    assert told(quoin) == {"analyst": 1}
    assert await alerts(quoin, other) == {"waiting": 1, "sent": 1}
    kept = rows(
        quoin, "SELECT al_id FROM quoin_app.watch_alerts WHERE al_watch = %s", watch
    )
    assert kept == []
