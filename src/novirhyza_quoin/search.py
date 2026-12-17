"""Keyword search over an engagement's documents, on batten's search collection.

The index holds a copy of each document's words, and nothing about who may read it: that changes
while Quoin runs (`access.py`), and a copy here would hide a document from somebody who was let in
later. It only proposes ids: the operation reads every one again as the caller, so the database's
row rules decide what is returned. It proposes every match, and the operation counts results after
that check, so a match the caller may not read takes no readable one's place.
"""

from __future__ import annotations

from pathlib import Path

from batten.capabilities import Context, Proceed, VectorBindingConfig
from batten.contracts import OperationCall, OperationOutcome
from batten.vector import Item, VectorError, collection, parse_collections
from batten.vector.sqlite import SqliteVectorStore

from .seed import DOCUMENTS

COLLECTION = "documents"
EVERYONE = ("*",)  # batten's word for a reader that is anybody
MAX_DOCUMENTS = 100  # in the index, and batten's most results for one search
MAX_TEXT = 200
SETTINGS: dict[str, object] = {
    "collections": [
        {
            "id": COLLECTION,
            "dimensions": 1,  # batten needs a vector; only the words are searched
            "filter_fields": ["engagement"],
            "text": True,
        }
    ]
}


def binding(data: Path) -> VectorBindingConfig:
    return VectorBindingConfig(SqliteVectorStore(data / "search.sqlite3"))


def items() -> list[Item]:
    """The seed's documents for the index."""
    if len(DOCUMENTS) > MAX_DOCUMENTS:
        raise ValueError(f"document search holds at most {MAX_DOCUMENTS} documents")
    return [
        Item(
            doc.id,
            (1.0,),
            EVERYONE,
            {"engagement": doc.engagement},
            f"{doc.title}\n{doc.body}",
        )
        for doc in DOCUMENTS
    ]


async def index(target: VectorBindingConfig) -> None:
    """Fill the index of a fresh local installation from the seed."""
    (spec,) = parse_collections(SETTINGS)
    await target.backend.upsert(spec, items(), "quoin-install")


async def search_documents(
    call: OperationCall, context: Context, proceed: Proceed
) -> OperationOutcome:
    """Batten runs this before the operation, which then sees ids in place of the text."""
    text, engagement = call.inputs.get("text"), call.inputs.get("engagement_id")
    if (
        set(call.inputs) != {"engagement_id", "text"}
        or not isinstance(text, str)
        or not isinstance(engagement, str)
        or len(text) > MAX_TEXT
    ):
        return OperationOutcome("invalid", call.key or "", {}, "invalid")
    try:
        found = await collection(context, COLLECTION).search(
            text, k=MAX_DOCUMENTS, filter={"engagement": engagement}
        )
    except VectorError as error:
        if error.code in {"invalid_value", "limit_exceeded"}:
            return OperationOutcome("invalid", call.key or "", {}, "invalid")
        return OperationOutcome(
            "unavailable", call.key or "", {}, "provider_unavailable"
        )
    ids = [match.id for match in found]
    return await proceed({"engagement_id": engagement, "document_ids": ids})


HOOKS = {"search_documents": search_documents}
