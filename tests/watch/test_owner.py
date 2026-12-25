"""A scheduled run works for the person who set the watch up, as the application, and skips when
that person is not admitted. Whether runs may ask is open (D8): without it every run is skipped."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, cast

import pytest
from turns import frames
from watches import rows, running

from novirhyza_quoin import alerts
from novirhyza_quoin.host import run_watches
from novirhyza_quoin.model import SERVICE

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

SKIPPED = "SELECT run_skipped FROM quoin_app.watch_runs WHERE run_watch = %s"
STATE = "SELECT al_state FROM quoin_app.watch_alerts WHERE al_watch = %s"


async def test_a_run_for_an_admitted_owner_collects_and_alerts_as_the_application(
    quoin: Quoin,
) -> None:
    _ident, watch = await running(quoin)
    mark = len(frames(quoin))
    assert await run_watches(quoin.host, "daily") == {"succeeded": 1}
    assert rows(quoin, SKIPPED, watch) == [("",)]
    assert [m.address.split("@")[0] for m in quoin.mail.messages] == ["analyst"]
    assert rows(quoin, STATE, watch) == [("sent",)]
    # Every call of the firing is the application's batch identity; no person acted. The
    # question about the owner was put by it too.
    made = frames(quoin)[mark:]
    assert {str(f["actor"]) for f in made} == {SERVICE}
    assert "people:read:roster" in {str(f["operation"]) for f in made}


async def test_the_answer_switched_off_skips_every_run_as_before(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ident, watch = await running(quoin)
    quoin.mail.messages.clear()
    admission = cast(Any, quoin.local.application).collecting.admission
    monkeypatch.setattr(admission, "asks", False)
    sent = len(quoin.web.sent)
    mark = len(frames(quoin))
    assert await run_watches(quoin.host, "daily") == {"succeeded": 1}
    assert rows(quoin, SKIPPED, watch)[-1] == ("owner_not_active",)
    assert len(quoin.web.sent) == sent and quoin.mail.messages == []
    # Nothing was asked of the host either.
    asked = {str(f["operation"]) for f in frames(quoin)[mark:]}
    assert "people:read:roster" not in asked


async def test_with_no_mail_channel_the_alert_is_recorded_and_nothing_is_sent(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ident, watch = await running(quoin, recipients=["reviewer"])
    quoin.mail.messages.clear()
    mark = len(frames(quoin))
    with monkeypatch.context() as unconfigured:
        unconfigured.setattr(alerts, "CHANNEL", "not-configured")
        assert await run_watches(quoin.host, "daily") == {"succeeded": 1}
    assert quoin.mail.messages == []
    assert rows(quoin, STATE, watch) == [
        ("waiting",)
    ]  # recorded, and kept for a channel
    said = [str(f.get("code")) for f in frames(quoin)[mark:]]
    assert "alerts_not_sent_no_channel:1" in said
    # A run after a channel is configured sends it.
    assert await run_watches(quoin.host, "daily") == {"succeeded": 1}
    assert [m.address.split("@")[0] for m in quoin.mail.messages] == ["reviewer"]
    assert rows(quoin, STATE, watch) == [("sent",)]


async def test_an_alert_that_waited_too_long_is_expired_and_never_sent(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ident, watch = await running(quoin, recipients=["lead"])
    quoin.mail.messages.clear()
    with monkeypatch.context() as unconfigured:
        unconfigured.setattr(alerts, "CHANNEL", "not-configured")
        await run_watches(quoin.host, "daily")
        assert rows(quoin, STATE, watch) == [("waiting",)]
        rows(
            quoin,
            "UPDATE quoin_app.watch_findings SET fin_found_at = %s WHERE fin_watch = %s",
            "2020-01-01T00:00:00Z",
            watch,
        )
        await run_watches(quoin.host, "daily")
    assert rows(quoin, STATE, watch) == [("expired",)]
    seen = await quoin.call("analyst", "watch_coverage", watch_id=watch)
    assert cast(Any, seen.result["alerts"])["expired"] == 1  # the owner can see it
    # A channel arrives: the expired alert is not sent.
    await run_watches(quoin.host, "daily")
    assert quoin.mail.messages == []
    assert rows(quoin, STATE, watch) == [("expired",)]


async def test_a_run_for_an_owner_who_is_no_longer_admitted_is_skipped(
    quoin: Quoin,
) -> None:
    """Last in this file: nobody can be let back in."""
    _ident, watch = await running(quoin, person="guest", cadence="weekly")
    quoin.local.identities.revoke("guest")
    sent = len(quoin.web.sent)
    quoin.mail.messages.clear()
    await run_watches(quoin.host, "weekly")
    assert len(quoin.web.sent) == sent and quoin.mail.messages == []
    assert rows(quoin, SKIPPED, watch) == [("owner_not_active",)]
