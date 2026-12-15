"""Topic watches: what to look for, where, and who is told (FEAT-014).

A person starts the watch of a session by listing the terms that must not leave the host. The
agent drafts the watch, its owner confirms what they read, and any later change is a draft again.
A watch belongs to the person who started it; nobody else reads it.
"""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable, Mapping, Sequence

from batten.capabilities import Context, Hook, Proceed
from batten.contracts import Operation, OperationCall, OperationOutcome

from . import public_web
from .records import Records, Refused, choice, fields, ident, line
from .seed import PEOPLE
from .withheld import names, parse_terms

CADENCES = ("daily", "weekly")
MAX_TOPICS = 10
MAX_SOURCES = 5
MAX_RECIPIENTS = 5
CONFIRMED = ("running", "paused")
OPERATIONS = (
    Operation("start_watch", True),
    Operation("session_watch", False),
    Operation("preview_sources", False),
    Operation("draft_watch", True),
    Operation("confirm_watch", True),
    Operation("pause_watch", True),
    Operation("resume_watch", True),
)
TABLE_COMMANDS = (
    "add_watch",
    "get_watch",
    "change_watch",
    "confirm_watch",
    "pause_watch",
    "resume_watch",
)


def watch_id(person: str, session: str) -> str:
    """A session has one watch, found from the session alone."""
    return "wat-" + hashlib.sha256(f"{person}\n{session}".encode()).hexdigest()[:16]


def _list(value: object, limit: int) -> tuple[str, ...]:
    """One or more different lines of text."""
    if (
        not isinstance(value, Sequence)
        or isinstance(value, str)
        or not 1 <= len(value) <= limit
    ):
        raise Refused("invalid", "invalid")
    return tuple(dict.fromkeys(line(item, 500) for item in value))


def _sources(value: object, withheld: str) -> tuple[str, ...]:
    """Public addresses that name no withheld term: a source is asked for by its address."""
    urls = tuple(public_web.page_url(url) for url in _list(value, MAX_SOURCES))
    if any(names(url, withheld.splitlines()) for url in urls):
        raise Refused("denied", "withheld_term")
    return urls


def _recipients(value: object, owner: str) -> tuple[str, ...]:
    found = tuple(
        dict.fromkeys(
            owner if who == "me" else who for who in _list(value, MAX_RECIPIENTS)
        )
    )
    if not set(found) <= set(PEOPLE):
        raise Refused("invalid", "unknown_recipient")
    return found


def _watch(row: Mapping[str, str]) -> dict[str, object]:
    return {
        "id": row["wat_id"],
        "topics": row["wat_topics"].splitlines(),
        "sources": row["wat_sources"].splitlines(),
        "recipients": row["wat_recipients"].splitlines(),
        "cadence": row["wat_cadence"],
        "withheld_terms": row["wat_withheld"].splitlines(),
        "status": row["wat_status"],
        "revision": row["wat_revision"],
    }


class WatchOperations:
    """`batten.contracts.Execution.invoke` for the operations above, after their hooks."""

    def __init__(self, records: Records) -> None:
        self._records = records

    async def invoke(self, call: OperationCall) -> OperationOutcome:
        answers: dict[str, Callable[[OperationCall], Awaitable[dict[str, object]]]] = {
            "start_watch": self._start,
            "session_watch": self._of_session,
            "draft_watch": self._draft,
            "confirm_watch": self._confirm,
            "pause_watch": self._pause,
            "resume_watch": self._resume,
        }
        try:
            result = await answers[call.operation](call)
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        return OperationOutcome("succeeded", call.key or "", result)

    async def _start(self, call: OperationCall) -> dict[str, object]:
        session, terms = fields(call, "session_id", "withheld_terms")
        watch = watch_id(call.actor.subject, ident(session))
        await self._records.change(
            call,
            "add_watch",
            wat_id=watch,
            wat_withheld="\n".join(parse_terms(terms)),
            wat_topics="",
            wat_sources="",
            wat_recipients="",
            wat_cadence="",
            wat_status="draft",
            wat_revision="",
        )
        return {"watch_id": watch}

    async def _of_session(self, call: OperationCall) -> dict[str, object]:
        """The session's watch, for the page and the facts."""
        (session,) = fields(call, "session_id")
        watch = watch_id(call.actor.subject, ident(session))
        found = await self._records.page(call, "get_watch", wat_id=watch)
        return {"watch": _watch(found.rows[0]) if found.rows else None}

    async def _draft(self, call: OperationCall) -> dict[str, object]:
        watch, topics, sources, recipients, cadence = fields(
            call, "watch_id", "topics", "sources", "recipients", "cadence"
        )
        watch = ident(watch)
        row = await self._records.one(call, "get_watch", wat_id=watch)
        revision = hashlib.sha256((call.key or "").encode()).hexdigest()[:16]
        await self._records.change(
            call,
            "change_watch",
            wat_id=watch,
            wat_topics="\n".join(_list(topics, MAX_TOPICS)),
            wat_sources="\n".join(_sources(sources, row["wat_withheld"])),
            wat_recipients="\n".join(_recipients(recipients, call.actor.subject)),
            wat_cadence=choice(cadence, CADENCES),
            wat_revision=revision,
        )
        return {"watch_id": watch, "revision": revision}

    async def _confirm(self, call: OperationCall) -> dict[str, object]:
        """Start what the owner read. A draft changed since then is refused."""
        watch, revision = (ident(v) for v in fields(call, "watch_id", "revision"))
        if call.phase == "invoke":
            row = await self._records.one(call, "get_watch", wat_id=watch)
            if row["wat_revision"] != revision:
                raise Refused("precondition_failed", "watch_changed")
            if row["wat_status"] != "draft":
                raise Refused("precondition_failed", "already_confirmed")
        await self._records.change(
            call, "confirm_watch", wat_id=watch, wat_revision=revision
        )
        return {"watch_id": watch}

    async def _pause(self, call: OperationCall) -> dict[str, object]:
        return await self._switch(call, "pause_watch", "running", "not_running")

    async def _resume(self, call: OperationCall) -> dict[str, object]:
        return await self._switch(call, "resume_watch", "paused", "not_paused")

    async def _switch(
        self, call: OperationCall, command: str, needed: str, code: str
    ) -> dict[str, object]:
        (watch,) = (ident(v) for v in fields(call, "watch_id"))
        if call.phase == "invoke":
            row = await self._records.one(call, "get_watch", wat_id=watch)
            if row["wat_status"] != needed:
                raise Refused("precondition_failed", code)
        await self._records.change(call, command, wat_id=watch)
        return {"watch_id": watch}


class WatchHooks:
    """Batten runs these before the operation, with a connection to the public web."""

    records: Records  # set when the host opens the tables

    def hooks(self) -> dict[str, Hook]:
        return {"preview_sources": self._preview}

    async def _preview(
        self, call: OperationCall, context: Context, _proceed: Proceed
    ) -> OperationOutcome:
        """What each source shows now. Nothing is kept."""
        try:
            watch, given = fields(call, "watch_id", "sources")
            row = await self.records.one(call, "get_watch", wat_id=ident(watch))
            shown = [
                await _shown(context, url)
                for url in _sources(given, row["wat_withheld"])
            ]
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        return OperationOutcome("succeeded", call.key or "", {"sources": shown})


async def _shown(context: Context, url: str) -> dict[str, object]:
    try:
        found = await public_web.items(context, url)
    except Refused as error:  # the others are still worth seeing
        return {"url": url, "error": error.code, "items": []}
    return {
        "url": url,
        "items": [
            {"title": item["title"], "published": item["published"]} for item in found
        ],
    }
