"""Keyword search over an engagement's documents, on batten's search collection.

The index holds a copy of each document's words and of who could read it when it was indexed.
It only proposes ids: the operation reads every one again as the caller, so the database's row
rules decide what is returned. It proposes every match, and the operation counts results after
that check, so a match the caller may not read takes no readable one's place.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from batten.capabilities import Context, Proceed, VectorBindingConfig
from batten.contracts import OperationCall, OperationOutcome
from batten.vector import Item, VectorError, collection, parse_collections
from batten.vector.sqlite import SqliteVectorStore

from .policy import readers
from .seed import DOCUMENTS, ENTITLEMENTS, GROUPS, PEOPLE

COLLECTION = "documents"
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


def items(principals: Mapping[str, str]) -> list[Item]:
    """The seed's documents for the index. `principals` gives the person who stands in for each
    fabricated one; on the local host they are their own."""
    if len(DOCUMENTS) > MAX_DOCUMENTS:
        raise ValueError(f"document search holds at most {MAX_DOCUMENTS} documents")
    found = []
    for doc in DOCUMENTS:
        chain = (("document", doc.id), ("engagement", doc.engagement))
        people = readers(chain, ENTITLEMENTS, principals, GROUPS)
        if people:  # a document nobody may read is not indexed
            who = tuple(principals[person] for person in people)
            fields = {"engagement": doc.engagement}
            text = f"{doc.title}\n{doc.body}"
            found.append(Item(doc.id, (1.0,), who, fields, text))
    return found


async def index(target: VectorBindingConfig) -> None:
    """Fill the index of a fresh local installation from the seed."""
    (spec,) = parse_collections(SETTINGS)
    found = items({person: person for person in PEOPLE})
    await target.backend.upsert(spec, found, "quoin-install")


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
