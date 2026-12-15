"""Quoin's operations over batten's table port. The database's row rules decide what is seen.

A record the caller may not read and one that does not exist give the same answer,
`not_found`. Batten's entitlement check will refuse such calls first, with a typed reason, once
it is built (CONTRACT-035; see the implementation plan's batten gaps).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from batten.contracts import Operation, OperationCall, OperationOutcome

from .records import Records, Refused, ident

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
            return OperationOutcome(error.status, call.key or "", {}, error.code)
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
