"""Quoin's operations over batten's table port. The database's row rules decide what is seen.

Each operation that works on an engagement or a document names it as its `resource`. Batten finds
the record as the caller, decides from the entitlement rows before the operation runs, and
refuses with a reason (CONTRACT-035). A record the caller may not read and one that does not
exist get the same answer, `not_entitled`. The row rules stay behind it as the second layer.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from batten.contracts import (
    Operation,
    OperationCall,
    OperationOutcome,
    Resource,
    add_attribute,
)

from .records import Records, Refused, ident

MAX_FOUND = 10  # documents one search returns
LOCATE_ENGAGEMENT, LOCATE_DOCUMENT = "locate_engagement", "locate_document"
# What batten decides about (ADR-006). `resolve` is the query that finds a record for it.
ENTITLEMENTS: dict[str, object] = {
    "kinds": [
        {"id": "engagement", "resolve": LOCATE_ENGAGEMENT},
        {"id": "document", "parent": "engagement", "resolve": LOCATE_DOCUMENT},
    ],
    "actions": ["read", "write", "manage"],
}


def _about(name: str, kind: str, *, mutation: bool = False) -> Operation:
    """An operation on the engagement or document that its input names."""
    field = f"{kind}_id"
    return Operation(
        name,
        mutation,
        attributes=((kind, field),),
        resource=Resource(kind, field, "read"),
    )


OPERATIONS = (
    Operation("list_engagements", False),
    _about("list_documents", "engagement"),
    _about("search_documents", "engagement"),
    _about("read_document", "document"),
    Operation("held_engagement", False),
    # It writes the caller's own session and changes nothing in the engagement.
    _about("hold_engagement", "engagement", mutation=True),
    Operation(LOCATE_ENGAGEMENT, False),
    Operation(LOCATE_DOCUMENT, False),
)
INPUTS = {
    "list_engagements": frozenset[str](),
    "list_documents": frozenset({"engagement_id"}),
    "search_documents": frozenset({"engagement_id", "document_ids"}),  # see search.py
    "read_document": frozenset({"document_id"}),
    "held_engagement": frozenset({"session_id"}),
    "hold_engagement": frozenset({"session_id", "engagement_id"}),
    LOCATE_ENGAGEMENT: frozenset({"id"}),
    LOCATE_DOCUMENT: frozenset({"id"}),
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


def _inputs(call: OperationCall) -> dict[str, str]:
    """The call's ids, checked. `document_ids`, a list, is read by the search alone."""
    if set(call.inputs) != INPUTS.get(call.operation):
        raise Refused("invalid", "invalid")
    return {
        name: ident(value)
        for name, value in call.inputs.items()
        if name != "document_ids"
    }


class EngagementOperations:
    """`batten.contracts.Execution` for the operations above."""

    def __init__(self, records: Records) -> None:
        self._records = records

    async def invoke(self, call: OperationCall) -> OperationOutcome:
        try:
            inputs = _inputs(call)
            result = await self._answer(call, inputs)
        except Refused as error:
            status, code = error.status, error.code
            if status == "invalid" and call.operation in {
                LOCATE_ENGAGEMENT,
                LOCATE_DOCUMENT,
            }:
                status = code = "not_found"  # no record has such an id
            return OperationOutcome(status, call.key or "", {}, code)
        return OperationOutcome("succeeded", call.key or "", result)

    async def _answer(
        self, call: OperationCall, inputs: Mapping[str, str]
    ) -> dict[str, object]:
        match call.operation:
            case "list_engagements":
                page = await self._records.page(call, "list_engagements")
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
                row = await self._records.one(
                    call, "get_document", doc_id=inputs["document_id"]
                )
                # A document row alone does not open a document of a closed engagement.
                await self._records.one(
                    call, "get_engagement", eng_id=row["doc_engagement"]
                )
                # The call names the document alone; its record names the engagement.
                add_attribute("engagement", row["doc_engagement"])
                return {
                    "id": row["doc_id"],
                    "engagement_id": row["doc_engagement"],
                    "title": row["doc_title"],
                    "text": row["doc_body"],
                }
            case "locate_engagement":
                await self._records.one(call, "get_engagement", eng_id=inputs["id"])
                return {"id": inputs["id"]}
            case "locate_document":
                row = await self._records.one(call, "get_document", doc_id=inputs["id"])
                return {"id": row["doc_id"], "parent_id": row["doc_engagement"]}
            case "held_engagement":
                return await self._held(call, inputs["session_id"])
            case _:
                return await self._hold(call, inputs)

    async def _documents(
        self, call: OperationCall, engagement: str
    ) -> dict[str, object]:
        await self._records.one(call, "get_engagement", eng_id=engagement)
        page = await self._records.page(
            call, "list_documents", doc_engagement=engagement
        )
        return {
            "engagement_id": engagement,
            "documents": [
                {"id": row["doc_id"], "title": row["doc_title"]} for row in page.rows
            ],
            "more": page.more,
        }

    async def _found(self, call: OperationCall, engagement: str) -> dict[str, object]:
        """The first proposed documents the caller may read now, in the search's order."""
        await self._records.one(call, "get_engagement", eng_id=engagement)
        proposed = call.inputs["document_ids"]
        if not isinstance(proposed, Sequence) or isinstance(proposed, str):
            raise Refused("invalid", "invalid")
        documents: list[dict[str, str]] = []
        for proposal in proposed:
            if len(documents) == MAX_FOUND:
                break
            rows = (
                await self._records.page(call, "get_document", doc_id=ident(proposal))
            ).rows
            documents += [
                {"id": row["doc_id"], "title": row["doc_title"]}
                for row in rows
                if row["doc_engagement"] == engagement
            ]
        return {"engagement_id": engagement, "documents": documents}

    async def _held(self, call: OperationCall, session: str) -> dict[str, object]:
        """The session's engagement, or None when it has none or its owner has lost access."""
        held = (await self._records.page(call, "get_session", ses_id=session)).rows
        if not held:
            return {"engagement": None}
        engagement = held[0]["ses_engagement"]
        found = (
            await self._records.page(call, "get_engagement", eng_id=engagement)
        ).rows
        if not found:
            return {"engagement": None}
        return {"engagement": {"id": engagement, "title": found[0]["eng_title"]}}

    async def _hold(
        self, call: OperationCall, inputs: Mapping[str, str]
    ) -> dict[str, object]:
        engagement = inputs["engagement_id"]
        if call.phase == "invoke":
            await self._records.one(call, "get_engagement", eng_id=engagement)
        try:
            await self._records.change(
                call,
                "add_session",
                ses_id=inputs["session_id"],
                ses_engagement=engagement,
            )
        except Refused as error:
            if error.code == "conflict":
                raise Refused(error.status, "engagement_already_held") from None
            raise
        return {"engagement_id": engagement}
