"""Allow rows minus deny rows, and the files generated from them."""

from novirhyza_quoin.model import PATH, text
from novirhyza_quoin.policy import Entitlement, readers
from novirhyza_quoin.seed import DOCUMENTS, ENGAGEMENTS, ENTITLEMENTS, GROUPS, PEOPLE

ENGAGEMENT = (("engagement", "e1"),)
DOCUMENT = (("document", "d1"), ("engagement", "e1"))
TEAM = Entitlement("1", "group", "team", "read", "engagement", "e1", "allow")


def who(chain: tuple[tuple[str, str], ...], *rows: Entitlement) -> tuple[str, ...]:
    return readers(chain, rows, ("ann", "bob", "team"), {"team": ["ann", "bob"]})


def test_no_row_means_no_reader() -> None:
    assert who(ENGAGEMENT) == ()


def test_a_team_reads_its_engagement_and_the_documents_below_it() -> None:
    assert who(ENGAGEMENT, TEAM) == who(DOCUMENT, TEAM) == ("ann", "bob")


def test_a_person_named_like_a_group_gets_nothing_from_it() -> None:
    assert "team" not in who(ENGAGEMENT, TEAM)


def test_an_engagement_exclusion_hides_every_document() -> None:
    deny = Entitlement("2", "person", "bob", "*", "engagement", "e1", "deny")
    assert who(ENGAGEMENT, TEAM, deny) == who(DOCUMENT, TEAM, deny) == ("ann",)


def test_a_document_exclusion_hides_only_that_document() -> None:
    deny = Entitlement("2", "person", "bob", "read", "document", "d1", "deny")
    assert who(DOCUMENT, TEAM, deny) == ("ann",)
    assert who(ENGAGEMENT, TEAM, deny) == ("ann", "bob")


def test_a_write_exclusion_leaves_the_document_readable() -> None:
    deny = Entitlement("2", "person", "bob", "write", "document", "d1", "deny")
    assert who(DOCUMENT, TEAM, deny) == ("ann", "bob")


def test_a_team_nobody_knows_lets_no_one_in_and_keeps_everyone_out() -> None:
    allow = Entitlement("2", "group", "other", "read", "engagement", "e1", "allow")
    deny = Entitlement("3", "group", "other", "*", "engagement", "e1", "deny")
    assert who(ENGAGEMENT, allow) == ()
    assert who(ENGAGEMENT, TEAM, allow) == ("ann", "bob")
    assert who(ENGAGEMENT, TEAM, deny) == ()


def test_a_write_grant_does_not_let_anyone_read() -> None:
    write = Entitlement("2", "person", "ann", "write", "engagement", "e1", "allow")
    assert who(ENGAGEMENT, write) == ()


def test_the_installed_model_is_current() -> None:
    """Run `uv run python -m novirhyza_quoin.model` after changing the model or seed."""
    assert PATH.read_text() == text()


def test_the_seed_is_consistent() -> None:
    assert {d.engagement for d in DOCUMENTS} == set(ENGAGEMENTS)
    resources = set(ENGAGEMENTS) | {d.id for d in DOCUMENTS}
    assert {row.resource_id for row in ENTITLEMENTS} <= resources
    subjects = {"person": set(PEOPLE), "group": set(GROUPS)}
    assert all(row.subject in subjects[row.subject_kind] for row in ENTITLEMENTS)
    assert all(d.marker in d.body for d in DOCUMENTS)
