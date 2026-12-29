"""Who may read an engagement changes while Quoin runs, on a real PostgreSQL."""

from __future__ import annotations

import asyncio
import uuid
from collections.abc import AsyncGenerator, Awaitable, Callable, Mapping
from dataclasses import astuple, replace
from datetime import UTC, datetime, timedelta
from typing import Any, cast

import pytest
from batten.contracts import InstalledPerson, OperationOutcome
from batten.notify.memory import Outbox
from batten.tether import RecordingPort
from conftest import Quoin, Switch, installation
from test_access import HARBOR, MEADOW, READS, ids

from novirhyza_quoin.access import AccessHooks
from novirhyza_quoin.app import QuoinApplication
from novirhyza_quoin.host import install, opened
from novirhyza_quoin.model import EXPIRES, RECORDS
from novirhyza_quoin.recorded import RecordedWeb
from novirhyza_quoin.seed import DOCUMENTS, ENTITLEMENTS

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

CHANGE, REFRESH = "change_access", "refresh_access"
PLAN, COSTS, NOTES = "doc-harbor-plan", "doc-harbor-costs", "doc-meadow-notes"
ROLE = "quoin_p0007"  # stands in for a spare role that a new person is given


@pytest.fixture(scope="module")
async def host(tmp_path_factory: pytest.TempPathFactory) -> AsyncGenerator[Quoin]:
    """The newcomer is signed in and on the harbor team, and has a database role."""
    switch, web, mail = Switch(), RecordedWeb(), Outbox()
    port = RecordingPort(switch)
    root = tmp_path_factory.mktemp("changing")
    app, settings = installation(root, port, web, mail)
    people: dict[str, Any] = {**app.people, "newcomer": app.people["guest"]}
    app = replace(
        app,
        people=people,
        native_people={**app.native_people, "newcomer": ROLE},
        memberships={
            **app.memberships,
            "harbor_team": [*app.memberships["harbor_team"], "newcomer"],
        },
    )
    await install(app, settings)
    async with opened(app, settings) as found:
        await found.local.host.start()
        assert await found.local.host.admit(app.artifact)
        yield Quoin(found, switch, port, web, mail)


@pytest.fixture
async def quoin(host: Quoin) -> AsyncGenerator[Quoin]:
    """Quoin does not know the newcomer's role yet. Afterwards the entitlement rows are the
    seed's again, and so are the access rows."""
    access = hooks(host)
    access.people = {r: person for r, person in access.people.items() if r != ROLE}
    yield host
    access.people = {r: person for r, person in access.people.items() if r != ROLE}
    for engagement in (HARBOR, MEADOW):
        answer = await batch(
            host, "list_engagement_entitlements", doc_engagement=engagement
        )
        table = cast("Mapping[str, list[Mapping[str, str]]]", answer["table"])
        for row in table["rows"]:
            await batch(host, "remove_entitlement", ent_id=row["ent_id"])
    names = [name for name in RECORDS["Entitlement"][1] if name != EXPIRES]
    for row in ENTITLEMENTS:
        # A person row names the person's permanent id, as the host minted it.
        if row.subject_kind == "person":
            row = replace(row, subject=person_id(host, row.subject))
        values = dict(zip(names, astuple(row), strict=True))
        await batch(host, "add_entitlement", **values)
    for engagement in (HARBOR, MEADOW):  # any change settles the whole engagement
        # Removing a row nobody holds writes nothing and settles the access rows.
        nobody = {"engagement_id": engagement, "person": "guest"}
        await changed(host, change="remove", **nobody)


def hooks(quoin: Quoin) -> AccessHooks:
    return cast("QuoinApplication", quoin.local.application).access


def person_id(quoin: Quoin, login: str) -> str:
    """The permanent id the host minted for a fixture person: what a person row names."""
    found = quoin.local.person_id(login)
    assert found is not None
    return found


async def batch(quoin: Quoin, command: str, **inputs: str) -> Mapping[str, object]:
    """A command as the batch role, past every check of Quoin's own."""
    writes = not command.startswith("list_")
    answer = await quoin.local.tables.batch.execute(
        command,
        {name: {"string": value} for name, value in inputs.items()},
        key=uuid.uuid4().hex if writes else None,
        mutation=writes,
    )
    assert "error" not in answer, answer
    return answer


async def changed(quoin: Quoin, **inputs: object) -> Mapping[str, object]:
    outcome = await quoin.change("lead", CHANGE, **inputs)
    assert outcome.status == "succeeded", outcome
    return outcome.result


async def direct(quoin: Quoin, person: str, command: str, **inputs: str) -> set[str]:
    """The first column of what the row rules alone let this person see."""
    answer = await quoin.local.tables.provider.execute(
        quoin.person(person),
        command,
        {name: {"string": value} for name, value in inputs.items()},
        key=None,
        phase="invoke",
        mutation=False,
    )
    table = cast("Mapping[str, list[Mapping[str, str]]]", answer["table"])
    return {next(iter(row.values())) for row in table["rows"]}


async def reads(quoin: Quoin, person: str) -> dict[str, set[str]]:
    """What a person reads, which is the same through the operations and by the row rules."""
    listed = await quoin.call(person, "list_engagements")
    found: dict[str, set[str]] = {}
    for engagement in (HARBOR, MEADOW):
        rows = await direct(quoin, person, "list_documents", doc_engagement=engagement)
        outcome = await quoin.call(person, "list_documents", engagement_id=engagement)
        if engagement in ids(listed, "engagements"):
            assert ids(outcome, "documents") == rows
            found[engagement] = rows
        else:
            assert (outcome.status, outcome.code, rows) == (
                "denied",
                "not_entitled",
                set(),
            )
    for document in DOCUMENTS:
        read = await quoin.call(person, "read_document", document_id=document.id)
        open_to = document.id in found.get(document.engagement, set())
        assert read.status == ("succeeded" if open_to else "denied")
    return found


async def everyone(quoin: Quoin) -> dict[str, dict[str, set[str]]]:
    return {person: await reads(quoin, person) for person in READS}


async def test_a_team_is_added_and_removed(quoin: Quoin) -> None:
    """The reviewer cannot see the meadow engagement, then can, search included."""
    assert await everyone(quoin) == READS
    team = {"engagement_id": MEADOW, "team": "harbor_team"}
    result = await changed(quoin, change="add", **team)
    assert result == {"engagement_id": MEADOW, "readers": 2}
    # The analyst is on that team as well, and their exclusion still wins.
    assert await everyone(quoin) == {
        **READS,
        "reviewer": {**READS["reviewer"], MEADOW: {NOTES}},
    }
    hit = await quoin.call(
        "reviewer", "search_documents", engagement_id=MEADOW, text="shoppers"
    )
    assert ids_of(hit) == {NOTES}

    await changed(quoin, change="remove", **team)
    assert await everyone(quoin) == READS
    await changed(quoin, change="remove", **team)  # nothing is left to remove
    assert await everyone(quoin) == READS
    await changed(quoin, change="add", **team)  # and it can come back
    assert await reads(quoin, "reviewer") == {**READS["reviewer"], MEADOW: {NOTES}}


def ids_of(found: OperationOutcome) -> set[str]:
    assert found.status == "succeeded", found
    return {d["id"] for d in cast("list[Mapping[str, str]]", found.result["documents"])}


async def test_a_person_is_excluded_from_an_engagement(quoin: Quoin) -> None:
    out = {"engagement_id": HARBOR, "person": "analyst"}
    await changed(quoin, change="add", **out)
    assert await everyone(quoin) == {**READS, "analyst": {}}
    # No team brings them back, whenever it is added.
    await changed(quoin, change="add", engagement_id=HARBOR, team="meadow_team")
    assert await reads(quoin, "analyst") == {}
    await changed(quoin, change="remove", **out)
    assert await everyone(quoin) == READS


async def test_a_person_is_excluded_from_one_document(quoin: Quoin) -> None:
    out = {"engagement_id": HARBOR, "person": "analyst", "document_id": PLAN}
    await changed(quoin, change="add", **out)
    assert await everyone(quoin) == {**READS, "analyst": {HARBOR: {COSTS}}}
    await changed(quoin, change="remove", **out)
    # One that was written before Quoin ran goes the same way.
    seeded = {"engagement_id": HARBOR, "person": "reviewer", "document_id": COSTS}
    await changed(quoin, change="remove", **seeded)
    assert await everyone(quoin) == {**READS, "reviewer": {HARBOR: {PLAN, COSTS}}}


async def ended(at: datetime) -> None:
    await asyncio.sleep((at - datetime.now(UTC)).total_seconds() + 0.1)


async def test_a_team_and_an_exclusion_end_by_themselves(quoin: Quoin) -> None:
    ends = datetime.now(UTC) + timedelta(seconds=4)
    team = {
        "engagement_id": MEADOW,
        "team": "harbor_team",
        "expires_at": ends.isoformat(),
    }
    await changed(quoin, change="add", **team)
    out = {"engagement_id": HARBOR, "person": "analyst", "expires_at": ends.isoformat()}
    await changed(quoin, change="add", **out)
    assert MEADOW in await reads(quoin, "reviewer")
    assert await reads(quoin, "analyst") == {}

    await ended(ends)
    # Batten refuses at once. The access rows follow when the person next opens the page.
    late = await quoin.call("reviewer", "read_document", document_id=NOTES)
    assert (late.status, late.code) == ("denied", "not_entitled")
    for person in ("reviewer", "analyst"):
        assert (await quoin.change(person, REFRESH)).status == "succeeded"
    assert await everyone(quoin) == READS


async def test_adding_again_replaces_the_end(quoin: Quoin) -> None:
    ends = datetime.now(UTC) + timedelta(seconds=3)
    out = {"engagement_id": HARBOR, "person": "analyst"}
    await changed(quoin, change="add", **out, expires_at=ends.isoformat())
    await changed(quoin, change="add", **out)
    await ended(ends)
    await quoin.change("analyst", REFRESH)
    assert await reads(quoin, "analyst") == {}


async def test_a_person_added_after_the_install_reads_what_their_rows_allow(
    quoin: Quoin,
) -> None:
    """As with a spare role: they are on the harbor team, and excluded from one document."""
    out = {"engagement_id": HARBOR, "person": "newcomer", "document_id": COSTS}
    # A grant names the permanent id, which only an installed person has.
    unknown = await quoin.change("lead", CHANGE, change="add", **out)
    assert (unknown.status, unknown.code) == ("not_found", "person_not_known")
    assert await reads(quoin, "newcomer") == {}
    early = await quoin.change("newcomer", REFRESH)
    assert (early.status, early.code) == ("precondition_failed", "no_role")

    access = hooks(quoin)
    access.people = {
        **access.people,
        ROLE: InstalledPerson(person_id(quoin, "newcomer"), "newcomer"),
    }
    assert await reads(quoin, "newcomer") == {}
    for changes in (True, False):  # the second visit finds nothing to do
        visit = await quoin.change("newcomer", REFRESH)
        assert (visit.status, visit.result) == ("succeeded", {"changed": changes})
    assert await reads(quoin, "newcomer") == {HARBOR: {PLAN, COSTS}}
    await changed(quoin, change="add", **out)  # now that they are known, the exclusion
    assert await reads(quoin, "newcomer") == {HARBOR: {PLAN}}
    assert await everyone(quoin) == READS
    # From here on they are in every later change.
    await changed(quoin, change="add", engagement_id=MEADOW, team="harbor_team")
    assert await reads(quoin, "newcomer") == {HARBOR: {PLAN}, MEADOW: {NOTES}}


async def test_only_an_administrator_of_the_engagement_changes_access(
    quoin: Quoin,
) -> None:
    team = {"engagement_id": MEADOW, "team": "harbor_team", "change": "add"}
    for person in ("analyst", "reviewer", "guest"):
        refused = await quoin.change(person, CHANGE, **team)
        assert refused.status == "denied", person
    # The role alone is not enough: without a `manage` row batten refuses.
    await batch(quoin, "remove_entitlement", ent_id="ent-meadow-manager")
    refused = await quoin.change("lead", CHANGE, **team)
    assert (refused.status, refused.code) == ("denied", "not_entitled")
    assert await everyone(quoin) == READS
    # And nobody runs the table commands, not even the administrator.
    for command in ("add_document_reader", "remove_entitlement"):
        answer = await quoin.local.tables.provider.execute(
            quoin.person("lead"), command, {}, key="k", phase="invoke", mutation=True
        )
        assert answer == {"error": {"code": "DENIED"}}


async def test_an_administrator_does_not_change_their_own_exclusion(
    quoin: Quoin,
) -> None:
    """Batten lets them through: the exclusion is on a document, and they manage the engagement."""
    out = {"person": "lead", "document_id": COSTS}
    await batch(
        quoin,
        "add_entitlement",
        ent_id="ent-lead-exclusion",
        ent_subject_kind="person",
        ent_subject=person_id(quoin, "lead"),
        ent_action="*",
        ent_resource_kind="document",
        ent_resource_id=COSTS,
        ent_effect="deny",
    )
    await quoin.change("lead", REFRESH)
    ends = (datetime.now(UTC) + timedelta(seconds=1)).isoformat()
    for inputs in (
        {**out, "change": "remove"},
        {**out, "change": "add", "expires_at": ends},  # which would end it soon
        {**out, "change": "remove", "person": " lead "},
    ):
        refused = await quoin.change("lead", CHANGE, engagement_id=HARBOR, **inputs)
        assert (refused.status, refused.code) == ("precondition_failed", "own_access")
    # Nor does a team bring the document back.
    await changed(quoin, change="add", engagement_id=HARBOR, team="meadow_team")
    read = await quoin.call("lead", "read_document", document_id=COSTS)
    assert (read.status, read.code) == ("denied", "not_entitled")
    assert await reads(quoin, "lead") == {**READS["lead"], HARBOR: {PLAN}}


async def test_a_key_used_for_another_change_is_refused(quoin: Quoin) -> None:
    key = uuid.uuid4().hex
    ends = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    out = {"engagement_id": HARBOR, "change": "add", "expires_at": ends}
    for _ in range(2):
        first = await quoin.call("lead", CHANGE, key, **out, person="analyst")
        assert first.status == "succeeded"
    other = await quoin.call("lead", CHANGE, key, **out, person="reviewer")
    assert (other.status, other.code) == ("precondition_failed", "key_reused")
    assert await everyone(quoin) == {**READS, "analyst": {}}


async def test_what_cannot_be_right_is_refused_and_nothing_changes(
    quoin: Quoin,
) -> None:
    past = (datetime.now(UTC) - timedelta(days=1)).isoformat()
    ahead = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    analyst = {"change": "add", "person": "analyst"}
    for status, code, inputs in (
        ("invalid", "team_or_person", {"change": "add"}),
        ("invalid", "team_or_person", {**analyst, "team": "harbor_team"}),
        ("invalid", "invalid", {"change": "put", "person": "analyst"}),
        ("invalid", "invalid", {"change": "add", "person": "*"}),
        ("invalid", "invalid", {**analyst, "effect": "allow"}),
        ("invalid", "invalid", {**analyst, "expires_at": "soon"}),
        ("invalid", "expires_at_not_ahead", {**analyst, "expires_at": past}),
        ("invalid", "expires_at_not_ahead", {**analyst, "expires_at": ahead[:19]}),
        ("invalid", "invalid", {**analyst, "change": "remove", "expires_at": ahead}),
        ("invalid", "invalid", {"change": "add", "team": "x", "document_id": PLAN}),
        ("not_found", "not_found", {**analyst, "document_id": NOTES}),
        ("precondition_failed", "team_not_known", {"change": "add", "team": "x"}),
        ("precondition_failed", "own_access", {"change": "add", "person": "lead"}),
        (
            "precondition_failed",
            "own_access",
            {"change": "remove", "team": "harbor_team"},
        ),
    ):
        refused = await quoin.change("lead", CHANGE, engagement_id=HARBOR, **inputs)
        assert (refused.status, refused.code) == (status, code), inputs
    other = await quoin.change("analyst", REFRESH, person="reviewer")
    assert other.status == "invalid"
    assert await everyone(quoin) == READS


async def test_a_call_that_stopped_half_way_is_made_again(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The exclusion is written and its access rows are not. Batten refuses already."""
    port, key = quoin.local.tables.batch, uuid.uuid4().hex
    execute = port.execute
    out = {"engagement_id": HARBOR, "change": "add", "person": "analyst"}

    async def stops(operation: str, *args: Any, **kw: Any) -> Mapping[str, object]:
        if operation == "remove_document_reader":
            raise RuntimeError("the database went away")
        return await execute(operation, *args, **kw)

    monkeypatch.setattr(port, "execute", stops)
    stopped = await quoin.call("lead", CHANGE, key, **out)
    assert stopped.status != "succeeded"
    read = await quoin.call("analyst", "read_document", document_id=PLAN)
    assert read.status == "denied"
    monkeypatch.undo()
    assert (await quoin.call("lead", CHANGE, key, **out)).status == "succeeded"
    assert await everyone(quoin) == {**READS, "analyst": {}}


async def test_an_old_call_repeated_does_not_undo_a_later_one(quoin: Quoin) -> None:
    key = uuid.uuid4().hex
    team = {"engagement_id": MEADOW, "team": "harbor_team"}
    for _ in range(2):  # the second time, its row has come and gone
        again = await quoin.call("lead", CHANGE, key, change="add", **team)
        assert again.status == "succeeded"
        await changed(quoin, change="remove", **team)
    assert await everyone(quoin) == READS
    await changed(quoin, change="add", **team)
    await quoin.call("lead", CHANGE, key, change="add", **team)
    assert MEADOW in await reads(quoin, "reviewer")


async def test_two_changes_at_once_leave_the_exclusion_in_force(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """While a team is being added, somebody on it is excluded. The slower call has worked out
    its rows without that, and finds it when it looks again."""
    port = quoin.local.tables.batch
    execute = port.execute

    async def meanwhile(exclude: Callable[[], Awaitable[object]]) -> None:
        waiting = [exclude]

        async def slow(operation: str, *args: Any, **kw: Any) -> Mapping[str, object]:
            if operation == "add_engagement_reader" and waiting:
                await waiting.pop()()
            return await execute(operation, *args, **kw)

        monkeypatch.setattr(port, "execute", slow)
        await changed(quoin, change="add", engagement_id=MEADOW, team="harbor_team")

    await meanwhile(
        lambda: changed(quoin, change="add", engagement_id=MEADOW, person="reviewer")
    )
    assert await everyone(quoin) == READS


async def test_the_audit_says_who_changed_what(quoin: Quoin) -> None:
    await changed(quoin, change="add", engagement_id=MEADOW, team="harbor_team")
    ends = (datetime.now(UTC) + timedelta(days=1)).isoformat()
    out = {"person": "analyst", "document_id": PLAN, "expires_at": ends}
    await changed(quoin, change="add", engagement_id=HARBOR, **out)
    frames = [f for f in quoin.recorded().splitlines() if CHANGE in f]
    assert any(
        all(part in frame for part in ('"lead"', '"team":"harbor_team"', MEADOW))
        for frame in frames
    )
    assert any(
        all(part in frame for part in ('"person":"analyst"', PLAN, HARBOR, ends))
        for frame in frames
    )
    recorded = quoin.recorded()
    assert "tables:batch:add_document_reader" in recorded
    assert "MARKER" not in recorded
