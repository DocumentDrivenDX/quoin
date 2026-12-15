"""The citation check and the two versions of the brief."""

from __future__ import annotations

from dataclasses import asdict, replace

import pytest

from novirhyza_quoin.brief import Statement, dump, failures, load, parse, render
from novirhyza_quoin.records import Refused

PAGE = "It sells through forty\n  regional dealers and repairs shelving."
GOOD = Statement(
    "business_model",
    "It sells through dealers.",
    "src-1",
    "sells through forty regional dealers",
    hypothesis=False,
    internal=False,
)
NOTE = replace(
    GOOD,
    track="financials",
    text="Ask about margins.",
    source_id="src-2",
    internal=True,
)
SOURCES = {
    f"src-{n}": {
        "title": f"Page {n}",
        "url": f"https://page-{n}.example/",
        "archived_on": "2026-01-02",
    }
    for n in (1, 2)
}


def problem(statement: Statement) -> object:
    found = failures([statement], {"src-1": PAGE})
    return found[0]["problem"] if found else None


def test_an_excerpt_is_found_word_for_word_across_line_breaks() -> None:
    assert problem(GOOD) is None


@pytest.mark.parametrize(
    ("changed", "expected"),
    [
        ({"excerpt": "sells through fifty regional dealers"}, "excerpt_not_in_source"),
        ({"excerpt": "Sells through forty regional dealers"}, "excerpt_not_in_source"),
        ({"excerpt": "dealers"}, "excerpt_too_short"),
        ({"excerpt": ""}, "excerpt_too_short"),
        ({"source_id": "src-9"}, "source_not_archived"),
    ],
)
def test_a_wrong_citation_fails(changed: dict[str, str], expected: str) -> None:
    assert problem(replace(GOOD, **changed)) == expected


def test_failures_are_counted_from_one() -> None:
    bad = replace(GOOD, source_id="src-9")
    assert [f["statement"] for f in failures([GOOD, bad], {"src-1": PAGE})] == [2]


def test_the_shareable_version_has_no_internal_statement_or_its_source() -> None:
    internal = render("Example", [GOOD, NOTE], SOURCES, "internal")
    shareable = render("Example", [GOOD, NOTE], SOURCES, "shareable")
    assert "Internal. Ask about margins." in internal and "Page 2" in internal
    for hidden in ("margins", "Page 2", "page-2", "Internal"):
        assert hidden not in shareable
    assert "It sells through dealers. [1]" in shareable


def test_each_track_says_whether_evidence_was_found() -> None:
    text = render("Example", [GOOD, NOTE], SOURCES, "shareable")
    assert text.count("No evidence was found.") == 3
    assert text.count("Evidence was found, and none of it is for sharing.") == 1


def test_a_draft_reads_back_as_it_was_saved() -> None:
    assert load(dump([GOOD, NOTE])) == (GOOD, NOTE)


@pytest.mark.parametrize(
    "statements",
    [
        [],
        "text",
        [asdict(GOOD)] * 41,
        [{**asdict(GOOD), "track": "other"}],
        [{**asdict(GOOD), "internal": "no"}],
        [{**asdict(GOOD), "text": "two\n## lines"}],
        [{**asdict(GOOD), "extra": "x"}],
    ],
)
def test_a_malformed_draft_is_refused(statements: object) -> None:
    with pytest.raises(Refused):
        parse(statements)
