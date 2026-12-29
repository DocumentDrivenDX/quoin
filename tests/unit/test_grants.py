"""Person rows are named through one function and are not part of the install seed."""

from __future__ import annotations

import json
import re

import pytest
from batten.contracts import InstalledPerson

from novirhyza_quoin import model
from novirhyza_quoin.fabricated import entitlements
from novirhyza_quoin.grants import (
    Logins,
    UnknownPerson,
    grant_subject,
    login_of,
    person_rows,
)
from novirhyza_quoin.seed import ENTITLEMENTS, PEOPLE


def test_the_install_seed_holds_group_rows_only() -> None:
    seeded = json.dumps(model._seed_set())
    assert not re.search(r'"string":\s*"person"', seeded)
    assert '"harbor_team"' in seeded


# Made-up ids, one for each fixture login.
IDS = {login: f"local:{n:032x}" for n, login in enumerate(PEOPLE, start=1)}
INSTALLED = {
    f"role_{login}": InstalledPerson(found, login) for login, found in IDS.items()
}


def test_the_subject_is_the_permanent_id_and_the_login_is_its_inverse() -> None:
    for login, found in IDS.items():
        assert grant_subject(INSTALLED, login) == found
        assert login_of(INSTALLED, found) == login


def test_a_login_nobody_has_names_no_id_and_an_id_nobody_has_matches_no_login() -> None:
    with pytest.raises(UnknownPerson):
        grant_subject(INSTALLED, "stranger")
    unknown = "local:" + "f" * 32
    assert login_of(INSTALLED, unknown) == unknown not in PEOPLE


def test_the_person_rows_are_the_seeds_with_each_subject_an_id() -> None:
    written = person_rows(IDS)
    expected = [row for row in ENTITLEMENTS if row.subject_kind == "person"]
    assert [row.id for row in written] == [row.id for row in expected]
    assert all(row.subject in IDS.values() for row in written)
    only = person_rows({"analyst": IDS["analyst"]})
    assert only and all(row.subject == IDS["analyst"] for row in only)


def test_the_fabricated_load_names_people_by_id() -> None:
    mine = {"lead": InstalledPerson("workspace-user:1001", "user:lead@example.test")}
    persons = [row for row in entitlements(mine) if row.subject_kind == "person"]
    assert persons and {row.subject for row in persons} == {"workspace-user:1001"}


def test_logins_follows_the_host_map_as_it_is_filled() -> None:
    filled: dict[str, InstalledPerson] = {}
    view = Logins(filled)
    assert dict(view) == {}
    filled.update(INSTALLED)
    assert view["role_lead"] == "lead" and len(view) == len(INSTALLED)
