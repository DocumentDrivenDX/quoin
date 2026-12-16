"""Document search: the index proposes, the row rules decide."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pytest
from batten.vector import Item, KeywordBackend, parse_collections

from novirhyza_quoin import search
from novirhyza_quoin.seed import PEOPLE

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

HARBOR, MEADOW = "eng-harbor", "eng-meadow"


async def found(quoin: Quoin, person: str, engagement: str, text: str) -> object:
    outcome = await quoin.call(
        person, "search_documents", engagement_id=engagement, text=text
    )
    assert outcome.status == "succeeded", outcome
    return outcome.result["documents"]


async def test_search_finds_the_words_of_readable_documents(quoin: Quoin) -> None:
    costs = {"id": "doc-harbor-costs", "title": "Cost summary"}
    assert await found(quoin, "lead", HARBOR, "Overtime costs") == [costs]
    assert await found(quoin, "lead", HARBOR, "shoppers") == []  # another engagement's
    assert await found(quoin, "lead", HARBOR, "costs shoppers") == []  # every word


async def test_search_hides_what_the_person_may_not_read(quoin: Quoin) -> None:
    assert await found(quoin, "reviewer", HARBOR, "overtime") == []
    for person in ("analyst", "guest"):
        outcome = await quoin.call(
            person, "search_documents", engagement_id=MEADOW, text="shoppers"
        )
        assert (outcome.status, outcome.code) == ("denied", "not_entitled")


async def test_an_index_that_is_wrong_about_readers_shows_nothing(quoin: Quoin) -> None:
    """As when access was withdrawn after a document was indexed."""
    (spec,) = parse_collections(search.SETTINGS)
    vectors = quoin.local.application.vectors
    assert vectors is not None
    stale = Item(
        "doc-harbor-costs",
        (1.0,),
        tuple(PEOPLE),
        {"engagement": HARBOR},
        "Cost summary overtime",
    )
    await vectors.backend.upsert(spec, [stale], "lead")
    assert await found(quoin, "reviewer", HARBOR, "overtime") == []
    assert await found(quoin, "lead", HARBOR, "overtime") != []


async def test_hidden_matches_displace_no_readable_one(quoin: Quoin) -> None:
    """Ten better matches that the reviewer may no longer read, as the index still lists them."""
    (spec,) = parse_collections(search.SETTINGS)
    vectors = quoin.local.application.vectors
    assert vectors is not None
    before = await found(quoin, "reviewer", HARBOR, "warehouses")
    assert before == [{"id": "doc-harbor-plan", "title": "Review plan"}]
    hidden = [
        Item(
            f"doc-hidden-{n}",
            (1.0,),
            ("reviewer",),
            {"engagement": HARBOR},
            "warehouses",
        )
        for n in range(10)
    ]
    await vectors.backend.upsert(spec, hidden, "lead")
    assert isinstance(vectors.backend, KeywordBackend)
    ranked = await vectors.backend.search(
        spec, ("warehouses",), 100, {"engagement": HARBOR}, "reviewer"
    )
    assert [match.id for match in ranked].index("doc-harbor-plan") == 10
    assert await found(quoin, "reviewer", HARBOR, "warehouses") == before


async def test_an_index_larger_than_one_search_is_refused(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    vectors = quoin.local.application.vectors
    assert vectors is not None
    many = search.DOCUMENTS * (search.MAX_DOCUMENTS // len(search.DOCUMENTS) + 1)
    monkeypatch.setattr(search, "DOCUMENTS", many)
    with pytest.raises(ValueError, match="at most 100 documents"):
        await search.index(vectors)


@pytest.mark.parametrize(
    "inputs",
    [
        {"engagement_id": HARBOR},
        {"engagement_id": HARBOR, "text": "?!"},
        {"engagement_id": HARBOR, "text": "x" * 201},
        {"engagement_id": HARBOR, "document_ids": "doc-harbor-costs"},
    ],
)
async def test_a_malformed_search_is_refused(
    quoin: Quoin, inputs: dict[str, str]
) -> None:
    outcome = await quoin.call("lead", "search_documents", **inputs)
    assert outcome.status == "invalid"


async def test_the_search_text_is_not_recorded(quoin: Quoin) -> None:
    await found(quoin, "lead", HARBOR, "zeppelin")
    recorded = quoin.recorded()
    assert "vector:search:documents" in recorded
    assert "zeppelin" not in recorded
