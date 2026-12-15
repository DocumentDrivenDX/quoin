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

from . import alerts, public_web
from .records import Records, Refused, choice, fields, ident, line
from .seed import PEOPLE
from .withheld import names, parse_terms

CADENCES = ("daily", "weekly")
MAX_TOPICS = 10
MAX_SOURCES = 5
MAX_RECIPIENTS = 5
MAX_FINDINGS = 50  # the newest, of one list
MAX_RUNS = 10  # the newest, in one view of coverage
CONFIRMED = ("running", "paused")
OPERATIONS = (
    Operation("start_watch", True),
    Operation("session_watch", False),
    Operation("list_watches", False),
    Operation("preview_sources", False),
    Operation("draft_watch", True),
    Operation("confirm_watch", True),
    Operation("pause_watch", True),
    Operation("resume_watch", True),
    Operation("list_findings", False),
    Operation("read_finding", False),
    Operation("watch_coverage", False),
)
TABLE_COMMANDS = (
    "add_watch",
    "get_watch",
    "list_watches",
    "change_watch",
    "confirm_watch",
    "pause_watch",
    "resume_watch",
    "list_findings",
    "get_finding",
    "get_item",
    "list_runs",
    "list_coverage",
    "list_alerts",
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
            "list_watches": self._list,
            "draft_watch": self._draft,
            "confirm_watch": self._confirm,
            "pause_watch": self._pause,
            "resume_watch": self._resume,
            "list_findings": self._findings,
            "read_finding": self._finding,
            "watch_coverage": self._coverage,
        }
        try:
            result = await answers[call.operation](call)
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        return OperationOutcome("succeeded", call.key or "", result)

    async def _start(self, call: OperationCall) -> dict[str, object]:
        given, terms = fields(call, "session_id", "withheld_terms")
        session = ident(given)
        watch = watch_id(call.actor.subject, session)
        await self._records.change(
            call,
            "add_watch",
            wat_id=watch,
            wat_session=session,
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

    async def _list(self, call: OperationCall) -> dict[str, object]:
        """The caller's watches, each with the session it is looked after in."""
        fields(call)
        found = await self._records.every(call, "list_watches")
        return {
            "watches": [
                {
                    "id": row["wat_id"],
                    "session_id": row["wat_session"],
                    "topics": row["wat_topics"].splitlines(),
                    "status": row["wat_status"],
                }
                for row in found.rows
            ],
            "more": found.more,
        }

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

    async def _findings(self, call: OperationCall) -> dict[str, object]:
        """The newest findings first."""
        (watch,) = (ident(v) for v in fields(call, "watch_id"))
        await self._records.one(call, "get_watch", wat_id=watch)
        found = await self._records.every(call, "list_findings", fin_watch=watch)
        rows = sorted(found.rows, key=lambda r: (r["fin_found_at"], r["fin_id"]))
        return {
            "findings": [_finding(row) for row in rows[: -MAX_FINDINGS - 1 : -1]],
            "more": found.more or len(rows) > MAX_FINDINGS,
        }

    async def _finding(self, call: OperationCall) -> dict[str, object]:
        """A finding with the item version it was found in, as it was collected."""
        watch, finding = (ident(v) for v in fields(call, "watch_id", "finding_id"))
        row = await self._records.one(call, "get_finding", fin_id=finding)
        if row["fin_watch"] != watch or row["fin_relevant"] != "yes":
            raise Refused("not_found", "not_found")
        item = await self._records.one(call, "get_item", ver_id=row["fin_item"])
        return {
            **_finding(row),
            "url": item["ver_url"],
            "published": item["ver_published"],
            "collected_at": item["ver_collected_at"],
            "sha256": item["ver_sha256"],
            "text": item["ver_text"],
        }

    async def _coverage(self, call: OperationCall) -> dict[str, object]:
        """The newest runs, and what became of each source in them. A run's window starts
        where the run before it started, so a day without a run shows as a longer window."""
        (watch,) = (ident(v) for v in fields(call, "watch_id"))
        await self._records.one(call, "get_watch", wat_id=watch)
        found = await self._records.every(call, "list_runs", run_watch=watch)
        rows = sorted(found.rows, key=lambda r: (r["run_started_at"], r["run_id"]))
        since = ["", *(row["run_started_at"] for row in rows)]
        runs: list[dict[str, object]] = []
        for row, start in list(zip(rows, since, strict=False))[: -MAX_RUNS - 1 : -1]:
            kept = await self._records.page(
                call, "list_coverage", cov_run=row["run_id"]
            )
            seen = {r["cov_source"]: r for r in kept.rows}
            runs.append(
                {
                    "from": start,
                    "to": row["run_started_at"],
                    "skipped": row["run_skipped"],
                    "sources": [
                        _covered(source, seen.get(source))
                        for source in row["run_sources"].splitlines()
                    ],
                }
            )
        counts = await alerts.counts(self._records, call, watch)
        return {"runs": runs, "alerts": counts}


def _finding(row: Mapping[str, str]) -> dict[str, object]:
    return {
        "id": row["fin_id"],
        "title": row["fin_title"],
        "source": row["fin_source"],
        "evidence": row["fin_evidence"],
        "found_at": row["fin_found_at"],
    }


def _covered(source: str, row: Mapping[str, str] | None) -> dict[str, object]:
    if row is None:
        return {"source": source, "result": "not_attempted"}
    return {
        "source": source,
        "result": row["cov_result"],
        "code": row["cov_code"],
        "found": int(row["cov_found"]),
        "unscreened": int(row["cov_unscreened"]),
    }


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
            {"title": item["title"], "published": item["published"]}
            for item in found.items
        ],
    }
