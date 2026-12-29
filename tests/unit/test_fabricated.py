"""A deployed model that UMF will install, and the rows a test deployment gets afterwards."""

from __future__ import annotations

import json
from typing import Any, cast

import pytest
from batten.contracts import InstalledPerson
from umf_access.build.migrations import prepare_table_migrations
from umf_access.lifecycle import CatalogError
from umf_codegen import compile_table_deployment, compile_table_migration

from novirhyza_quoin import fabricated
from novirhyza_quoin.model import DATABASE, RECORDS, build, deployed
from novirhyza_quoin.seed import DOCUMENTS, ENGAGEMENTS

ROBIN, SAM = "user:robin@example.org", "user:sam@example.org"
ROBIN_ID, SAM_ID = "workspace-user:1001", "workspace-user:1002"
PAIR = {
    "analyst": InstalledPerson(ROBIN_ID, ROBIN),
    "reviewer": InstalledPerson(SAM_ID, SAM),
}


def plan(model: str) -> dict[str, Any]:
    """UMF's own plan for a first install."""
    compiled: Any = compile_table_deployment(model, configuration=cast(Any, DATABASE))
    assert compiled["status"] == "compiled", compiled
    first: Any = compile_table_migration(
        migration_id="001",
        predecessor=None,
        previous_bundle=None,
        next_bundle=compiled["bundle"],
    )
    assert first["status"] == "compiled", first
    return first["plan"]


def test_umf_prepares_the_deployed_model_and_refuses_the_seeded_one() -> None:
    """`tables-migrate` takes only a prepared migration: no rows, and no step that must run
    outside the transaction, such as an index built concurrently."""
    first = plan(deployed().decode())
    assert {step["transaction"] for step in first["steps"]} == {"required"}
    assert "index" not in {step["kind"] for step in first["steps"]}
    assert prepare_table_migrations([first])
    with pytest.raises(CatalogError, match="prepared-migration-effects-unsupported"):
        prepare_table_migrations([plan(json.dumps(build()))])


def test_the_deployed_model_differs_only_by_its_rows() -> None:
    local: Any = build()
    release: Any = json.loads(deployed())
    for document in (local, release):
        (module,) = document["modules"]
        rows = module["extensions"]["umf.tables"].pop("seedSets")
        assert bool(rows) == (document is local)
    assert release == local
    for word in (*ENGAGEMENTS, *(document.marker for document in DOCUMENTS)):
        assert word not in deployed().decode()


def test_each_row_names_the_person_who_stands_in() -> None:
    found = fabricated.entitlements(PAIR)
    assert len({row.id for row in found}) == len(found)
    assert {row.subject_kind for row in found} == {"person"}
    assert {(row.subject, row.resource_id, row.effect) for row in found} == {
        (ROBIN_ID, "eng-harbor", "allow"),
        (SAM_ID, "eng-harbor", "allow"),
        (ROBIN_ID, "eng-meadow", "allow"),
        (ROBIN_ID, "eng-meadow", "deny"),
        (SAM_ID, "doc-harbor-costs", "deny"),
    }
    rows = fabricated.rows(PAIR)
    readers = {values for record, values in rows if record.endswith("Access")}
    assert readers == {
        ("eng-harbor", "quoin_analyst"),
        ("eng-harbor", "quoin_reviewer"),
        ("doc-harbor-plan", "quoin_analyst"),
        ("doc-harbor-plan", "quoin_reviewer"),
        ("doc-harbor-costs", "quoin_analyst"),
    }


def test_what_lets_somebody_read_is_written_last() -> None:
    rows = fabricated.rows(PAIR)
    records = [record for record, _values in rows]
    assert records == sorted(records, key=list(fabricated.COMMANDS).index)
    effect = RECORDS["Entitlement"][1].index("ent_effect")
    effects = [values[effect] for record, values in rows if record == "Entitlement"]
    assert effects == sorted(effects, reverse=True)  # each deny before any allow


def test_a_new_person_in_a_place_gets_rows_of_their_own() -> None:
    """Each row is written once by its id, so one id for two people would leave the second
    without the row."""
    first = {row.id for row in fabricated.entitlements(PAIR)}
    other = InstalledPerson("workspace-user:1003", "user:kim@example.org")
    moved = {
        person: other if who.login == ROBIN else who for person, who in PAIR.items()
    }
    later = fabricated.entitlements(moved)
    assert {row.subject for row in later if row.id in first} == {SAM_ID}
    assert {row.subject for row in later if row.id not in first} == {other.id}
    assert not any("@" in row.id or "example" in row.id for row in later)
