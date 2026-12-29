"""What each person can read and hold, on the local host with a real PostgreSQL."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import TYPE_CHECKING, Any, cast

import pytest
from batten.contracts import Actor, OperationOutcome
from batten.entitlements import EntitlementRow

from novirhyza_quoin.seed import DOCUMENTS

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

HARBOR, MEADOW = "eng-harbor", "eng-meadow"
# The seed's access, written out: who reads which engagement and which documents.
READS = {
    "lead": {
        HARBOR: {"doc-harbor-plan", "doc-harbor-costs"},
        MEADOW: {"doc-meadow-notes"},
    },
    "analyst": {
        HARBOR: {"doc-harbor-plan", "doc-harbor-costs"}
    },  # excluded from meadow
    "reviewer": {HARBOR: {"doc-harbor-plan"}},  # excluded from the costs document
    "guest": {},
}


def ids(outcome: OperationOutcome, name: str) -> set[str]:
    assert outcome.status == "succeeded", outcome
    assert outcome.result["more"] is False
    return {row["id"] for row in cast("list[Mapping[str, str]]", outcome.result[name])}


@pytest.mark.parametrize("person", READS)
async def test_a_person_reads_only_what_their_team_allows(
    quoin: Quoin, person: str
) -> None:
    reads = READS[person]
    found = await quoin.call(person, "list_engagements")
    assert ids(found, "engagements") == set(reads)
    for engagement in (HARBOR, MEADOW):
        listed = await quoin.call(person, "list_documents", engagement_id=engagement)
        if engagement in reads:
            assert ids(listed, "documents") == reads[engagement]
        else:
            assert (listed.status, listed.code) == ("denied", "not_entitled")
    for document in DOCUMENTS:
        read = await quoin.call(person, "read_document", document_id=document.id)
        if document.id in reads.get(document.engagement, set()):
            assert read.result["text"] == document.body
        else:
            assert (read.status, read.code, read.result) == (
                "denied",
                "not_entitled",
                {},
            )


async def test_a_hidden_document_looks_like_an_absent_one(quoin: Quoin) -> None:
    hidden = await quoin.call(
        "analyst", "read_document", document_id="doc-meadow-notes"
    )
    absent = await quoin.call("analyst", "read_document", document_id="doc-none")
    malformed = await quoin.call("analyst", "read_document", document_id="doc'; --")
    for one in (hidden, absent, malformed):
        assert (one.status, one.code, one.result) == ("denied", "not_entitled", {})


async def test_the_database_hides_rows_when_the_operations_are_bypassed(
    quoin: Quoin,
) -> None:
    """The backstop: the same reads through the table port alone."""

    async def visible(person: str, engagement: str) -> set[str]:
        answer = await quoin.local.tables.provider.execute(
            quoin.person(person),
            "list_documents",
            {"doc_engagement": {"string": engagement}},
            key=None,
            phase="invoke",
            mutation=False,
        )
        table = cast("Mapping[str, list[Mapping[str, str]]]", answer["table"])
        return {row["doc_id"] for row in table["rows"]}

    for person, reads in READS.items():
        for engagement in (HARBOR, MEADOW):
            assert await visible(person, engagement) == reads.get(engagement, set())


async def test_a_session_holds_one_engagement_for_its_owner_only(quoin: Quoin) -> None:
    session = uuid.uuid4().hex
    before = await quoin.call("lead", "held_engagement", session_id=session)
    assert before.result == {"engagement": None}
    key = uuid.uuid4().hex
    held = {"session_id": session, "engagement_id": HARBOR}
    first = await quoin.call("lead", "hold_engagement", key, **held)
    again = await quoin.call("lead", "hold_engagement", key, **held)
    assert first.status == again.status == "succeeded"
    other = await quoin.change(
        "lead", "hold_engagement", session_id=session, engagement_id=MEADOW
    )
    assert (other.status, other.code) == (
        "precondition_failed",
        "engagement_already_held",
    )
    after = await quoin.call("lead", "held_engagement", session_id=session)
    assert after.result == {
        "engagement": {"id": HARBOR, "title": "Harbor warehouse review"}
    }
    stranger = await quoin.call("analyst", "held_engagement", session_id=session)
    assert stranger.result == {"engagement": None}


async def test_a_person_cannot_hold_an_engagement_they_cannot_read(
    quoin: Quoin,
) -> None:
    session = uuid.uuid4().hex
    refused = await quoin.change(
        "analyst", "hold_engagement", session_id=session, engagement_id=MEADOW
    )
    assert (refused.status, refused.code) == ("denied", "not_entitled")
    direct = await quoin.local.tables.provider.execute(
        quoin.person("analyst"),
        "add_session",
        {"ses_id": {"string": session}, "ses_engagement": {"string": MEADOW}},
        key=uuid.uuid4().hex,
        phase="invoke",
        mutation=True,
    )
    assert direct["error"] == {"code": "DENIED"}


@pytest.mark.parametrize(
    ("operation", "inputs"),
    [
        ("read_document", {}),
        ("read_document", {"document_id": ""}),
        ("read_document", {"document_id": "doc-harbor-plan", "engagement_id": HARBOR}),
        ("list_engagements", {"engagement_id": HARBOR}),
    ],
)
async def test_undeclared_or_malformed_inputs_are_invalid(
    quoin: Quoin, operation: str, inputs: dict[str, str]
) -> None:
    assert (await quoin.call("lead", operation, **inputs)).status == "invalid"


async def test_the_entitlement_rows_decide_before_the_operation_runs(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The access records still allow the read, so only the rows can refuse it."""
    tables, read = quoin.local.tables, {"document_id": "doc-harbor-plan"}
    stored = tables.entitlement_rows

    async def excluded(*args: Any) -> list[EntitlementRow]:
        who = quoin.local.person_id("lead")  # a person row names the permanent id
        assert who is not None
        deny = ("person", who, "read", "document", "doc-harbor-plan", "deny")
        return [*await stored(*args), EntitlementRow(*deny)]

    async def broken(*_args: Any) -> list[EntitlementRow]:
        raise RuntimeError("the rows cannot be read")

    for rows, expected in (
        (excluded, ("denied", "excluded")),
        (broken, ("unavailable", "entitlement_unavailable")),
    ):
        monkeypatch.setattr(tables, "entitlement_rows", rows)
        found = await quoin.call("lead", "read_document", **read)
        assert (found.status, found.code, found.result) == (*expected, {})
    monkeypatch.undo()
    assert (await quoin.call("lead", "read_document", **read)).status == "succeeded"
    missing = await quoin.call("lead", "read_document")
    assert (missing.status, missing.code) == ("invalid", "resource_required")


async def test_an_operation_that_is_not_granted_is_denied(quoin: Quoin) -> None:
    refused = await quoin.call("lead", "remove_document", document_id="doc-harbor-plan")
    assert refused.status == "denied"
    assert not await quoin.local.identities.check(
        quoin.person("lead"), "remove_document"
    )


async def test_the_audit_names_the_engagement_and_never_holds_document_text(
    quoin: Quoin,
) -> None:
    await quoin.call("lead", "list_documents", engagement_id=HARBOR)
    for document in DOCUMENTS:
        await quoin.call("lead", "read_document", document_id=document.id)
        await quoin.call("guest", "read_document", document_id=document.id)
    recorded = quoin.recorded()
    assert '"engagement":"eng-harbor"' in recorded
    assert '"resource_id":"doc-harbor-plan"' in recorded
    assert '"code":"not_entitled"' in recorded
    assert not [d.id for d in DOCUMENTS if d.marker in recorded]


async def test_a_document_of_a_closed_engagement_is_not_read(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """As when a person has a row for a document but none for its engagement."""
    execute = quoin.local.tables.provider.execute

    async def closed(
        actor: Actor, command: str, *args: Any, **kw: Any
    ) -> Mapping[str, object]:
        if command == "get_engagement":
            return {"table": {"rows": [], "cursor": None}}
        return await execute(actor, command, *args, **kw)

    monkeypatch.setattr(quoin.local.tables.provider, "execute", closed)
    read = await quoin.call("analyst", "read_document", document_id="doc-harbor-plan")
    assert (read.status, read.result) == ("not_found", {})
