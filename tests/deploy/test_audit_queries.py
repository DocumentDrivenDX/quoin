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
    "0.1.0a5"  # the batten release whose `postgres/audit.py` the statements below copy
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
        "tools",
        "application",
        "size",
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
    operations = [x.split()[1] for x in out[1:]]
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
    # The frame of a read names the document and not its engagement.
    assert not any(" read_document " in x for x in out)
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
    assert out[0] == "document reads (at, person, document, via): 1"
    assert out[1].split()[1:] == ["analyst", "doc-harbor-costs", "tether"]
    assert ask_record(quoin, "documents", AUDIT_DOCUMENT="doc-meadow-notes")[
        0
    ].endswith(": 0")


async def test_a_refusal_is_listed_with_its_reason(
    quoin: Quoin, record: dict[str, str]
) -> None:
    out = ask_record(quoin, "refusals")
    assert out[:2] == ["refusals by reason: 1", "not_entitled 2"]
    listed = [x.split()[1:] for x in out[3:]]
    assert sorted(x[0] for x in listed) == ["analyst", "reviewer"]
    assert [x[3:] for x in listed if x[0] == "reviewer"] == [
        [HARBOR, "doc-harbor-costs", "read_document"]
    ]
    assert ask_record(quoin, "refusals", AUDIT_REASON="excluded")[0].endswith(": 0")
    one = ask_record(
        quoin, "refusals", AUDIT_REASON="not_entitled", AUDIT_ACTOR="reviewer"
    )
    assert (
        one[-1].split()[1] == "reviewer" and len(one) == 4
    )  # both lists: a count and its row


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
            "AUDIT_ACTOR": "analyst",
            "AUDIT_SESSION": record["analyst"],
            "AUDIT_ENGAGEMENT": HARBOR,
        }
        if name in {"documents", "refusals", "tools", "workflow"}:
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
