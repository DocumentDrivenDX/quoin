"""Quoin's operations over batten's table port. The database's row rules decide what is seen.

A record the caller may not read and one that does not exist give the same answer,
`not_found`. Batten's entitlement check will refuse such calls first, with a typed reason, once
it is built (CONTRACT-035; see the implementation plan's batten gaps).
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from batten.contracts import Operation, OperationCall, OperationOutcome
from batten.tables import TablePort

# Engagement, document and agent session ids.
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
MAX_FOUND = 10  # documents one search returns
OPERATIONS = (
    Operation("list_engagements", False),
    Operation("list_documents", False, attributes=(("engagement", "engagement_id"),)),
    Operation("search_documents", False, attributes=(("engagement", "engagement_id"),)),
    Operation("read_document", False, attributes=(("document", "document_id"),)),
    Operation("held_engagement", False),
    Operation("hold_engagement", True, attributes=(("engagement", "engagement_id"),)),
)
INPUTS = {
    "list_engagements": frozenset[str](),
    "list_documents": frozenset({"engagement_id"}),
    "search_documents": frozenset({"engagement_id", "document_ids"}),  # see search.py
    "read_document": frozenset({"document_id"}),
    "held_engagement": frozenset({"session_id"}),
    "hold_engagement": frozenset({"session_id", "engagement_id"}),
}
# The table commands each person's grants name, beside the operations above.
TABLE_COMMANDS = (
    "list_engagements",
    "get_engagement",
    "list_documents",
    "get_document",
    "get_session",
    "add_session",
)
NATIVE: dict[str, tuple[str, str]] = {
    "DENIED": ("denied", "denied"),
    "INVALID": ("invalid", "invalid"),
    "WRITE_OUTCOME_UNKNOWN": ("uncertain", "original_outcome_unconfirmed"),
    "CONFLICT": ("precondition_failed", "engagement_already_held"),
}


class Refused(Exception):
    def __init__(self, status: str, code: str) -> None:
        super().__init__(code)
        self.status, self.code = status, code


@dataclass(frozen=True)
class Page:
    rows: Sequence[Mapping[str, str]]
    more: bool


def _ident(value: object) -> str:
    if not isinstance(value, str) or IDENT.fullmatch(value) is None:
        raise Refused("invalid", "invalid")
    return value


def _inputs(call: OperationCall) -> dict[str, str]:
    """The call's ids, checked. `document_ids`, a list, is read by the search alone."""
    if set(call.inputs) != INPUTS.get(call.operation):
        raise Refused("invalid", "invalid")
    return {
        name: _ident(value)
        for name, value in call.inputs.items()
        if name != "document_ids"
    }


class EngagementOperations:
    """`batten.contracts.Execution` for the operations above."""

    def __init__(self, tables: TablePort) -> None:
        self._tables = tables

    async def prepare(self) -> None:
        await self._tables.prepare()

    async def aclose(self) -> None:
        await self._tables.aclose()

    async def invoke(self, call: OperationCall) -> OperationOutcome:
        try:
            inputs = _inputs(call)
            result = await self._answer(call, inputs)
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        return OperationOutcome("succeeded", call.key or "", result)

    async def _answer(
        self, call: OperationCall, inputs: Mapping[str, str]
    ) -> dict[str, object]:
        match call.operation:
            case "list_engagements":
                page = await self._rows(call, "list_engagements")
                return {
                    "engagements": [
                        {"id": row["eng_id"], "title": row["eng_title"]}
                        for row in page.rows
                    ],
                    "more": page.more,
                }
            case "list_documents":
                return await self._documents(call, inputs["engagement_id"])
            case "search_documents":
                return await self._found(call, inputs["engagement_id"])
            case "read_document":
                row = await self._one(
                    call, "get_document", doc_id=inputs["document_id"]
                )
                # A document row alone does not open a document of a closed engagement.
                await self._one(call, "get_engagement", eng_id=row["doc_engagement"])
                return {
                    "id": row["doc_id"],
                    "engagement_id": row["doc_engagement"],
                    "title": row["doc_title"],
                    "text": row["doc_body"],
                }
            case "held_engagement":
                return await self._held(call, inputs["session_id"])
            case _:
                return await self._hold(call, inputs)

    async def _documents(
        self, call: OperationCall, engagement: str
    ) -> dict[str, object]:
        await self._one(call, "get_engagement", eng_id=engagement)
        page = await self._rows(call, "list_documents", doc_engagement=engagement)
        return {
            "engagement_id": engagement,
            "documents": [
                {"id": row["doc_id"], "title": row["doc_title"]} for row in page.rows
            ],
            "more": page.more,
        }

    async def _found(self, call: OperationCall, engagement: str) -> dict[str, object]:
        """The first proposed documents the caller may read now, in the search's order."""
        await self._one(call, "get_engagement", eng_id=engagement)
        proposed = call.inputs["document_ids"]
        if not isinstance(proposed, Sequence) or isinstance(proposed, str):
            raise Refused("invalid", "invalid")
        documents: list[dict[str, str]] = []
        for ident in proposed:
            if len(documents) == MAX_FOUND:
                break
            rows = (await self._rows(call, "get_document", doc_id=_ident(ident))).rows
            documents += [
                {"id": row["doc_id"], "title": row["doc_title"]}
                for row in rows
                if row["doc_engagement"] == engagement
            ]
        return {"engagement_id": engagement, "documents": documents}

    async def _held(self, call: OperationCall, session: str) -> dict[str, object]:
        """The session's engagement, or None when it has none or its owner has lost access."""
        held = (await self._rows(call, "get_session", ses_id=session)).rows
        if not held:
            return {"engagement": None}
        ident = held[0]["ses_engagement"]
        found = (await self._rows(call, "get_engagement", eng_id=ident)).rows
        if not found:
            return {"engagement": None}
        return {"engagement": {"id": ident, "title": found[0]["eng_title"]}}

    async def _hold(
        self, call: OperationCall, inputs: Mapping[str, str]
    ) -> dict[str, object]:
        engagement = inputs["engagement_id"]
        if call.phase == "invoke":
            await self._one(call, "get_engagement", eng_id=engagement)
        table = await self._execute(
            call,
            "add_session",
            {"ses_id": inputs["session_id"], "ses_engagement": engagement},
            mutation=True,
        )
        if (
            table.get("status") not in {"applied", "recovered"}
            or table.get("durability") != "committed"
        ):
            raise Refused("uncertain", "original_outcome_unconfirmed")
        return {"engagement_id": engagement}

    async def _one(
        self, call: OperationCall, command: str, **inputs: str
    ) -> Mapping[str, str]:
        rows = (await self._rows(call, command, **inputs)).rows
        if not rows:
            raise Refused("not_found", "not_found")
        return rows[0]

    async def _rows(self, call: OperationCall, command: str, **inputs: str) -> Page:
        table = await self._execute(call, command, inputs)
        return Page(
            cast("list[Mapping[str, str]]", table["rows"]),
            table.get("cursor") is not None,
        )

    async def _execute(
        self,
        call: OperationCall,
        command: str,
        inputs: Mapping[str, str],
        *,
        mutation: bool = False,
    ) -> Mapping[str, object]:
        answer = await self._tables.execute(
            call.actor,
            command,
            {name: {"string": value} for name, value in inputs.items()},
            key=call.key if mutation else None,
            phase=call.phase if mutation else "invoke",
            mutation=mutation,
        )
        error = answer.get("error")
        if error is not None:
            code = error.get("code") if isinstance(error, Mapping) else None
            status, public = NATIVE.get(
                str(code), ("unavailable", "provider_unavailable")
            )
            raise Refused(status, public)
        return cast("Mapping[str, object]", answer["table"])
