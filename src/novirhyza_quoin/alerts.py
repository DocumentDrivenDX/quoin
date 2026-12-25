"""One alert for each recipient and item version, through batten's notifications (WAT-04).

An alert is a record before it is a message. A run claims the record and only then sends, so an
alert is sent at most once: when a run is cut off in between, or the provider does not say whether
it took the message, the record stays `unsure` and nothing sends it again.
"""

from __future__ import annotations

import hashlib
from collections import Counter
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from batten.capabilities import Context, NotifyBindingConfig
from batten.contracts import OperationCall
from batten.notify import (
    Backend,
    ChannelBinding,
    Limits,
    NotifyError,
    Template,
    channel,
)
from batten.notify.memory import MemoryDirectory

from .brief import shortened
from .records import Records, Refused
from .seed import PEOPLE

CHANNEL = "watch-alerts"
TEMPLATE = "new-finding"
SETTINGS: list[dict[str, object]] = [
    {"id": CHANNEL, "kind": "email", "templates": [TEMPLATE]}
]
NO_CHANNEL = "no_channel"
# An alert that has waited this long is expired and never sent. Fourteen days is two cycles of
# a weekly watch: long enough for a mail channel to be configured, short enough that adding one
# does not send a backlog of stale news.
EXPIRES_AFTER = timedelta(days=14)
STATES = ("waiting", "sent", "refused", "unsure", "expired")
MAX_EVIDENCE = 1_000  # characters; batten takes 1,024 of one value
WRITES = ("add_alert", "adopt_alert", "claim_alert", "settle_alert")
READS = ("get_alert", "list_waiting_alerts", "list_alerts")


def binding(backend: Backend) -> NotifyBindingConfig:
    """The operator's part: the wording, the ceilings and everybody's address."""
    template = Template("New for your watch: $title", "$title\n\n$evidence\n\n$url\n")
    return NotifyBindingConfig(
        {CHANNEL: ChannelBinding(backend, {TEMPLATE: template}, Limits(sends=100))},
        MemoryDirectory({(p, "email"): f"{p}@people.example" for p in PEOPLE}),
    )


async def record(
    records: Records,
    call: OperationCall,
    watch: Mapping[str, str],
    version: str,
    finding: str,
) -> None:
    """An alert for each recipient who has none for this item version, from any watch."""
    for person in watch["wat_recipients"].splitlines():
        digest = hashlib.sha256(f"{person}\n{version}".encode()).hexdigest()
        alert = f"alert-{digest[:16]}"
        about = {"al_watch": watch["wat_id"], "al_finding": finding}
        held = (await records.page(call, "get_alert", al_id=alert)).rows
        try:
            if not held:
                await records.change(
                    _keyed(call, alert, "add"),
                    "add_alert",
                    al_id=alert,
                    al_recipient=person,
                    al_owner=watch["wat_owner"],
                    al_state="waiting",
                    **about,
                )
            elif held[0]["al_state"] == "waiting":
                # The other watch may never run again, so this one takes the alert over.
                await records.change(
                    _keyed(call, alert, "adopt"),
                    "adopt_alert",
                    al_id=alert,
                    al_owner=watch["wat_owner"],
                    **about,
                )
        except Refused as error:
            if error.code not in {"conflict", "not_found"}:
                raise  # those two say that another run has just recorded or sent it


async def send(
    records: Records,
    call: OperationCall,
    context: Context,
    watch: Mapping[str, str],
    active: Callable[[Context, str], Awaitable[bool]],
) -> int:
    """Send what waits for this watch, to the recipients it has now and who are still here.
    An alert that has waited longer than `EXPIRES_AFTER` is marked `expired` and never sent.
    Returns how many were kept waiting because the deployment has no mail channel: they are
    recorded, nothing was tried, and a run after a channel is configured sends them."""
    unsent = 0
    waiting = await records.every(call, "list_waiting_alerts", al_watch=watch["wat_id"])
    recipients = watch["wat_recipients"].splitlines()
    configured = _configured(context)
    for row in waiting.rows:
        alert = row["al_id"]
        if await _old(records, call, row):
            await _close(records, call, alert, "expired")
            continue
        if row["al_recipient"] not in recipients or not await active(
            context, row["al_recipient"]
        ):
            continue
        if not configured:  # no attempt: nothing to send through
            unsent += 1
            continue
        if not await _close(records, call, alert, None):
            continue  # another run has it
        state = await _deliver(records, call, context, row)
        if state == NO_CHANNEL:
            unsent += 1
            state = "waiting"
        if state != "unsure":
            await _settle(records, call, alert, state)
    return unsent


def _configured(context: Context) -> bool:
    """Whether the deployment has the watch-alerts channel at all."""
    try:
        channel(context, CHANNEL)
    except NotifyError as error:
        if error.code == "unknown_channel":
            return False
    return True


async def _old(records: Records, call: OperationCall, row: Mapping[str, str]) -> bool:
    finding = await records.one(call, "get_finding", fin_id=row["al_finding"])
    found = datetime.fromisoformat(finding["fin_found_at"].replace("Z", "+00:00"))
    return datetime.now(UTC) - found > EXPIRES_AFTER


async def _claim(records: Records, call: OperationCall, alert: str) -> bool:
    try:
        await records.change(_keyed(call, alert, "claim"), "claim_alert", al_id=alert)
    except Refused as error:
        if error.code in {"conflict", "not_found"}:
            return False
        raise
    return True


async def _settle(
    records: Records, call: OperationCall, alert: str, state: str
) -> None:
    await records.change(
        _keyed(call, alert, "settle"), "settle_alert", al_id=alert, al_state=state
    )


async def _close(
    records: Records, call: OperationCall, alert: str, state: str | None
) -> bool:
    """Claim an alert; with a state, settle it at once (the only way out of `waiting`)."""
    if not await _claim(records, call, alert):
        return False
    if state is not None:
        await _settle(records, call, alert, state)
    return True


async def counts(records: Records, call: OperationCall, watch: str) -> dict[str, int]:
    """How many of a watch's alerts are in each state, since it began."""
    found = await records.every(call, "list_alerts", al_watch=watch)
    held = Counter(row["al_state"] for row in found.rows)
    return {state: held[state] for state in STATES}


async def _deliver(
    records: Records, call: OperationCall, context: Context, row: Mapping[str, str]
) -> str:
    finding = await records.one(call, "get_finding", fin_id=row["al_finding"])
    item = await records.one(call, "get_item", ver_id=finding["fin_item"])
    try:
        await channel(context, CHANNEL).send(
            row["al_recipient"],
            TEMPLATE,
            {
                "title": item["ver_title"] or item["ver_url"],
                "evidence": _evidence(finding["fin_evidence"]),
                "url": item["ver_url"],
            },
            key=row["al_id"],
        )
    except NotifyError as error:
        if error.code == "backpressure":  # nothing was sent; the next run tries again
            return "waiting"
        if (
            error.code == "unknown_channel"
        ):  # no mail channel is configured (decision D4)
            return NO_CHANNEL
        if error.code in {"recipient_refused", "invalid_request"}:
            return "refused"
        return "unsure"
    return "sent"


def _evidence(text: str) -> str:
    """What fits in a message. Evidence that goes on says so, and stops after a whole word."""
    if len(text) <= MAX_EVIDENCE:
        return text
    return shortened(text, MAX_EVIDENCE - 6).rstrip() + " [...]"


def _keyed(call: OperationCall, alert: str, step: str) -> OperationCall:
    return replace(call, key=f"{call.key}:{alert}:{step}")
