"""The engagement-qa workflow on the local host: Tether's turns over Quoin's row rules."""

from __future__ import annotations

import asyncio
import uuid
from typing import TYPE_CHECKING, Any

import pytest
from batten.capabilities import ModelBindingConfig
from batten.entitlements import EntitlementRow
from batten.model import AliasBinding, Budget
from batten.tether import TetherBackend, parse_cases, run_cases
from httpx2 import ASGITransport, AsyncClient
from tether.client import ExecutionDenied, UnknownSession
from turns import Script, ask, frames, model_calls, offered, results

from novirhyza_quoin import workflows
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.seed import DOCUMENTS

if TYPE_CHECKING:
    from conftest import Quoin

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

HARBOR, MEADOW = "eng-harbor", "eng-meadow"


async def session(quoin: Quoin, person: str, engagement: str | None = None) -> str:
    """As the page's route starts it, or as any client may, about nothing."""
    if engagement is None:
        client = quoin.agents.client(quoin.person(person))
        return (await client.create(spec=workflows.AGENT_ID)).id
    ident = await quoin.agents.start_session(
        quoin.person(person), workflows.AGENT_ID, {workflows.KIND: [engagement]}
    )
    held = await quoin.change(
        person, "hold_engagement", session_id=ident, engagement_id=engagement
    )
    assert held.status == "succeeded", held
    return ident


async def test_the_evaluation_cases_pass(quoin: Quoin) -> None:
    quoin.switch.model = DemoModel()
    found = await run_cases(
        quoin.agents,
        quoin.port,
        parse_cases(workflows.cases(workflows.EVALS)),
        actor=quoin.person("lead"),
    )
    assert {r.case: (r.outcome, r.failures) for r in found} == {
        "lists-engagements": ("passed", ()),
        "no-document-before-choosing": ("passed", ()),
        "live-asks-to-choose": ("skipped", ("needs a live model",)),
    }


async def test_a_document_tool_waits_for_an_engagement(quoin: Quoin) -> None:
    """Tether refuses an answer that names a tool it was not offered, so nothing is invoked."""
    ident = await session(quoin, "analyst")
    reading = ("read_document", {"document_id": "doc-harbor-plan"})
    mark = len(frames(quoin))
    script = Script(reading)
    result = await ask(quoin, "analyst", ident, "Read it", script)
    assert (result.stop_reason, result.reason) == (
        "model_unavailable",
        "invalid_response",
    )
    assert offered(script.requests[0]) == {"list_engagements"}
    assert not any(f["operation"] == "read_document" for f in frames(quoin)[mark:])

    # A record that the browser adds does not change what the host started.
    await quoin.change(
        "analyst", "hold_engagement", session_id=ident, engagement_id=HARBOR
    )
    script = Script(reading)
    await ask(quoin, "analyst", ident, "Read it", script)
    assert offered(script.requests[0]) == {"list_engagements"}

    ident = await session(quoin, "analyst", HARBOR)
    script = Script(reading)
    result = await ask(quoin, "analyst", ident, "Read it", script)
    assert "week twelve" in results(result.messages)[0]
    assert "read_document" in offered(script.requests[0])
    assert any(f["operation"] == "read_document" for f in frames(quoin)[mark:])


async def test_a_session_cannot_reach_another_engagement(quoin: Quoin) -> None:
    """The lead reads both engagements. Each session reaches its own only (MAT-07)."""
    ident = await session(quoin, "lead", HARBOR)
    for tool, inputs in (
        ("read_document", {"document_id": "doc-meadow-notes"}),
        ("list_documents", {"engagement_id": MEADOW}),
        ("search_documents", {"engagement_id": MEADOW, "text": "shoppers"}),
    ):
        script = Script((tool, inputs))
        mark = len(frames(quoin))
        result = await ask(quoin, "lead", ident, "Read it", script)
        assert "denied" in results(result.messages)[0]
        assert "list_engagements" not in offered(script.requests[0])
        found = frames(quoin)[mark:]
        assert not any(f["operation"] == tool for f in found)
        assert any(str(f["status"]).startswith("outside_scope") for f in found)
    for engagement, document in (
        (HARBOR, "doc-harbor-plan"),
        (MEADOW, "doc-meadow-notes"),
    ):
        ident = await session(quoin, "lead", engagement)
        script = Script(("read_document", {"document_id": document}))
        result = await ask(quoin, "lead", ident, "Read it", script)
        assert f'"engagement_id":"{engagement}"' in results(result.messages)[0].replace(
            " ", ""
        )


async def test_an_answer_cites_the_document_it_read(quoin: Quoin) -> None:
    ident = await session(quoin, "analyst", HARBOR)
    result = await ask(
        quoin, "analyst", ident, f"About {HARBOR}: what does the cost summary say?"
    )
    assert result.stop_reason == "final"
    reply = result.messages[-1].content
    assert reply.endswith("[doc-harbor-costs].") and "nine percent" in reply


async def test_the_agent_searches_for_a_word(quoin: Quoin) -> None:
    question = f"About {HARBOR}: which documents mention overtime?"
    ident = await session(quoin, "analyst", HARBOR)
    result = await ask(quoin, "analyst", ident, question)
    called = [c.name for m in result.messages for c in m.tool_calls]
    assert called == ["search_documents", "read_document"]
    assert result.messages[-1].content.endswith("[doc-harbor-costs].")
    ident = await session(quoin, "reviewer", HARBOR)
    result = await ask(quoin, "reviewer", ident, question)
    assert result.messages[-1].content == "I found no document you can read."


@pytest.mark.parametrize(
    ("person", "document"),
    [("reviewer", "doc-harbor-costs"), ("analyst", "doc-meadow-notes")],
)
async def test_an_excluded_person_gets_no_document_text(
    quoin: Quoin, person: str, document: str
) -> None:
    ident = await session(quoin, person, HARBOR)
    script = Script(("read_document", {"document_id": document}))
    result = await ask(quoin, person, ident, "Read it", script)
    assert results(result.messages) == ["x.batten.denied"]
    result = await ask(quoin, person, ident, f"About {HARBOR}: what is in {document}?")
    assert result.messages[-1].content.startswith("I could not open that.")


async def test_another_person_cannot_open_the_session(quoin: Quoin) -> None:
    ident = await session(quoin, "lead", HARBOR)
    with pytest.raises(UnknownSession):
        await quoin.agents.client(quoin.person("analyst")).get(ident)


async def test_the_step_limit_stops_a_loop(quoin: Quoin) -> None:
    ident = await session(quoin, "analyst", HARBOR)
    script = Script(("list_documents", {"engagement_id": HARBOR}), loop=True)
    result = await ask(quoin, "analyst", ident, "Go on", script)
    assert result.stop_reason == "step_limit"
    assert len(script.requests) == workflows.AGENT["max_steps"]


async def test_a_session_stops_when_its_engagement_is_withdrawn(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A new turn asks again whether the person may still read the session's engagement. Only a
    turn that is already running may reuse an allowed answer, for less than one second."""
    ident = await session(quoin, "lead", HARBOR)
    tables, reading = quoin.local.tables, ("read_document", {"document_id": "doc-x"})
    stored = tables.entitlement_rows

    async def withdrawn(*args: Any) -> list[EntitlementRow]:
        who = quoin.local.person_id("lead")  # a person row names the permanent id
        assert who is not None
        deny = ("person", who, "read", "engagement", HARBOR, "deny")
        return [*await stored(*args), EntitlementRow(*deny)]

    async def broken(*_args: Any) -> list[EntitlementRow]:
        raise RuntimeError("the rows cannot be read")

    for rows, recorded in (
        (withdrawn, "excluded"),
        (broken, "entitlement_unavailable"),
    ):
        monkeypatch.setattr(tables, "entitlement_rows", rows)
        script, mark = Script(reading), len(frames(quoin))
        with pytest.raises(ExecutionDenied):
            await ask(quoin, "lead", ident, "Read it", script)
        assert script.requests == []
        async with asyncio.timeout(10):  # batten writes these records in the background
            while not any(
                str(f["status"]).startswith(recorded) for f in frames(quoin)[mark:]
            ):
                await asyncio.sleep(0.05)


async def test_nobody_starts_a_session_about_what_they_may_not_read(
    quoin: Quoin,
) -> None:
    for person, engagement in (("analyst", MEADOW), ("guest", HARBOR), ("lead", "no")):
        with pytest.raises(ExecutionDenied, match="policy_denied"):
            await session(quoin, person, engagement)


async def test_a_caller_alias_without_a_credential_is_refused(
    quoin: Quoin, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A model called as the person needs that person's credential; a local session has none."""
    models = quoin.local.application.models
    assert isinstance(models, ModelBindingConfig)
    script = Script(("list_engagements", {}))
    caller = AliasBinding("caller", TetherBackend(script), Budget(10**6), "caller")
    monkeypatch.setitem(models.aliases, workflows.ALIAS, caller)
    ident = await session(quoin, "lead", HARBOR)
    mark = len(frames(quoin))
    result = await ask(quoin, "lead", ident, "Which engagements?")
    assert (result.stop_reason, result.reason) == ("model_denied", "permission_denied")
    assert script.requests == []
    assert model_calls(quoin, mark)[-1]["status"] == "permission_denied"


async def test_model_calls_name_the_engagement_and_workflow(quoin: Quoin) -> None:
    mark = len(frames(quoin))
    ident = await session(quoin, "lead", MEADOW)
    await ask(quoin, "lead", ident, f"About {MEADOW}: what do the survey notes say?")
    calls = model_calls(quoin, mark)
    assert calls
    for frame in calls:
        assert frame["attributes"] == {
            "workflow": "engagement-qa",
            "workflow_version": workflows.VERSION,
            "engagement": MEADOW,
        }, frame


async def test_a_document_read_names_its_engagement(quoin: Quoin) -> None:
    """The call names only the document; the frame of a read that succeeded names the engagement
    its record belongs to."""
    mark = len(frames(quoin))
    ident = await session(quoin, "analyst", HARBOR)
    await ask(
        quoin, "analyst", ident, f"About {HARBOR}: what does the cost summary say?"
    )
    reads = [
        f
        for f in frames(quoin)[mark:]
        if f["operation"] == "read_document" and f["status"] == "succeeded"
    ]
    assert len(reads) == 1
    attributes = reads[0]["attributes"]
    assert isinstance(attributes, dict)
    assert attributes["document"] == "doc-harbor-costs"
    assert attributes["engagement"] == HARBOR
    # A refused read invokes nothing, so it leaves no frame of the operation: the refusal names it.
    mark = len(frames(quoin))
    ident = await session(quoin, "reviewer", HARBOR)
    script = Script(("read_document", {"document_id": "doc-harbor-costs"}))
    await ask(quoin, "reviewer", ident, "Read it", script)
    assert not [f for f in frames(quoin)[mark:] if f["operation"] == "read_document"]


async def test_no_document_text_is_recorded(quoin: Quoin) -> None:
    ident = await session(quoin, "analyst", HARBOR)
    await ask(
        quoin, "analyst", ident, f"About {HARBOR}: what does the review plan say?"
    )
    recorded = quoin.recorded()
    for document in DOCUMENTS:
        assert document.marker not in recorded
        assert document.body.split(" MARKER")[0] not in recorded


async def test_the_web_api_serves_only_the_signed_in_person(quoin: Quoin) -> None:
    origin = f"http://127.0.0.1:{quoin.local.settings.port}"
    sessions = "/apps/quoin/api/agent/sessions"
    async with AsyncClient(
        transport=ASGITransport(quoin.local.asgi()),
        base_url=origin,
        headers={"origin": origin},
    ) as web:
        assert (await web.get(sessions)).status_code == 401
        login = {"actor": "reviewer"}
        assert (await web.post("/apps/quoin/api/local-session", json=login)).is_success
        request = {"request_id": "r1", "spec": workflows.AGENT_ID}
        created = await web.post(sessions, json=request)
        assert created.status_code == 201, created.text
        as_lead = {"x-batten-actor": "lead"}
        refused = await web.get(sessions, headers=as_lead)
        assert refused.status_code == 409
        # The page's own route fixes the engagement, and gives a repeated request its session.
        path, ref = "/apps/quoin/api/engagement-sessions", str(uuid.uuid4())
        wanted = {"request_id": ref, "engagement_id": HARBOR}
        assert (await web.post(path, json=wanted, headers=as_lead)).status_code == 409
        first, again = [await web.post(path, json=wanted) for _ in range(2)]
        assert first.status_code == again.status_code == 201, first.text
        assert first.json() == again.json()
        for engagement, asked, status in (
            (MEADOW, str(uuid.uuid4()), 403),
            ("no", ref, 403),
            ("", ref, 400),
        ):
            wanted = {"request_id": asked, "engagement_id": engagement}
            refused = await web.post(path, json=wanted)
            assert refused.status_code == status, (engagement, refused.text)
        elsewhere = {"origin": "http://elsewhere.example"}
        refused = await web.post(sessions, json=request, headers=elsewhere)
        assert refused.status_code == 403
