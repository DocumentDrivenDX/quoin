"""Company research: its records, its public-web tools, and the rules both keep (FEAT-013).

A person confirms which company is meant, and the terms that must not leave the host, before
anything is looked up. Every page relied on is archived, and later stages read the archive only.
Records belong to the person who started the research; nobody else reads them.
"""

from __future__ import annotations

import hashlib
from collections.abc import Awaitable, Callable, Mapping, Sequence
from datetime import UTC, datetime

from batten.capabilities import Context, Hook, Proceed
from batten.contracts import Operation, OperationCall, OperationOutcome

from . import public_web
from .records import Records, Refused, ident
from .withheld import comparable, names

TRACKS = ("business_model", "financials", "leadership", "competitors", "technology")
KINDS = ("public", "private", "nonprofit")
MAX_TERMS = 20
MAX_LINE = 200
OPERATIONS = (
    Operation("propose_subject", True),
    Operation("read_subject", False),
    Operation("confirm_subject", True),
    Operation("reopen_subject", True),
    Operation("research_progress", False),
    Operation("web_search", False),
    Operation("site_map", False),
    Operation("public_filings", False),
    Operation("fetch_page", True),
    Operation("read_source", False),
)
TABLE_COMMANDS = (
    "add_subject",
    "get_subject",
    "list_session_subjects",
    "confirm_subject",
    "reopen_subject",
    "add_source",
    "get_source",
    "list_sources",
)


def _line(value: object) -> str:
    """One line of text with something in it."""
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > MAX_LINE
        or not value.isprintable()
    ):
        raise Refused("invalid", "invalid")
    return value.strip()


def _choice(value: object, allowed: Sequence[str]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise Refused("invalid", "invalid")
    return value


def _terms(value: object) -> tuple[str, ...]:
    if (
        not isinstance(value, Sequence)
        or isinstance(value, str)
        or len(value) > MAX_TERMS
    ):
        raise Refused("invalid", "invalid")
    terms = tuple(_line(term) for term in value)
    if not all(comparable(term) for term in terms):  # nothing in it could be recognised
        raise Refused("invalid", "invalid")
    return terms


def _fields(call: OperationCall, *names: str) -> tuple[object, ...]:
    if set(call.inputs) != set(names):
        raise Refused("invalid", "invalid")
    return tuple(call.inputs[name] for name in names)


def _source_id(subject: str, url: str) -> str:
    """The same page archived twice for one subject is one source."""
    return "src-" + hashlib.sha256(f"{subject}\n{url}".encode()).hexdigest()[:16]


def _subject(row: Mapping[str, str]) -> dict[str, object]:
    return {
        "id": row["sub_id"],
        "name": row["sub_name"],
        "website": row["sub_website"],
        "kind": row["sub_kind"],
        "confirmed": row["sub_session"] != "",
        "withheld_terms": row["sub_withheld"].splitlines(),
    }


def _source(row: Mapping[str, str]) -> dict[str, object]:
    return {
        "id": row["src_id"],
        "track": row["src_track"],
        "url": row["src_url"],
        "title": row["src_title"],
        "archived_on": row["src_archived_on"],
    }


async def _confirmed(
    records: Records, call: OperationCall, subject: object
) -> Mapping[str, str]:
    row = await records.one(call, "get_subject", sub_id=ident(subject))
    if not row["sub_session"]:
        raise Refused("denied", "subject_not_confirmed")
    return row


class ResearchOperations:
    """`batten.contracts.Execution.invoke` for the operations above, after their hooks."""

    def __init__(self, records: Records) -> None:
        self._records = records

    async def invoke(self, call: OperationCall) -> OperationOutcome:
        answers: dict[str, Callable[[OperationCall], Awaitable[dict[str, object]]]] = {
            "propose_subject": self._propose,
            "read_subject": self._read_subject,
            "confirm_subject": self._confirm,
            "reopen_subject": self._reopen,
            "research_progress": self._progress,
            "fetch_page": self._archive,
            "read_source": self._read_source,
        }
        try:
            result = await answers[call.operation](call)
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        return OperationOutcome("succeeded", call.key or "", result)

    async def _propose(self, call: OperationCall) -> dict[str, object]:
        name, website, kind = _fields(call, "name", "website", "kind")
        # The host gives every change a key; the same key proposes the same subject.
        subject = "sub-" + hashlib.sha256((call.key or "").encode()).hexdigest()[:16]
        await self._records.change(
            call,
            "add_subject",
            sub_id=subject,
            sub_name=_line(name),
            sub_website=public_web.site(website),
            sub_kind=_choice(kind, KINDS),
            sub_session="",
            sub_withheld="",
        )
        return {"subject_id": subject}

    async def _read_subject(self, call: OperationCall) -> dict[str, object]:
        (subject,) = _fields(call, "subject_id")
        return _subject(
            await self._records.one(call, "get_subject", sub_id=ident(subject))
        )

    async def _confirm(self, call: OperationCall) -> dict[str, object]:
        session, subject, given = _fields(
            call, "session_id", "subject_id", "withheld_terms"
        )
        session, subject, terms = ident(session), ident(subject), _terms(given)
        if call.phase == "invoke":
            row = await self._records.one(call, "get_subject", sub_id=subject)
            if any(names(row[field], terms) for field in ("sub_name", "sub_website")):
                raise Refused("invalid", "withheld_term_names_the_subject")
            if row["sub_session"]:
                raise Refused("precondition_failed", "already_confirmed")
            held = await self._records.page(
                call, "list_session_subjects", sub_session=session
            )
            if held.rows:
                raise Refused("precondition_failed", "session_has_a_subject")
        await self._records.change(
            call,
            "confirm_subject",
            sub_id=subject,
            sub_session=session,
            sub_withheld="\n".join(terms),
        )
        return {"subject_id": subject}

    async def _reopen(self, call: OperationCall) -> dict[str, object]:
        (subject,) = _fields(call, "subject_id")
        await self._records.change(call, "reopen_subject", sub_id=ident(subject))
        return {"subject_id": subject}

    async def _progress(self, call: OperationCall) -> dict[str, object]:
        """The session's confirmed subject and its sources, for the page and the facts."""
        (session,) = _fields(call, "session_id")
        found = await self._records.page(
            call, "list_session_subjects", sub_session=ident(session)
        )
        # Two confirmations at the same moment leave two subjects: neither counts.
        if len(found.rows) != 1:
            return {"subject": None, "sources": []}
        row = found.rows[0]
        sources = await self._records.page(
            call, "list_sources", src_subject=row["sub_id"]
        )
        return {"subject": _subject(row), "sources": [_source(r) for r in sources.rows]}

    async def _archive(self, call: OperationCall) -> dict[str, object]:
        """Store the page the hook read. A person's own call never has `title` and `text`."""
        subject, track, url, title, text = _fields(
            call, "subject_id", "track", "url", "title", "text"
        )
        subject, url = ident(subject), str(url)
        source = _source_id(subject, url)
        await self._records.change(
            call,
            "add_source",
            src_id=source,
            src_subject=subject,
            src_track=str(track),
            src_url=url,
            src_title=str(title),
            src_text=str(text),
            src_archived_on=datetime.now(UTC).date().isoformat(),
        )
        return {"source_id": source, "title": title, "text": text}

    async def _read_source(self, call: OperationCall) -> dict[str, object]:
        subject, source = _fields(call, "subject_id", "source_id")
        row = await self._records.one(call, "get_source", src_id=ident(source))
        if row["src_subject"] != subject:
            raise Refused("not_found", "not_found")
        return {**_source(row), "text": row["src_text"]}


class WebHooks:
    """Batten runs these before the operation. Each checks the subject and its withheld terms
    on the validated arguments, and only then calls out (RES-02)."""

    records: Records  # set when the host opens the tables

    def hooks(self) -> dict[str, Hook]:
        return {
            "web_search": self._answering(self._search),
            "public_filings": self._answering(self._filings),
            "site_map": self._answering(self._site_map),
            "fetch_page": self._fetch,
        }

    def _answering(
        self,
        look: Callable[[OperationCall, Context], Awaitable[dict[str, object]]],
    ) -> Hook:
        async def hook(
            call: OperationCall, context: Context, _proceed: Proceed
        ) -> OperationOutcome:
            try:
                result = await look(call, context)
            except Refused as error:
                return OperationOutcome(error.status, call.key or "", {}, error.code)
            return OperationOutcome("succeeded", call.key or "", result)

        return hook

    async def _clear(self, call: OperationCall, subject: object, outgoing: str) -> None:
        row = await _confirmed(self.records, call, subject)
        if names(outgoing, row["sub_withheld"].splitlines()):
            raise Refused("denied", "withheld_term")

    async def _search(self, call: OperationCall, context: Context) -> dict[str, object]:
        subject, query = _fields(call, "subject_id", "query")
        query = _line(query)
        await self._clear(call, subject, query)
        return {"results": await public_web.search(context, query)}

    async def _filings(
        self, call: OperationCall, context: Context
    ) -> dict[str, object]:
        subject, query = _fields(call, "subject_id", "query")
        query = _line(query)
        await self._clear(call, subject, query)
        return {"results": await public_web.filings(context, query)}

    async def _site_map(
        self, call: OperationCall, context: Context
    ) -> dict[str, object]:
        subject, website = _fields(call, "subject_id", "website")
        site = public_web.site(website)
        await self._clear(call, subject, site)
        return {"results": await public_web.site_map(context, site)}

    async def _fetch(
        self, call: OperationCall, context: Context, proceed: Proceed
    ) -> OperationOutcome:
        try:
            subject, track, url = _fields(call, "subject_id", "track", "url")
            track, url = _choice(track, TRACKS), public_web.page_url(url)
            await self._clear(call, subject, url)
            source = _source_id(ident(subject), url)
            held = await self.records.page(call, "get_source", src_id=source)
            if held.rows:  # archived before, or by this call before it was interrupted
                (row,) = held.rows
                return OperationOutcome(
                    "succeeded",
                    call.key or "",
                    {
                        "source_id": source,
                        "title": row["src_title"],
                        "text": row["src_text"],
                    },
                )
            if call.phase != "invoke":
                raise Refused("not_found", "not_found")
            title, text = await public_web.page(context, url)
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        return await proceed(
            {
                "subject_id": subject,
                "track": track,
                "url": url,
                "title": title,
                "text": text,
            }
        )
