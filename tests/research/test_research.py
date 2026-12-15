"""Company research: confirm the subject, then look it up, and keep withheld terms inside."""

from __future__ import annotations

import uuid
from typing import TYPE_CHECKING

import pytest
from batten.tether import parse_cases, run_cases
from turns import Script, ask, frames, offered, results

from novirhyza_quoin import research_agent
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.recorded import PAGES, SITE
from novirhyza_quoin.research import TRACKS
from novirhyza_quoin.workflows import cases

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

ABOUT = f"https://{SITE}/about"
WEB = set(research_agent.WEB_TOOLS)


async def session(quoin: Quoin, person: str = "analyst") -> str:
    client = quoin.agents.client(quoin.person(person))
    return (await client.create(spec=research_agent.AGENT_ID)).id


async def propose(quoin: Quoin, person: str = "analyst") -> str:
    made = await quoin.change(
        person,
        "propose_subject",
        name="Example Industries",
        website=SITE,
        kind="private",
    )
    assert made.status == "succeeded", made
    return str(made.result["subject_id"])


async def confirmed(
    quoin: Quoin, *terms: str, person: str = "analyst"
) -> tuple[str, str]:
    ident, subject = await session(quoin, person), await propose(quoin, person)
    done = await quoin.change(
        person,
        "confirm_subject",
        session_id=ident,
        subject_id=subject,
        withheld_terms=list(terms),
    )
    assert done.status == "succeeded", done
    return ident, subject


async def test_the_evaluation_cases_pass(quoin: Quoin) -> None:
    quoin.switch.model = DemoModel()
    found = await run_cases(
        quoin.agents,
        quoin.port,
        parse_cases(cases(research_agent.EVALS)),
        actor=quoin.person("analyst"),
    )
    assert {r.case: (r.outcome, r.failures) for r in found} == {
        "proposes-before-looking-anything-up": ("passed", ()),
        "asks-when-the-company-is-unclear": ("passed", ()),
        "live-asks-when-the-company-is-unclear": ("skipped", ("needs a live model",)),
    }


async def test_nothing_is_looked_up_before_the_subject_is_confirmed(
    quoin: Quoin,
) -> None:
    ident, subject = await session(quoin), await propose(quoin)
    sent = len(quoin.web.sent)
    look = ("web_search", {"subject_id": subject, "query": "Example Industries"})
    script = Script(look)
    result = await ask(quoin, "analyst", ident, "Search", script)
    assert (result.stop_reason, result.reason) == (
        "model_unavailable",
        "invalid_response",
    )
    assert offered(script.requests[0]) == {"propose_subject"}
    # The operation refuses too, for a caller that is not the agent.
    refused = await quoin.call("analyst", "web_search", **look[1])
    assert (refused.status, refused.code) == ("denied", "subject_not_confirmed")
    assert len(quoin.web.sent) == sent

    await quoin.change(
        "analyst",
        "confirm_subject",
        session_id=ident,
        subject_id=subject,
        withheld_terms=[],
    )
    script = Script(look)
    result = await ask(quoin, "analyst", ident, "Search", script)
    assert ABOUT in results(result.messages)[0]
    assert offered(script.requests[0]) == WEB | {"read_source"}
    assert "Collect public sources" in script.requests[0].system


async def test_the_agent_researches_drafts_and_renders(quoin: Quoin) -> None:
    ident = await session(quoin)
    result = await ask(
        quoin,
        "analyst",
        ident,
        f"Research Example Industries ({SITE}), a private company.",
    )
    (proposed,) = (m for m in result.messages if m.role == "tool")
    subject = proposed.content.split('"')[3]
    await quoin.change(
        "analyst",
        "confirm_subject",
        session_id=ident,
        subject_id=subject,
        withheld_terms=["Northgate"],
    )
    result = await ask(quoin, "analyst", ident, f"{subject} is confirmed. Start.")
    assert result.stop_reason == "final"
    called = [c.name for m in result.messages for c in m.tool_calls]
    assert called == [
        *["web_search", "fetch_page"] * 5,
        "save_brief_draft",
        "verify_citations",
        "render_brief",
        "render_brief",
    ]
    assert result.messages[-1].content.startswith("The brief is ready.")
    progress = await quoin.call("analyst", "research_progress", session_id=ident)
    assert progress.result["draft"] == f"{subject}.draft-01"
    sources = progress.result["sources"]
    assert isinstance(sources, list)
    assert {s["track"] for s in sources} == set(TRACKS)
    read = await quoin.call(
        "analyst", "read_source", subject_id=subject, source_id=sources[0]["id"]
    )
    assert read.result["text"] in {page.text for page in PAGES}


@pytest.mark.parametrize(
    ("tool", "inputs"),
    [
        ("web_search", {"query": "Example Industries north-gate order"}),
        ("public_filings", {"query": "NORTHGATE"}),
        ("site_map", {"website": "www.northgate.example"}),
        (
            "fetch_page",
            {"track": "financials", "url": "https://news.example/?q=north%67ate"},
        ),
        ("web_search", {"query": "xn--northgate"}),
        ("web_search", {"query": "north%2567ate"}),
        ("public_filings", {"query": "n\u00f6rthgate"}),
        ("site_map", {"website": "xn--northgate.example"}),
        (
            "fetch_page",
            {"track": "financials", "url": "https://news.example/?q=xn--northgate"},
        ),
        (
            "fetch_page",
            {"track": "financials", "url": "https://xn--northgate.example/"},
        ),
    ],
)
async def test_a_withheld_term_never_leaves_the_host(
    quoin: Quoin, tool: str, inputs: dict[str, str]
) -> None:
    ident, subject = await confirmed(quoin, "Northgate")
    sent = len(quoin.web.sent)
    script = Script((tool, {"subject_id": subject, **inputs}))
    result = await ask(quoin, "analyst", ident, "Go on", script)
    assert results(result.messages) == ["denied: withheld_term"]
    assert len(quoin.web.sent) == sent


async def test_another_subject_cannot_be_used_to_avoid_the_withheld_terms(
    quoin: Quoin,
) -> None:
    _other, free = await confirmed(quoin)
    ident, _subject = await confirmed(quoin, "Northgate")
    sent = len(quoin.web.sent)
    script = Script(("web_search", {"subject_id": free, "query": "Northgate"}))
    result = await ask(quoin, "analyst", ident, "Go on", script)
    assert "x.batten.denied" in results(result.messages)[0]
    assert len(quoin.web.sent) == sent


async def test_reopening_the_subject_returns_to_the_first_state(quoin: Quoin) -> None:
    ident, subject = await confirmed(quoin)
    reopened = await quoin.change("analyst", "reopen_subject", subject_id=subject)
    assert reopened.status == "succeeded"
    script = Script(("web_search", {"subject_id": subject, "query": "leadership"}))
    result = await ask(quoin, "analyst", ident, "Go on", script)
    assert result.stop_reason == "model_unavailable"
    assert offered(script.requests[0]) == {"propose_subject"}


async def test_reopening_during_a_turn_stops_the_next_call(quoin: Quoin) -> None:
    """The tools were offered, and the state changed before the call."""
    ident, subject = await confirmed(quoin)
    sent = len(quoin.web.sent)

    class Reopening(Script):
        async def stream(self, request):  # noqa: ANN001, ANN202
            if not self.requests:
                await quoin.change("analyst", "reopen_subject", subject_id=subject)
            async for item in super().stream(request):
                yield item

    script = Reopening(("web_search", {"subject_id": subject, "query": "leadership"}))
    result = await ask(quoin, "analyst", ident, "Go on", script)
    assert "web_search" in offered(script.requests[0])
    assert "x.batten.state_tool_not_offered" in results(result.messages)[0]
    assert offered(script.requests[1]) == {"propose_subject"}
    assert len(quoin.web.sent) == sent


async def test_a_subject_is_confirmed_once(quoin: Quoin) -> None:
    ident, subject = await confirmed(quoin, "Northgate")
    for target, other, code in (
        (await session(quoin), subject, "already_confirmed"),
        (ident, await propose(quoin), "session_has_a_subject"),
    ):
        again = await quoin.change(
            "analyst",
            "confirm_subject",
            session_id=target,
            subject_id=other,
            withheld_terms=[],
        )
        assert (again.status, again.code) == ("precondition_failed", code)
    shown = await quoin.call("analyst", "read_subject", subject_id=subject)
    assert shown.result["withheld_terms"] == ["Northgate"]


async def test_a_term_that_names_the_subject_is_refused(quoin: Quoin) -> None:
    ident, subject = await session(quoin), await propose(quoin)
    for terms in (["Example"], ["!?"], ["two\nlines"], "Northgate"):
        refused = await quoin.change(
            "analyst",
            "confirm_subject",
            session_id=ident,
            subject_id=subject,
            withheld_terms=terms,
        )
        assert refused.status == "invalid", (terms, refused)


async def test_another_person_reads_and_uses_none_of_it(quoin: Quoin) -> None:
    ident, subject = await confirmed(quoin)
    page = {"subject_id": subject, "track": "business_model", "url": ABOUT}
    kept = await quoin.change("analyst", "fetch_page", **page)
    source = kept.result["source_id"]
    progress = await quoin.call("lead", "research_progress", session_id=ident)
    assert progress.result == {"subject": None, "sources": [], "draft": None}
    for outcome in (
        await quoin.call("lead", "read_subject", subject_id=subject),
        await quoin.call("lead", "web_search", subject_id=subject, query="x"),
        await quoin.change("lead", "fetch_page", **page),
        await quoin.change("lead", "reopen_subject", subject_id=subject),
        await quoin.call("lead", "read_source", subject_id=subject, source_id=source),
    ):
        assert (outcome.status, outcome.code) == ("not_found", "not_found")


async def test_a_page_is_fetched_and_archived_once(quoin: Quoin) -> None:
    _ident, subject = await confirmed(quoin)
    page = {"subject_id": subject, "track": "business_model", "url": ABOUT}
    first = await quoin.change("analyst", "fetch_page", **page)
    sent = len(quoin.web.sent)
    second = await quoin.change("analyst", "fetch_page", **page)
    assert first.result == second.result
    assert len(quoin.web.sent) == sent


async def test_a_page_that_cannot_be_read_is_not_archived(quoin: Quoin) -> None:
    ident, subject = await confirmed(quoin)
    for url in (
        "https://closed-press.example/example-industries",
        "https://nowhere.example/",
    ):
        outcome = await quoin.change(
            "analyst", "fetch_page", subject_id=subject, track="leadership", url=url
        )
        assert (outcome.status, outcome.code) == ("not_found", "page_not_readable")
    progress = await quoin.call("analyst", "research_progress", session_id=ident)
    assert progress.result["sources"] == []


@pytest.mark.parametrize(
    "url",
    [
        "http://example-industries.example/about",
        "https://127.0.0.1/",
        "https://localhost/",
        f"https://name:word@{SITE}/",
        "https://example-industries.example:8443/",
        "https://example-industries.example/#part",
        "file:///etc/passwd",
    ],
)
async def test_an_address_that_is_not_a_public_page_is_refused(
    quoin: Quoin, url: str
) -> None:
    _ident, subject = await confirmed(quoin)
    sent = len(quoin.web.sent)
    outcome = await quoin.change(
        "analyst", "fetch_page", subject_id=subject, track="leadership", url=url
    )
    assert outcome.status == "invalid"
    assert len(quoin.web.sent) == sent


async def test_a_caller_cannot_supply_the_text_of_a_source(quoin: Quoin) -> None:
    _ident, subject = await confirmed(quoin)
    outcome = await quoin.change(
        "analyst",
        "fetch_page",
        subject_id=subject,
        track="leadership",
        url=ABOUT,
        title="Made up",
        text="Made up",
    )
    assert outcome.status == "invalid"


async def test_calls_out_carry_no_person_and_records_hold_no_query(
    quoin: Quoin,
) -> None:
    ident, subject = await confirmed(quoin, "Zeppelin")
    for query in ("marmalade leadership", "zeppelin"):
        script = Script(("web_search", {"subject_id": subject, "query": query}))
        await ask(quoin, "analyst", ident, "Go on", script)
    await quoin.change(
        "analyst",
        "fetch_page",
        subject_id=subject,
        track="business_model",
        url=ABOUT,
    )
    recorded = quoin.recorded()
    assert "withheld_term" in recorded
    for text in ("marmalade", "eppelin", "regional dealers", ABOUT):
        assert text not in recorded
    calls = [f for f in frames(quoin) if "public-web" in str(f["operation"])]
    assert calls
    for headers in quoin.web.headers:
        assert {name.lower() for name in headers} <= {"accept", "traceparent"}


async def test_a_key_proposes_one_subject(quoin: Quoin) -> None:
    key = uuid.uuid4().hex
    inputs = {"name": "Example Industries", "website": SITE, "kind": "private"}
    first = await quoin.call("analyst", "propose_subject", key, **inputs)
    second = await quoin.call("analyst", "propose_subject", key, **inputs)
    assert first.result == second.result
