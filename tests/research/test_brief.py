"""The brief: drafted without web tools, from archived pages, and never with a bad quotation."""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from dataclasses import replace
from typing import TYPE_CHECKING

import pytest
from turns import Script, ask, offered, results

from novirhyza_quoin import recorded, research_agent
from novirhyza_quoin.recorded import PAGES, SITE, Recorded
from novirhyza_quoin.research import MIN_SOURCES, TRACKS

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

WEB = set(research_agent.WEB_TOOLS)


class Research:
    """One confirmed subject, with the first pages of the fabricated web archived."""

    def __init__(self, quoin: Quoin, session: str, subject: str) -> None:
        self.quoin, self.session, self.subject = quoin, session, subject
        self.sources = list[str]()

    @classmethod
    async def started(
        cls, quoin: Quoin, pages: int = MIN_SOURCES, name: str = "Example Industries"
    ) -> Research:
        client = quoin.agents.client(quoin.person("analyst"))
        session = (await client.create(spec=research_agent.AGENT_ID)).id
        made = await quoin.change(
            "analyst",
            "propose_subject",
            name=name,
            website=SITE,
            kind="private",
        )
        research = cls(quoin, session, str(made.result["subject_id"]))
        await research.change("confirm_subject", session_id=session, withheld_terms=[])
        for track, page in zip(TRACKS, PAGES[:pages], strict=False):
            kept = await research.change("fetch_page", track=track, url=page.url)
            research.sources.append(str(kept["source_id"]))
        return research

    async def change(self, operation: str, **inputs: object) -> dict[str, object]:
        found = await self.quoin.change(
            "analyst", operation, subject_id=self.subject, **inputs
        )
        assert found.status == "succeeded", found
        return dict(found.result)

    async def read(self, operation: str, **inputs: object) -> dict[str, object]:
        found = await self.quoin.call(
            "analyst", operation, None, subject_id=self.subject, **inputs
        )
        assert found.status == "succeeded", found
        return dict(found.result)

    async def turn(
        self, *calls: tuple[str, Mapping[str, object]]
    ) -> tuple[Script, list[str]]:
        script = Script(*((n, {"subject_id": self.subject, **i}) for n, i in calls))
        result = await ask(self.quoin, "analyst", self.session, "Go on", script)
        return script, results(result.messages)

    def statement(self, page: int = 0, **changed: object) -> dict[str, object]:
        return {
            "track": TRACKS[page],
            "text": "A finding.",
            "source_id": self.sources[page],
            "excerpt": PAGES[page].text.split(". ")[0],
            "hypothesis": False,
            "internal": False,
            **changed,
        }


async def test_drafting_starts_when_enough_pages_are_archived(quoin: Quoin) -> None:
    research = await Research.started(quoin, MIN_SOURCES - 1)
    page = {"track": TRACKS[-1], "url": PAGES[MIN_SOURCES - 1].url}
    script, _results = await research.turn(("fetch_page", page))
    before, after = (offered(request) for request in script.requests)
    assert before == WEB | {"read_source"}
    assert after == {"read_source", "save_brief_draft"}
    assert "Draft the brief" in script.requests[1].system


async def test_no_web_tool_is_offered_while_drafting(quoin: Quoin) -> None:
    research = await Research.started(quoin)
    sent = len(quoin.web.sent)
    script, _results = await research.turn(("web_search", {"query": "leadership"}))
    assert offered(script.requests[0]) == {"read_source", "save_brief_draft"}
    assert len(script.requests) == 1  # Tether ended the turn on a tool it did not offer
    assert len(quoin.web.sent) == sent


async def test_the_last_page_closes_the_web_to_a_call_made_with_it(
    quoin: Quoin,
) -> None:
    """One answer asks for the last page and for a search: the state is checked for each."""
    research = await Research.started(quoin, MIN_SOURCES - 1)
    page = {"track": TRACKS[-1], "url": PAGES[MIN_SOURCES - 1].url}
    sent = len(quoin.web.sent)
    script = Script(
        ("fetch_page", {"subject_id": research.subject, **page}),
        ("web_search", {"subject_id": research.subject, "query": "leadership"}),
        together=True,
    )
    result = await ask(quoin, "analyst", research.session, "Go on", script)
    fetched, searched = results(result.messages)
    assert '"source_id"' in fetched
    assert "x.batten.state_tool_not_offered" in searched
    assert len(quoin.web.sent) == sent + 1


async def test_a_quotation_that_is_not_in_its_source_is_never_rendered(
    quoin: Quoin,
) -> None:
    research = await Research.started(quoin)
    wrong = research.statement(1, excerpt="Revenue was 84 million in the last year")
    draft = {"statements": [research.statement(), wrong]}
    script, found = await research.turn(
        ("save_brief_draft", draft),
        ("verify_citations", {}),
        ("render_brief", {"version": "shareable"}),
    )
    assert '"problem":"excerpt_not_in_source","statement":2' in found[1]
    assert found[2] == "precondition_failed: citations_not_verified"
    assert offered(script.requests[1]) == {
        "read_source",
        "save_brief_draft",
        "verify_citations",
        "render_brief",
    }

    fixed = {"statements": [research.statement(), research.statement(1)]}
    _script, found = await research.turn(
        ("save_brief_draft", fixed),
        ("verify_citations", {}),
        ("render_brief", {"version": "shareable"}),
    )
    assert '"failures":[]' in found[1]
    assert ".draft-02" in found[2]


LOSS = Recorded(
    f"https://{SITE}/results?a=<!--1-->",
    "Results <!--not--> audited",
    "The firm was unprofitable for three years. Its 1,200 people stayed. Sales were "
    "<!--not--> profitable in the north.",
)


async def archived(
    quoin: Quoin,
    monkeypatch: pytest.MonkeyPatch,
    name: str = "Example Industries",
    text: str = LOSS.text,
) -> Research:
    """A confirmed subject with the page above, or one with this text, as its one source."""
    monkeypatch.setattr(recorded, "PAGES", (*PAGES, replace(LOSS, text=text)))
    research = await Research.started(quoin, 0, name)
    kept = await research.change("fetch_page", track=TRACKS[0], url=LOSS.url)
    research.sources.append(str(kept["source_id"]))
    return research


@pytest.mark.parametrize(
    ("excerpt", "text"),
    [
        ("profitable for three years", LOSS.text),
        ("The firm was unprofitable for three year", LOSS.text),
        ("200 people stayed. Sales were", LOSS.text),
        ("200 people work at the firm", "1 200 people work at the firm."),
        ("200 people work at the firm", "1\u00a0200 people work at the firm."),
        ("200 people work at the firm", "1\u202f200 people work at the firm."),
        ("200 people work at the firm", "1\u2009200 people work at the firm."),
        ("5 % de marge en mars", "\u2212 5 % de marge en mars."),
        ("5% was the margin in March", "- 5% was the margin in March."),
        ("profitable for three years", "It was non\u2013profitable for three years."),
        ("profitable for three years", "It was non -profitable for three years."),
        # The page is cut where its last number would lose a digit.
        ("The margin in March was 48", f"{'a ' * 9_987}The margin in March was 480."),
    ],
)
async def test_a_quotation_that_cuts_a_word_or_number_is_never_rendered(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch, excerpt: str, text: str
) -> None:
    research = await archived(quoin, monkeypatch, text=text)
    cut = research.statement(excerpt=excerpt)
    await research.change("save_brief_draft", statements=[cut])
    checked = await research.read("verify_citations")
    assert checked["failures"] == [{"statement": 1, "problem": "excerpt_not_in_source"}]
    refused = await quoin.call(
        "analyst",
        "render_brief",
        None,
        subject_id=research.subject,
        version="shareable",
    )
    assert (refused.status, refused.code) == (
        "precondition_failed",
        "citations_not_verified",
    )


async def test_a_comment_in_a_page_hides_no_word_of_the_brief(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    research = await archived(quoin, monkeypatch, "Example <!--not--> Industries")
    said = "Sales were <!--not--> profitable"
    row = research.statement(text=said, excerpt=f"{said} in the north.")
    await research.change("save_brief_draft", statements=[row])
    made = str((await research.read("render_brief", version="shareable"))["markdown"])
    assert "<!--" not in made
    shown = "&lt;!--not--&gt;"
    assert f"# Example {shown} Industries" in made
    assert f"- Sales were {shown} profitable\n" in made
    assert f'  > Quotation from source 1: "Sales were {shown} profitable in' in made
    assert (
        f"1. Results {shown} audited, <https://{SITE}/results?a=%3C!--1--%3E>" in made
    )


async def test_a_source_of_another_subject_cannot_be_cited(quoin: Quoin) -> None:
    other, research = await Research.started(quoin), await Research.started(quoin)
    cited = research.statement(source_id=other.sources[0])
    await research.change("save_brief_draft", statements=[cited])
    checked = await research.read("verify_citations")
    assert checked["failures"] == [{"statement": 1, "problem": "source_not_archived"}]


async def test_the_shareable_version_leaves_out_internal_statements(
    quoin: Quoin,
) -> None:
    research = await Research.started(quoin)
    note = research.statement(1, text="Ask about margins.", internal=True)
    await research.change("save_brief_draft", statements=[research.statement(), note])
    internal = await research.read("render_brief", version="internal")
    shareable = await research.read("render_brief", version="shareable")
    assert "Ask about margins." in str(internal["markdown"])
    assert "margins" not in str(shareable["markdown"])
    assert PAGES[1].url not in str(shareable["markdown"])
    assert PAGES[0].url in str(shareable["markdown"])


async def test_reopening_the_subject_stops_the_brief(quoin: Quoin) -> None:
    research = await Research.started(quoin)
    await research.change("save_brief_draft", statements=[research.statement()])
    await research.change("reopen_subject")
    for operation, inputs in (
        ("render_brief", {"version": "internal"}),
        ("save_brief_draft", {"statements": [research.statement()]}),
    ):
        refused = await quoin.change(
            "analyst", operation, subject_id=research.subject, **inputs
        )
        assert (refused.status, refused.code) == ("denied", "subject_not_confirmed")


async def test_a_repeated_save_is_one_draft(quoin: Quoin) -> None:
    research = await Research.started(quoin)
    key = uuid.uuid4().hex
    inputs = {"subject_id": research.subject, "statements": [research.statement()]}
    first = await quoin.call("analyst", "save_brief_draft", key, **inputs)
    second = await quoin.call("analyst", "save_brief_draft", key, **inputs)
    assert first.status == "succeeded"
    assert first.result == second.result


async def test_another_person_reads_no_draft(quoin: Quoin) -> None:
    research = await Research.started(quoin)
    await research.change("save_brief_draft", statements=[research.statement()])
    for operation, inputs in (
        ("verify_citations", {}),
        ("render_brief", {"version": "internal"}),
    ):
        refused = await quoin.call(
            "lead", operation, subject_id=research.subject, **inputs
        )
        assert refused.status == "not_found"


async def test_no_statement_is_recorded(quoin: Quoin) -> None:
    research = await Research.started(quoin)
    said = research.statement(text="Marmalade margins.")
    await research.turn(
        ("save_brief_draft", {"statements": [said]}),
        ("render_brief", {"version": "internal"}),
    )
    recorded = quoin.recorded()
    assert "armalade" not in recorded
    assert str(said["excerpt"]) not in recorded


async def test_the_longest_turn_can_be_read_back(quoin: Quoin) -> None:
    research = await Research.started(quoin)
    steps = research_agent.AGENT["max_steps"]
    assert isinstance(steps, int)
    reading = ("read_source", {"source_id": research.sources[0]})
    script, found = await research.turn(*[reading] * (steps - 1))
    assert len(script.requests) == steps
    assert len(found) == steps - 1
