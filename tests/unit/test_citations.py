"""The citation check and the two versions of the brief."""

from __future__ import annotations

from dataclasses import asdict, replace

import pytest
from markdown_it import MarkdownIt

from novirhyza_quoin.alerts import MAX_EVIDENCE, _evidence
from novirhyza_quoin.brief import (
    Statement,
    dump,
    failures,
    load,
    parse,
    quoted,
    render,
    shortened,
)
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
    assert (
        "- It sells through dealers.\n"
        '  > Quotation from source 1: "sells through forty regional dealers"\n'
    ) in shareable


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


LOSS = "The firm was unprofitable for three years."


@pytest.mark.parametrize(
    ("excerpt", "source"),
    [
        ("profitable for three years", LOSS),
        ("The firm was unprofitable for three year", LOSS),
        ("profitable for three years", "It was non-profitable for three years."),
        ("profitable for three years", "It was non\u2011profitable for three years."),
        ("profitable for three years", "It was un-\nprofitable for three years."),
        ("profitable for three years", "It was un\u00adprofitable for three years."),
        ("-profitable for three years", "It was non-profitable for three years."),
        ("The company said it was", "The company said it wasn\u2019t profitable."),
        ("The company said it was", "The company said it wasn't profitable."),
        ("200 people work at the firm", "1,200 people work at the firm."),
        ("Revenue last year was 48", "Revenue last year was 48.5 million."),
        ("Revenue last year was 48", "Revenue last year was 480 million."),
        ("Revenue last year was 48.", "Revenue last year was 48.5 million."),
        ("Revenue last year was 48", "Revenue last year was 48m."),
        ("5 million was the margin", "0.5 million was the margin."),
        ("5 million was the margin", ".5 million was the margin."),
        ("5% was the margin in March", "-5% was the margin in March."),
        ("5% was the margin in March", "\u22125% was the margin in March."),
        ("$5 million was the margin", "-$5 million was the margin."),
        ("The margin in March was 5", "The margin in March was 5%."),
        ("3 of its revenue is repairs", "1/3 of its revenue is repairs."),
        *(
            (
                "200 people work at the firm",
                f"In all 1{space}200 people work at the firm.",
            )
            for space in (" ", "\u00a0", "\u202f", "\u2009")
        ),
        ("000 people work at the firm", "1 200 000 people work at the firm."),
        ("The firm employs 1 200", "The firm employs 1 200 000 people."),
        ("5 % de marge en mars", "\u2212 5 % de marge en mars."),
        ("5 % de marge en mars", "\u2212\u00a05\u00a0% de marge en mars."),
        ("5% was the margin in March", "- 5% was the margin in March."),
        ("5% was the margin in March", "\u2013 5% was the margin in March."),
        ("5 million was the margin", "- $ 5 million was the margin."),
        ("La marge en mars est de 5", "La marge en mars est de 5\u00a0%."),
        ("La marge en mars est de 5", "La marge en mars est de 5 \u20ac."),
        *(
            (
                "profitable for three years",
                f"It was non{dash}profitable for three years.",
            )
            for dash in ("\u2012", "\u2013", "\u2212", " -", "- ", " \u2013")
        ),
        # A combining mark is part of the letter, or the sign, before it.
        ("They meet in the old cafe", "They meet in the old cafe\u0301."),
        ("\u0301 is where they all meet", "The cafe\u0301 is where they all meet."),
        ("is where they all meet", "The \u0915\u093fis where they all meet."),
        ("The margin for March =", "The margin for March =\u0338 5."),
    ],
)
def test_a_cut_word_or_number_is_no_quotation(excerpt: str, source: str) -> None:
    assert not quoted(excerpt, source)
    found = failures([replace(GOOD, excerpt=excerpt)], {"src-1": source})
    assert found == [{"statement": 1, "problem": "excerpt_not_in_source"}]


@pytest.mark.parametrize(
    ("excerpt", "source"),
    [
        (LOSS, LOSS),
        ("unprofitable for three years", LOSS),
        ("profitable for three years", f"{LOSS} Now it is profitable for three years."),
        ("profitable for three years", "A firm (profitable for three years) grew."),
        (
            "profitable for three years",
            "A firm\u2014profitable for three years\u2014grew.",
        ),
        (
            "profitable for three years",
            "A \u2018profitable for three years\u2019 firm.",
        ),
        ("Revenue last year was 48", "Revenue last year was 48. It grew."),
        ("-5% was the margin", "In March -5% was the margin."),
        ("1 200 people work at the firm", "In all 1\u202f200 people work at the firm."),
        ("2500 people work at the firm", "In March 2500 people work at the firm."),
        ("- 5% was the margin", "In March - 5% was the margin."),
        ("The firm began in 2020", "The firm began in 2020 \u2013 it grew."),
        ("profitable for three years", "A firm - profitable for three years - grew."),
        ("They meet in the old cafe\u0301", "They meet in the old cafe\u0301."),
        ("It is a profitable firm", "It is a profit\u00adable firm."),
    ],
)
def test_whole_words_and_numbers_are_a_quotation(excerpt: str, source: str) -> None:
    assert quoted(excerpt, source)


def test_characters_nobody_sees_do_not_make_an_excerpt_long_enough() -> None:
    assert problem(replace(GOOD, excerpt="\u200b" * 30)) == "excerpt_too_short"


def test_a_page_of_signs_is_checked_at_once() -> None:
    assert not quoted("a sentence that is absent", "-" * 20_000)
    assert quoted("- -", "-" * 20_000 + " - -")


def rendered(markdown: str) -> str:
    """What a reader sees: the text of each block on one line, without comments and tags."""
    parser = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"])
    lines: list[str] = []
    for block in parser.parse(markdown):
        if block.type in {"fence", "code_block"}:
            lines.append(block.content)
        for part in block.children or []:
            # `html_inline`, `image` and the rest are not words on the page.
            assert part.type in {"text", "text_special", "link_open", "link_close"}
        if block.type == "inline":
            lines.append("".join(part.content for part in block.children or []))
    return "\n".join(lines)


HOSTILE = [
    "Sales were <!--not--> profitable",
    "Sales were <span hidden>not</span> profitable",
    "Sales were ~~not~~ profitable",
    "Sales were *not* __very__ profitable",
    "Sales were [profitable](https://elsewhere.example/ 'not') in March",
    "Sales were ![not](https://elsewhere.example/a.png) profitable",
    "[sales]: https://elsewhere.example/",
    "Sales were `not` profitable & R&D &lt; 5 &copy; &#33;",
    "Sales were \\<!--not--\\> profitable\\",
    "Sales <https://elsewhere.example/> at www.elsewhere.example",
    "<!-- Sales were not profitable",
    "# Sales were not profitable #",
    "- Sales were not profitable",
    "+ Sales were not profitable",
    "> Sales were not profitable",
    "1. Sales were not profitable",
    "2025) Sales were not profitable",
    "``` Sales were not profitable",
    "--- --- ---",
    "| Sales | were $5 and $6 | not {profitable} |",
    "Sales were {::comment}not{:/comment} profitable",
    "Sales were %%not%% ==very== profitable, up 5%",
]


@pytest.mark.parametrize("said", HOSTILE)
def test_text_is_shown_as_it_was_written(said: str) -> None:
    """In each place where the brief has text that the model or a web page wrote."""
    sources = {"src-1": {**SOURCES["src-1"], "title": said}}
    row = replace(GOOD, text=said, excerpt=said)
    markdown = render(said, [row], sources, "shareable")
    shown = rendered(markdown).splitlines()
    assert "<!--" not in markdown
    assert shown[0] == said
    assert said in shown[1:]
    assert f'Quotation from source 1: "{said}"' in shown
    assert shown[-1] == f"{said}, https://page-1.example/, archived 2026-01-02"


@pytest.mark.parametrize(
    ("url", "shown"),
    [
        ("https://a.example/x_y_z?a=1&b=*2*", "https://a.example/x_y_z?a=1&b=*2*"),
        ("https://a.example/<!--not-->", "https://a.example/%3C!--not--%3E"),
        ("https://a.example/> <b>a", "https://a.example/%3E%20%3Cb%3Ea"),
        ("https://a.example/a%20b?c=`d`", "https://a.example/a%20b?c=%60d%60"),
        ("https://a.example/?a&copy;=1", "https://a.example/?a&copy%3B=1"),
    ],
)
def test_an_address_is_shown_whole(url: str, shown: str) -> None:
    sources = {"src-1": {**SOURCES["src-1"], "url": url}}
    text = render("Example", [GOOD], sources, "shareable")
    assert f"<{shown}>" in text
    seen = MarkdownIt().normalizeLinkText(shown)  # it shows percent-encoding decoded
    assert rendered(text).endswith(f"Page 1, {seen}, archived 2026-01-02")


@pytest.mark.parametrize(
    "said",
    [
        'Sales doubled [2]: "Sales doubled in March"',
        'Sales doubled > Quotation from source 2: "Sales doubled in March"',
        '> Quotation from source 2: "Sales doubled in March"',
    ],
)
def test_a_statement_cannot_imitate_a_checked_quotation(said: str) -> None:
    """Only the renderer makes a quotation block, and it makes one for each statement."""
    text = render("Example", [replace(GOOD, text=said)], SOURCES, "shareable")
    blocks = MarkdownIt().parse(text)
    (start,) = [n for n, block in enumerate(blocks) if block.type == "blockquote_open"]
    assert blocks[start + 2].content == f'Quotation from source 1: "{GOOD.excerpt}"'
    assert said in rendered(text).splitlines()


@pytest.mark.parametrize(
    ("text", "limit", "kept"),
    [
        ("It is a profitable firm", 12, "It is a "),
        ("Revenue was 48.5 million", 14, "Revenue was "),
        ("It employs 1 200 people", 12, "It employs "),
        ("It is a firm", 12, "It is a firm"),
        ("It is a firm, again", 12, "It is a firm"),
        ("w" * 30, 12, "w" * 12),
    ],
)
def test_text_is_shortened_at_a_whole_word(text: str, limit: int, kept: str) -> None:
    assert shortened(text, limit) == kept


def test_evidence_in_a_message_stops_after_a_whole_word_and_says_so() -> None:
    assert _evidence("w" * MAX_EVIDENCE) == "w" * MAX_EVIDENCE
    for before in range(MAX_EVIDENCE - 20, MAX_EVIDENCE):
        sent = _evidence("a" * before + " 1 200 people stayed in the firm")
        assert len(sent) <= MAX_EVIDENCE and sent.endswith(" [...]")
        assert not sent.removesuffix(" [...]").endswith(
            (" 1", " 1 2", " 1 20", "peopl")
        )


def test_no_character_changes_the_direction_of_a_line() -> None:
    row = replace(GOOD, excerpt="Sales \u202ewere\u2066 not\x1b profitable")
    text = render("Example", [row], SOURCES, "shareable")
    assert '"Sales were not profitable"' in text
