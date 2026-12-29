"""The audit questions (`deploy/job/audit_queries.py`) on the audit table, in batten's local server.

The local host keeps its frames in a file. Here every frame of real turns, a refusal and a scheduled
run is appended to a table made as batten's migration makes it (the definition below is a copy: Quoin
may not import batten's stores, ADR-003), and then each question is asked of that table. Run locally only."""

from __future__ import annotations

import importlib.metadata
import importlib.util
import json
from collections.abc import AsyncGenerator
from pathlib import Path

import psycopg
import pytest
from conftest import Quoin
from psycopg import sql
from turns import Script, ask

from novirhyza_quoin import workflows
from novirhyza_quoin.host import run_watches
from novirhyza_quoin.seed import DOCUMENTS

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

SOURCE = Path(__file__).resolve().parents[2] / "deploy/job/audit_queries.py"
found = importlib.util.spec_from_file_location("audit_queries", SOURCE)
assert found is not None and found.loader is not None
queries = importlib.util.module_from_spec(found)
found.loader.exec_module(queries)

LOGIN = "audit_test_login"
RUNTIME = "batten_store_runtime"  # the role batten gives the rights of a schema
PINNED = (
    "0.1.0a7"  # the batten release whose `postgres/audit.py` the statements below copy
)
TABLE = (
    "CREATE TABLE batten_store.audit_events ("
    ' application text COLLATE "C" NOT NULL, seq bigint GENERATED ALWAYS AS IDENTITY,'
    " at timestamptz NOT NULL DEFAULT clock_timestamp(), actor text NOT NULL,"
    ' operation text NOT NULL, invocation text COLLATE "C" NOT NULL, status text NOT NULL,'
    " mutation boolean NOT NULL, frame jsonb NOT NULL, PRIMARY KEY (application, seq))"
)
INSERT = (
    "INSERT INTO batten_store.audit_events"
    " (application, actor, operation, invocation, status, mutation, frame)"
    " VALUES (%s, %s, %s, %s, %s, %s, %s::jsonb)"
)
SETUP = (
    "CREATE SCHEMA batten_store",
    f"CREATE ROLE {RUNTIME}",
    TABLE,
    "CREATE INDEX audit_events_call ON batten_store.audit_events (application, invocation)",
    "CREATE INDEX audit_events_time ON batten_store.audit_events (application, at)",
    "CREATE FUNCTION batten_store.store_refuse_change() RETURNS trigger LANGUAGE plpgsql AS"
    " $body$ BEGIN RAISE EXCEPTION 'store table is append-only'"
    " USING ERRCODE = 'restrict_violation'; END $body$",
    "CREATE TRIGGER audit_events_refuse_row BEFORE UPDATE OR DELETE ON batten_store.audit_events"
    " FOR EACH ROW EXECUTE FUNCTION batten_store.store_refuse_change()",
    "CREATE TRIGGER audit_events_refuse_truncate BEFORE TRUNCATE ON batten_store.audit_events"
    " FOR EACH STATEMENT EXECUTE FUNCTION batten_store.store_refuse_change()",
    f"GRANT USAGE ON SCHEMA batten_store TO {RUNTIME}",
    f"GRANT SELECT, INSERT ON batten_store.audit_events TO {RUNTIME}",
)
HARBOR, MEADOW = "eng-harbor", "eng-meadow"
QUESTION = "About eng-harbor: what does the cost summary say?"
EVERYTHING = {"AUDIT_DAYS": "30"}


async def session(quoin: Quoin, person: str, engagement: str) -> str:
    ident = await quoin.agents.start_session(
        quoin.person(person), workflows.AGENT_ID, {workflows.KIND: [engagement]}
    )
    held = await quoin.change(
        person, "hold_engagement", session_id=ident, engagement_id=engagement
    )
    assert held.status == "succeeded", held
    return ident


@pytest.fixture(scope="module")
async def record(quoin: Quoin) -> AsyncGenerator[dict[str, str]]:
    """Turns of three kinds, then every frame the host wrote, appended to the audit table."""
    seen: dict[str, str] = {}
    seen["analyst"] = await session(quoin, "analyst", HARBOR)
    await ask(quoin, "analyst", seen["analyst"], QUESTION)
    seen["reviewer"] = await session(quoin, "reviewer", HARBOR)
    refused = Script(("read_document", {"document_id": "doc-harbor-costs"}))
    await ask(quoin, "reviewer", seen["reviewer"], "Read it", refused)
    seen["elsewhere"] = await session(quoin, "analyst", HARBOR)
    other = Script(("read_document", {"document_id": "doc-meadow-notes"}))
    await ask(quoin, "analyst", seen["elsewhere"], "Read it", other)
    await run_watches(quoin.host, "daily")

    admin = quoin.local.tables.server.get_uri()
    with psycopg.connect(admin, autocommit=True) as db:
        db.execute(sql.SQL("CREATE ROLE {} LOGIN").format(sql.Identifier(LOGIN)))
        for statement in SETUP:
            db.execute(statement)
        db.execute(
            sql.SQL("GRANT {} TO {}").format(
                sql.Identifier(RUNTIME), sql.Identifier(LOGIN)
            )
        )
        lines = (quoin.local.settings.data / "audit.jsonl").read_text().splitlines()
        for text in lines:
            frame = json.loads(text)
            if frame["type"] == "audit":
                db.execute(
                    INSERT,
                    (
                        "quoin",
                        frame["actor"],
                        frame["operation"],
                        frame["invocation"],
                        frame["status"],
                        frame["mutation"],
                        json.dumps(frame, separators=(",", ":")),
                    ),
                )
    yield seen
    with psycopg.connect(admin, autocommit=True) as db:
        db.execute("DROP SCHEMA batten_store CASCADE")
        db.execute(sql.SQL("DROP OWNED BY {}").format(sql.Identifier(RUNTIME)))
        db.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(LOGIN)))
        db.execute(sql.SQL("DROP ROLE {}").format(sql.Identifier(RUNTIME)))


def ask_record(quoin: Quoin, query: str, **settings: str) -> list[str]:
    """One question, as the step script asks it: a read-only connection and the settings in `env`."""
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        db.read_only = True
        return queries.answer(
            db, query, {**EVERYTHING, "AUDIT_QUERY": query, **settings}
        )


def synthetic(
    actor: str,
    operation: str,
    status: str,
    invocation: str,
    *,
    minutes_ago: int = 60,
    mutation: bool = False,
    **attributes: str,
) -> tuple[str, dict[str, object]]:
    """A frame in the form batten writes, for a case that cannot be had from a local turn
    (a crash, a lost end row, a model outage). The statuses are the ones read in batten's code."""
    frame: dict[str, object] = {
        "type": "audit",
        "application": "quoin",
        "actor": actor,
        "operation": operation,
        "invocation": invocation,
        "status": status,
        "mutation": mutation,
    }
    if attributes:
        frame["attributes"] = attributes
    return f"{minutes_ago} minutes", frame


def ask_with(
    quoin: Quoin,
    frames: list[tuple[str, dict[str, object]]],
    query: str,
    **settings: str,
) -> list[str]:
    """One question, asked of the table with these frames added in a transaction that is then
    rolled back: the table keeps nothing of them."""
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        for age, frame in frames:
            db.execute(
                INSERT.replace("(application,", "(at, application,", 1).replace(
                    "VALUES (", "VALUES (now() - %s::interval, ", 1
                ),
                (
                    age,
                    "quoin",
                    frame["actor"],
                    frame["operation"],
                    frame["invocation"],
                    frame["status"],
                    frame["mutation"],
                    json.dumps(frame),
                ),
            )
        found = queries.answer(
            db, query, {**EVERYTHING, "AUDIT_QUERY": query, **settings}
        )
        db.rollback()
        return found


def squeezed(text: str) -> str:
    """Source text with every space and quote taken out, so that two spellings of one string match."""
    return "".join(c for c in text if c not in " \t\r\n\"'")


async def test_the_copied_statements_are_the_ones_in_batten() -> None:
    """The copy above is read against the text of the installed files, with no import of them."""
    files = {
        str(f): f
        for f in importlib.metadata.files("novirhyza-batten-local") or []
        if str(f).startswith("batten/postgres/")
    }
    distribution = importlib.metadata.distribution("novirhyza-batten-local")
    audit, migrate, model = (
        squeezed(
            distribution.locate_file(files[f"batten/postgres/{name}.py"]).read_text()
        )
        for name in ("audit", "_migrate", "_model")
    )
    for statement in (TABLE, SETUP[3], SETUP[4]):
        # batten writes `{schema}` where the copy writes the schema's name.
        assert squeezed(statement.replace("batten_store", "{schema}")) in audit, (
            statement
        )
    assert "append_only=(audit_events,)" in audit
    assert "APPEND_ONLY_PRIVILEGES=(SELECT,INSERT)" in model
    assert "returnf{schema}_runtime" in model
    for fragment in (
        "CREATEORREPLACEFUNCTION{}.store_refuse_change()RETURNStrigger",
        "RAISEEXCEPTIONstoretableisappend-only",
        "USINGERRCODE=restrict_violation",
        "CREATETRIGGER{}BEFOREUPDATEORDELETEON{}.{}FOREACHROWEXECUTEFUNCTION{}.store_refuse_change()",
        "CREATETRIGGER{}BEFORETRUNCATEON{}.{}FOREACHSTATEMENTEXECUTEFUNCTION{}.store_refuse_change()",
        "f{table}_refuse_row",
        "f{table}_refuse_truncate",
        "GRANTUSAGEONSCHEMA{}TO{}",
        "GRANT{}ONTABLE{}.{}TO{}",
    ):
        assert fragment in migrate, fragment
    # The runtime role holds nothing but the privileges named, and the copy grants the same two.
    assert f"GRANT SELECT, INSERT ON batten_store.audit_events TO {RUNTIME}" in SETUP


async def test_the_table_is_the_one_of_the_pinned_batten() -> None:
    """A new batten may change the table or its rights: read `postgres/audit.py` again, and the
    statements above, before moving this number."""
    assert importlib.metadata.version("novirhyza-batten-local") == PINNED


async def test_every_question_has_a_test() -> None:
    assert set(queries.NAMES) == {
        "person",
        "session",
        "engagement",
        "workflow",
        "documents",
        "refusals",
        "failures",
        "tools",
        "compare",
        "application",
        "size",
        "completeness",
        "retention",
    }


async def test_a_person_is_asked_for(quoin: Quoin, record: dict[str, str]) -> None:
    with pytest.raises(SystemExit, match="AUDIT_ACTOR is required"):
        ask_record(quoin, "person")
    out = ask_record(quoin, "person", AUDIT_ACTOR="reviewer")
    assert out[0].startswith("frames of the person: ")
    assert any(
        " agent:refusal:engagement-qa not_entitled tool=read_document" in x for x in out
    )
    assert not any(" analyst " in x for x in out)


async def test_a_session_reads_in_order_and_its_tools_are_named(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "session", AUDIT_SESSION=record["analyst"])
    ended = next(
        i for i, x in enumerate(out) if x.startswith("calls with no recorded end")
    )
    operations = [x.split()[1] for x in out[1:ended]]
    assert operations[0] == "agent:session:engagement-qa"
    assert operations[-1] == "agent:turn:engagement-qa"
    tools = [x for x in out if " agent:tool_call:" in x]
    assert [t.split("tool=")[1].split()[0] for t in tools] == [
        "list_documents",
        "read_document",
    ]
    assert not any(record["reviewer"] in x for x in out)


async def test_an_engagement_shows_who_and_what(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "engagement", AUDIT_ENGAGEMENT=HARBOR)
    assert any(" analyst list_documents succeeded " in x for x in out)
    assert any(" analyst agent:turn:engagement-qa " in x for x in out)
    # The frame of a read that succeeded names its engagement; the refused read left none.
    reads = [x for x in out if " read_document succeeded " in x]
    assert (
        len(reads) == 1
        and " analyst read_document succeeded doc-harbor-costs" in reads[0]
    )
    assert not any(MEADOW in x for x in out)


async def test_a_workflow_counts_its_sessions_by_version(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "workflow", AUDIT_WORKFLOW=workflows.AGENT_ID)
    assert out[1].split()[:2] == [workflows.AGENT_ID, workflows.VERSION]
    sessions, turns, tool_calls, refusals = (int(x) for x in out[1].split()[2:])
    assert (sessions, turns, tool_calls, refusals) == (3, 3, 4, 2)


async def test_documents_read_are_the_succeeded_reads(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "documents")
    assert out[0] == "document reads (at, person, document, engagement, via): 1"
    assert out[1].split()[1:] == ["analyst", "doc-harbor-costs", HARBOR, "tether"]
    assert ask_record(quoin, "documents", AUDIT_DOCUMENT="doc-meadow-notes")[
        0
    ].endswith(": 0")


async def test_a_refusal_is_listed_with_its_reason(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "refusals")
    assert out[:2] == ["refusals by reason: 1", "not_entitled 2"]
    apart = next(i for i, x in enumerate(out) if x.startswith("decisions not allowed"))
    assert out[apart].endswith(": 0") and apart == len(out) - 1
    listed = [x.split()[1:] for x in out[3:apart]]
    assert sorted(x[0] for x in listed) == ["analyst", "reviewer"]
    assert [x[3:] for x in listed if x[0] == "reviewer"] == [
        [HARBOR, "doc-harbor-costs", "read_document"]
    ]
    assert ask_record(quoin, "refusals", AUDIT_REASON="excluded")[0].endswith(": 0")
    one = ask_record(
        quoin, "refusals", AUDIT_REASON="not_entitled", AUDIT_ACTOR="reviewer"
    )
    # A count and its row, the list and its row, and the third list, empty.
    assert one[3].split()[1] == "reviewer" and len(one) == 5


async def test_an_outage_is_a_failure_and_a_denial_is_a_refusal(
    quoin: Quoin, record: dict[str, str]
) -> None:
    frames = [
        synthetic("analyst", "model:stream:assistant", "unavailable", "m1"),
        synthetic("analyst", "model:stream:assistant", "permission_denied", "m2"),
        # What a research run writes for every fetch and secret, in batten's form: not failures.
        synthetic("analyst", "egress:web", "GET 200 host=example.test", "e1"),
        synthetic("analyst", "egress:web", "GET started host=example.test", "e1"),
        synthetic("analyst", "secret:search", "resolved", "k1"),
        synthetic("analyst", "tables:batch:add_run", "ok", "b1"),
        synthetic(
            "analyst",
            "agent:authorization:engagement-qa",
            "authorization action=read_session allowed=false reason=policy_denied",
            "s1",
        ),
        synthetic(
            "analyst",
            "agent:authorization:engagement-qa",
            "authorization action=read_session allowed=true reason=allowed",
            "s1",
        ),
    ]
    refusals = ask_with(quoin, frames, "refusals")
    assert refusals[:3] == [
        "refusals by reason: 2",
        "not_entitled 2",
        "permission_denied 1",
    ]
    assert not any("unavailable" in x for x in refusals[:5])
    # The decision that was not allowed is listed apart, and the one that was allowed is not.
    apart = refusals.index(
        "decisions not allowed, not counted above (at, person, operation, status): 1"
    )
    assert "allowed=false" in refusals[apart + 1] and len(refusals) == apart + 2
    failures = ask_with(quoin, frames, "failures")
    assert failures[0] == "failures by operation, status and code: 1"
    assert failures[1] == "model:stream:assistant unavailable - 1"
    assert not any("egress" in x or "resolved" in x for x in failures)
    ended = [
        synthetic("analyst", "hold_engagement", "uncertain", "u1", mutation=True),
        synthetic("analyst", "hold_engagement", "cancelled", "u2"),
    ]
    named = ask_with(quoin, ended, "failures")
    assert named[:3] == [
        "failures by operation, status and code: 2",
        "hold_engagement cancelled - 1",
        "hold_engagement uncertain - 1",
    ]
    # A decision that was not allowed is in the person's frames, one that was allowed is not.
    person = ask_with(quoin, frames, "person", AUDIT_ACTOR="analyst")
    assert sum("allowed=false" in x for x in person) == 1
    assert not any("allowed=true" in x for x in person)


async def test_outbound_calls_and_secrets_are_refusals_failures_or_neither(
    quoin: Quoin, record: dict[str, str]
) -> None:
    """batten's capability rows, in its form: `egress:<connection>` with `<method> <outcome>`, and
    `secret:<purpose>` with `resolved` or an error code."""
    host = " host=example.test"

    def egress(status: str, call: str) -> tuple[str, dict[str, object]]:
        return synthetic("analyst", "egress:web", status + host, call)

    fine = [
        egress("GET 200", "f1"),
        egress("GET 302", "f2"),
        egress("GET started", "f3"),
        synthetic("analyst", "secret:search", "resolved", "f4"),
    ]
    refused = [
        egress("GET permission_denied", "r1"),
        egress("POST method_not_allowed", "r2"),
        egress("GET egress_refused", "r3"),
        synthetic("analyst", "secret:search", "permission_denied", "r4"),
    ]
    failed = [
        egress("GET egress_failed", "x1"),
        egress("GET egress_limit", "x2"),
        egress("GET rate_limited", "x3"),
        egress("GET cancelled", "x4"),
        egress("GET audit_unavailable", "x5"),
        egress("GET 404", "x6"),
        egress("GET 503", "x7"),
        egress("GET an_outcome_batten_may_add", "x8"),
        synthetic("analyst", "secret:search", "secret_unavailable", "x9"),
        synthetic("analyst", "secret:search", "a_code_batten_may_add", "x10"),
    ]
    both = ["refusals", "failures"]
    # What went well is in neither answer.
    for name in both:
        out = ask_with(quoin, fine, name)
        assert not any("example.test" in x or "resolved" in x for x in out)
    # A refusal is counted with its outcome as the reason, for an outbound call and for a secret.
    out = ask_with(quoin, refused, "refusals")
    assert out[:5] == [
        "refusals by reason: 4",
        "not_entitled 2",
        "permission_denied 2",
        "egress_refused 1",
        "method_not_allowed 1",
    ]
    listed = [x for x in out if " egress:web " in x or " secret:search " in x]
    assert len(listed) == 4 and not any(" GET " in x.split()[3] for x in listed)
    assert not any(
        " egress:web " in x or " secret:search " in x
        for x in ask_with(quoin, refused, "failures")
    )
    # A failure is everything else that is not started, a 2xx or 3xx code, or `resolved`, and an
    # outcome nobody here has seen lands there too.
    out = ask_with(quoin, failed, "failures")
    assert out[0] == "failures by operation, status and code: 10"
    shown = "\n".join(out)
    for word in (
        "egress_failed",
        "egress_limit",
        "rate_limited",
        "cancelled",
        "audit_unavailable",
        "GET 404",
        "GET 503",
        "an_outcome_batten_may_add",
        "secret_unavailable",
        "a_code_batten_may_add",
    ):
        assert word in shown, word
    assert not any(
        " egress:web " in x or " secret:search " in x
        for x in ask_with(quoin, failed, "refusals")
    )


async def test_a_call_with_no_end_is_shown_and_counted(
    quoin: Quoin, record: dict[str, str]
) -> None:
    frames = [
        synthetic(
            "analyst",
            "hold_engagement",
            "started",
            "c1",
            mutation=True,
            engagement=HARBOR,
        ),
        synthetic("reviewer", "list_engagements", "started", "c2"),
        synthetic("reviewer", "list_engagements", "started", "c3", minutes_ago=1),
        synthetic("lead", "list_engagements", "started", "c4"),
        synthetic("lead", "list_engagements", "succeeded", "c4"),
    ]
    heading = (
        "calls with no recorded end (at, person, operation, kind, engagement, document)"
    )
    person = ask_with(quoin, frames, "person", AUDIT_ACTOR="analyst")
    start = person.index(f"{heading}: 1")
    assert (
        "analyst hold_engagement a change: it may have been committed eng-harbor"
        in person[start + 1]
    )
    # The count is of all people: two calls began and never ended, and one began a minute ago.
    session = ask_with(quoin, frames, "session", AUDIT_SESSION=record["analyst"])
    assert (
        session[-2]
        == "calls with no recorded end, all people and engagements in the window: 1"
    )
    assert session[-1] == "2"
    engagement = ask_with(quoin, frames, "engagement", AUDIT_ENGAGEMENT=HARBOR)
    assert f"{heading}: 1" in engagement
    failures = ask_with(quoin, frames, "failures")
    assert f"{heading}: 2" in failures
    assert not any(" lead " in x for x in failures[failures.index(f"{heading}: 2") :])


async def test_an_unfinished_scheduled_run_is_not_ended_by_its_capability_rows(
    quoin: Quoin, record: dict[str, str]
) -> None:
    """In a scheduled run the scope's id is the run key, which is the operation's invocation: its
    outbound-call and secret rows share it. They are not the operation's end."""
    frames = [
        synthetic("watcher", "run-watch", "started", "run-1", mutation=True),
        synthetic("watcher", "secret:search", "resolved", "run-1"),
        synthetic("watcher", "egress:web", "GET started host=example.test", "run-1"),
        synthetic("watcher", "egress:web", "GET 200 host=example.test", "run-1"),
        synthetic("watcher", "tables:batch:add_run", "started", "run-1"),
        synthetic("watcher", "tables:batch:add_run", "ok", "run-1"),
    ]
    found = ask_with(quoin, frames, "failures")
    heading = (
        "calls with no recorded end (at, person, operation, kind, engagement, document)"
    )
    start = found.index(f"{heading}: 1")
    assert (
        " watcher run-watch a change: it may have been committed " in found[start + 1]
    )
    # The same run, ended, is not listed.
    ended = [
        *frames,
        synthetic("watcher", "run-watch", "succeeded", "run-1", mutation=True),
    ]
    assert f"{heading}: 0" in ask_with(quoin, ended, "failures")


async def test_what_can_be_compared_from_the_table_alone(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "compare")
    # Real turns: every model call pairs with its host row, one by one, and nothing differs.
    assert [x for x in out if not x.endswith(": 0")] == []
    frames = [
        # A tool call the agent says went through, and the host has no row for.
        synthetic(
            "analyst",
            "agent:tool_call:engagement-qa",
            "tool_call status=ok effect=read_only tool=read_document",
            "lost-1",
        ),
        synthetic(
            "analyst",
            "agent:turn:engagement-qa",
            "turn_started source_turn_id=t1",
            "lost-2",
        ),
        # A model call the agent counts, with no host row; and one the host has no agent entry for.
        synthetic(
            "analyst",
            "agent:model_call:engagement-qa",
            "model_call status=ok finish_reason=stop model_call_id=gone-1 usage_complete=true",
            "lost-3",
            minutes_ago=0,
        ),
        synthetic(
            "analyst",
            "model:stream:assistant",
            "ok in=1 out=1",
            "only-host",
            minutes_ago=0,
        ),
    ]
    found = ask_with(quoin, frames, "compare")
    assert found[0].endswith(": 1") and found[1].split()[:2] == ["lost-2", "analyst"]
    assert found[2].endswith(": 1") and found[3].split()[1:] == ["analyst", "3", "2"]
    assert found[4].endswith(": 1") and found[5].split()[1:] == [
        "analyst",
        "lost-3",
        "gone-1",
    ]
    assert found[6].endswith(": 1") and found[7].split()[1:] == [
        "analyst",
        "model:stream:assistant",
        "only-host",
        "person",
    ]


async def test_a_model_row_with_no_agent_entry_says_who_made_the_call(
    quoin: Quoin, record: dict[str, str]
) -> None:
    """The screening of a scheduled run has no agent entry by design. Nothing is left out: each row
    is labelled, so a call made as a person without an entry is not mistaken for it."""
    frames = [
        synthetic(
            "watcher",
            "model:stream:screening",
            "ok in=1 out=1",
            "by-app",
            minutes_ago=0,
        ),
        synthetic(
            "analyst",
            "model:stream:assistant",
            "ok in=1 out=1",
            "by-person",
            minutes_ago=0,
        ),
    ]
    found = ask_with(quoin, frames, "compare")
    rows = {x.split()[3]: x.split()[-1] for x in found if "model:stream" in x}
    assert rows == {"by-app": "application", "by-person": "person"}
    named = ask_with(quoin, frames, "compare", AUDIT_APPLICATION_ACTORS="analyst")
    assert {x.split()[3]: x.split()[-1] for x in named if "model:stream" in x} == {
        "by-app": "application",
        "by-person": "application",
    }


async def test_the_completeness_check_lists_each_lead_and_says_none_when_clean(
    quoin: Quoin, record: dict[str, str]
) -> None:
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        clean = queries.run(
            db, "completeness", {**EVERYTHING, "AUDIT_QUERY": "completeness"}
        )
    assert clean[1] == 0
    assert clean[0][-1].startswith("leads: 0 in the window of 30 days, which reaches")
    frames = [
        synthetic("analyst", "list_engagements", "started", "c1"),
        synthetic("analyst", "list_engagements", "started", "c1b"),
        synthetic(
            "analyst",
            "agent:turn:engagement-qa",
            "turn_started source_turn_id=t1",
            "lost-2",
        ),
        synthetic(
            "analyst",
            "agent:model_call:engagement-qa",
            "model_call status=ok finish_reason=stop model_call_id=gone-1 usage_complete=true",
            "lost-3",
            minutes_ago=0,
        ),
        synthetic(
            "analyst",
            "model:stream:assistant",
            "ok in=1 out=1",
            "by-person",
            minutes_ago=0,
        ),
        # The application's own model call has no agent entry by design: not a lead.
        synthetic(
            "watcher",
            "model:stream:screening",
            "ok in=1 out=1",
            "by-app",
            minutes_ago=0,
        ),
    ]
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        for age, frame in frames:
            db.execute(
                INSERT.replace("(application,", "(at, application,", 1).replace(
                    "VALUES (", "VALUES (now() - %s::interval, ", 1
                ),
                (
                    age,
                    "quoin",
                    frame["actor"],
                    frame["operation"],
                    frame["invocation"],
                    frame["status"],
                    frame["mutation"],
                    json.dumps(frame),
                ),
            )
        out, leads = queries.run(db, "completeness", {"AUDIT_QUERY": "completeness"})
        # A cut list still counts every lead and says it was cut.
        cut, _ = queries.run(
            db, "completeness", {"AUDIT_QUERY": "completeness", "AUDIT_LIMIT": "1"}
        )
        db.rollback()
    assert cut[-1] == "leads: 5, the newest of each list shown, cut by AUDIT_LIMIT"
    # a call with no end, a turn that never ended, a tool-count difference (the agent's tool
    # call is not here, so none), a model call the host lacks, and one the agent lacks, as a person
    assert leads == 1 and out[-1] == "leads: 5"
    text = "\n".join(out)
    assert "by-person" in text and "by-app" not in text and "gone-1" in text


async def test_completeness_never_says_complete_when_it_could_not_look_at_everything(
    quoin: Quoin, record: dict[str, str]
) -> None:
    with pytest.raises(SystemExit, match="looks at the whole table"):
        ask_record(quoin, "completeness", AUDIT_ACTOR="analyst")
    with pytest.raises(SystemExit, match="looks at the whole table"):
        ask_record(quoin, "completeness", AUDIT_ENGAGEMENT=HARBOR)
    # A person's name given as one the application runs as would exempt their model calls.
    with pytest.raises(SystemExit, match="AUDIT_APPLICATION_ACTORS"):
        ask_record(quoin, "completeness", AUDIT_APPLICATION_ACTORS="analyst")
    # A row 10 days old, and a window of one day: the first row is out of reach.
    old = [
        (
            f"{10 * 24 * 60} minutes",
            synthetic("x", "list_engagements", "succeeded", "o")[1],
        )
    ]
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        db.execute(
            INSERT.replace("(application,", "(at, application,", 1).replace(
                "VALUES (", "VALUES (now() - %s::interval, ", 1
            ),
            (
                old[0][0],
                "quoin",
                "x",
                "list_engagements",
                "o",
                "succeeded",
                False,
                "{}",
            ),
        )
        short, code = queries.run(
            db, "completeness", {"AUDIT_QUERY": "completeness", "AUDIT_DAYS": "1"}
        )
        whole, whole_code = queries.run(
            db, "completeness", {"AUDIT_QUERY": "completeness"}
        )
        db.rollback()
    assert code == queries.NOT_CHECKED
    assert short[-2] == "leads: 0 in the window"
    assert short[-1].startswith("not checked: the window of 1 days begins after")
    assert whole_code == queries.COMPLETE and "no gap" not in whole[-1]


async def test_the_completeness_step_fails_when_there_is_a_lead(
    quoin: Quoin, record: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    url = quoin.local.tables.server.get_uri()
    monkeypatch.setenv("BATTEN_PROVISION_DATABASE_URL", url)
    monkeypatch.setenv("AUDIT_QUERY", "completeness")
    monkeypatch.setenv("AUDIT_DAYS", "30")
    queries.main()  # a clean record returns
    monkeypatch.setenv("AUDIT_DAYS", "1")
    monkeypatch.setenv("AUDIT_QUERY", "retention")
    monkeypatch.setenv("AUDIT_RETENTION_DAYS", "36500")
    queries.main()  # the retention question exits 0 whatever it counts
    monkeypatch.setenv("AUDIT_QUERY", "completeness")
    monkeypatch.setenv("AUDIT_DAYS", "30")
    with psycopg.connect(url) as db:
        db.execute(
            "INSERT INTO batten_store.audit_events "
            "(at, application, actor, operation, invocation, status, mutation, frame) "
            "VALUES (now() - interval '1 hour', 'quoin', 'analyst', 'list_engagements', "
            "'lead-1', 'started', false, '{}')"
        )
        db.commit()
    try:
        with pytest.raises(SystemExit) as stopped:
            queries.main()
        assert stopped.value.code == 1
    finally:
        # the table refuses UPDATE and DELETE: the lead is closed by its end row
        with psycopg.connect(url) as db:
            db.execute(
                "INSERT INTO batten_store.audit_events "
                "(at, application, actor, operation, invocation, status, mutation, frame) "
                "VALUES (now() - interval '59 minutes', 'quoin', 'analyst', 'list_engagements', "
                "'lead-1', 'succeeded', false, '{}')"
            )
            db.commit()


async def test_the_retention_question_counts_what_a_period_would_reach(
    quoin: Quoin, record: dict[str, str]
) -> None:
    with pytest.raises(SystemExit, match="AUDIT_RETENTION_DAYS is required"):
        ask_record(quoin, "retention")
    with pytest.raises(SystemExit, match="AUDIT_RETENTION_DAYS must be"):
        ask_record(quoin, "retention", AUDIT_RETENTION_DAYS="0")
    total = int(ask_record(quoin, "size")[1].split()[0])
    # Everything is younger than a year: nothing is reached, everything is kept.
    year = ask_record(quoin, "retention", AUDIT_RETENTION_DAYS="365")
    assert year[0].endswith(": 1") and year[1].split()[0] == "0"
    assert year[2].endswith(": 1") and year[3].split()[0] == str(total)
    frames = [
        synthetic("analyst", "list_engagements", "succeeded", "old-1", minutes_ago=0)
    ]
    old = ask_with(
        quoin,
        [(f"{400 * 24 * 60} minutes", frames[0][1])],
        "retention",
        AUDIT_RETENTION_DAYS="365",
    )
    assert old[1].split()[0] == "1"
    assert old[-1].endswith(" 1") and old[-2].endswith(": 1")


async def test_a_cut_list_says_how_long_it_is(
    quoin: Quoin, record: dict[str, str]
) -> None:
    full = ask_record(quoin, "person", AUDIT_ACTOR="analyst")
    total = int(full[0].split(": ")[1])
    assert total > 3
    cut = ask_record(quoin, "person", AUDIT_ACTOR="analyst", AUDIT_LIMIT="3")
    assert cut[0] == f"frames of the person: 3 shown of {total}, cut by AUDIT_LIMIT"


async def test_the_tools_a_session_used(quoin: Quoin, record: dict[str, str]) -> None:
    out = ask_record(quoin, "tools", AUDIT_SESSION=record["analyst"])
    assert out[0] == "tool calls by tool and result: 2"
    assert sorted(out[1:3]) == ["list_documents ok 1", "read_document ok 1"]
    assert all(" read_only ok " in x for x in out[4:])
    denied = ask_record(quoin, "tools", AUDIT_SESSION=record["reviewer"])
    assert denied[1] == "read_document denied 1"


async def test_the_application_is_told_from_the_people(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "application")
    ran = [x for x in out if x.startswith(("watcher ", "system "))]
    assert any(x.startswith("watcher start-daily-watches ") for x in ran)
    assert any(x.startswith("system startup ") for x in ran)
    assert not any(
        x.startswith(("analyst ", "reviewer "))
        for x in out[: out.index(next(y for y in out if y.startswith("every name")))]
    )
    names = {
        x.split()[0]: x.split()[-1]
        for x in out[
            out.index(next(y for y in out if y.startswith("every name"))) + 1 :
        ]
    }
    assert names["watcher"] == "True" and names["analyst"] == "False"
    more = ask_record(quoin, "application", AUDIT_APPLICATION_ACTORS="analyst")
    assert any(x.startswith("analyst ") for x in more)


async def test_the_size_counts_every_row(quoin: Quoin, record: dict[str, str]) -> None:
    out = ask_record(quoin, "size")
    count = int(out[1].split()[0])
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        assert db.execute(
            "SELECT count(*) FROM batten_store.audit_events"
        ).fetchone() == (count,)
    assert out[2 + 0].startswith("rows a day") or any(
        x.startswith("rows a day") for x in out
    )


async def test_a_question_that_names_nothing_stops(
    quoin: Quoin, record: dict[str, str]
) -> None:
    with pytest.raises(SystemExit, match="AUDIT_QUERY must be one of"):
        ask_record(quoin, "nothing")
    with pytest.raises(SystemExit, match="AUDIT_LIMIT must be"):
        ask_record(quoin, "size", AUDIT_LIMIT="5000")


async def test_no_question_prints_a_question_a_document_or_an_answer(
    quoin: Quoin, record: dict[str, str]
) -> None:
    everything: list[str] = []
    for name in queries.NAMES:
        settings: dict[str, str] = {
            "AUDIT_RETENTION_DAYS": "1",
            "AUDIT_ACTOR": "analyst",
            "AUDIT_SESSION": record["analyst"],
            "AUDIT_ENGAGEMENT": HARBOR,
        }
        if name in {
            "documents",
            "refusals",
            "failures",
            "tools",
            "compare",
            "completeness",
            "workflow",
        }:
            settings = {}
        everything += ask_record(quoin, name, **settings)
    text = "\n".join(everything)
    assert len(everything) > 20
    assert QUESTION not in text and "nine percent" not in text
    for document in DOCUMENTS:
        assert document.marker not in text
        assert document.body.split(" MARKER")[0] not in text


async def test_a_question_cannot_change_a_row(
    quoin: Quoin, record: dict[str, str]
) -> None:
    with psycopg.connect(quoin.local.tables.server.get_uri()) as db:
        db.read_only = True
        with pytest.raises(psycopg.errors.ReadOnlySqlTransaction):
            db.execute("DELETE FROM batten_store.audit_events")


async def test_nothing_changes_or_removes_a_row_but_the_owner_dropping_the_table(
    quoin: Quoin, record: dict[str, str]
) -> None:
    """The retention fact: the table refuses an update, a delete and a truncate, even to the
    role that owns it. What it does not stop is the owner's DDL, which no trigger can."""
    admin = quoin.local.tables.server.get_uri()
    for statement in (
        "UPDATE batten_store.audit_events SET status = 'x'",
        "DELETE FROM batten_store.audit_events",
        "TRUNCATE batten_store.audit_events",
    ):
        with (
            psycopg.connect(admin) as db,
            pytest.raises(psycopg.errors.RestrictViolation, match="append-only"),
        ):
            db.execute(statement)
    with psycopg.connect(quoin.local.tables.conninfo(LOGIN)) as db:
        # The login holds the schema's runtime role, as the host does when it serves.
        db.execute(sql.SQL("SET ROLE {}").format(sql.Identifier(RUNTIME)))
        held = db.execute(
            "SELECT has_table_privilege(%s, 'batten_store.audit_events', p) "
            "FROM unnest(ARRAY['SELECT','INSERT','UPDATE','DELETE','TRUNCATE']) AS p",
            (RUNTIME,),
        ).fetchall()
        assert [row[0] for row in held] == [True, True, False, False, False]
        with pytest.raises(psycopg.errors.InsufficientPrivilege):
            db.execute("DELETE FROM batten_store.audit_events")
