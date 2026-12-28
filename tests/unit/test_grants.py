"""Person rows are named through one function and are not part of the install seed."""

from __future__ import annotations

import json
import re

from novirhyza_quoin import model
from novirhyza_quoin.fabricated import entitlements
from novirhyza_quoin.grants import grant_subject, login_of, person_rows
from novirhyza_quoin.seed import ENTITLEMENTS, PEOPLE


def test_the_install_seed_holds_group_rows_only() -> None:
    seeded = json.dumps(model._seed_set())
    assert not re.search(r'"string":\s*"person"', seeded)
    assert '"harbor_team"' in seeded


def test_the_subject_and_the_login_are_each_others_inverse() -> None:
    for login in PEOPLE:
        assert login_of(grant_subject(login)) == login


def test_the_person_rows_are_the_seeds_with_each_subject_as_a_grant_names_it() -> None:
    written = person_rows(PEOPLE)
    expected = [row for row in ENTITLEMENTS if row.subject_kind == "person"]
    assert [row.id for row in written] == [row.id for row in expected]
    assert all(row.subject == grant_subject(row.subject) for row in written)
    assert person_rows(["analyst"]) and all(
        row.subject == "analyst" for row in person_rows(["analyst"])
    )


def test_the_fabricated_load_names_people_through_the_same_function() -> None:
    rows = entitlements({"lead": "user:lead@example.test"})
    persons = [row for row in rows if row.subject_kind == "person"]
    assert persons and {row.subject for row in persons} == {
        grant_subject("user:lead@example.test")
    }
