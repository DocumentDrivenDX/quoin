"""The audit questions of FEAT-004 (AUD-04), each a read-only query of the durable audit record.

Run it with the step script's `script` key and `env` naming the question:
`{"script": "audit_queries.py", "env": {"AUDIT_QUERY": "refusals", "AUDIT_DAYS": "7"}}`.
`deploy/job/audit.py` stays the step 8.4 check; this file answers who, what and why.

What each question prints is in `docs/helix/05-deploy/audit-queries.md`. None prints a question
asked of the agent, a document's text or a model's answer: the record holds none of them. The
connection is a read-only transaction, so a query cannot change a row.

Settings, all in `env` and all text: AUDIT_QUERY (required), AUDIT_DAYS (look back this many days,
default 7, at most 366), AUDIT_LIMIT (most rows printed, default 200, at most 1000), AUDIT_ACTOR,
AUDIT_SESSION, AUDIT_ENGAGEMENT, AUDIT_DOCUMENT, AUDIT_WORKFLOW, AUDIT_REASON, and
AUDIT_APPLICATION_ACTORS (more names, separated by commas, that the application runs as)."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any, LiteralString, cast

import psycopg

TABLE = "batten_store.audit_events"
# What every question starts from: the frames of the window, minus the ones that only say a
# call began, and minus the host's own lookups, which every turn repeats.
WINDOW = (
    f"FROM {TABLE} WHERE at >= now() - make_interval(days => %(days)s) "
    "AND status <> 'started' AND operation NOT LIKE 'agent:authorization:%%' "
    "AND operation NOT LIKE 'locate\\_%%'"
)
ENGAGEMENT = "frame #>> '{attributes,engagement}'"
DOCUMENT = (
    "coalesce(frame #>> '{attributes,document}', CASE WHEN "
    "frame #>> '{attributes,resource_kind}' = 'document' THEN frame #>> '{attributes,resource_id}' END)"
)
WORKFLOW = "frame #>> '{attributes,workflow}'"
VERSION = "frame #>> '{attributes,workflow_version}'"
TOOL = "substring(status from 'tool=(\\S+)')"
RESULT = "substring(status from 'status=(\\S+)')"
# A refusal is a frame that says so: a tool refused in a turn, a call the host denied, a model call
# that was not allowed, or an authorization decision that was not `allowed`.
REFUSAL = (
    "(operation LIKE 'agent:refusal:%%' OR status = 'denied' "
    "OR (operation LIKE 'model:stream:%%' AND status NOT LIKE 'ok%%') "
    "OR (operation LIKE 'agent:authorization:%%' AND status LIKE '%%allowed=false%%'))"
)
REASON = (
    "coalesce(frame ->> 'code', "
    "substring(status from 'reason=(\\S+)'), split_part(status, ' ', 1))"
)
DEFAULT_APPLICATION_ACTORS = (
    "system",
    "watcher",
)  # startup, and the scheduled runs of watches


def cell(value: object) -> str:
    """One printed value: a time to the second, nothing as a dash, and a status cut short."""
    if value is None:
        return "-"
    if isinstance(value, datetime):
        return value.isoformat(timespec="seconds")
    if isinstance(value, date):
        return value.isoformat()
    return str(value)[:200]


def line(row: Sequence[object]) -> str:
    return " ".join(cell(value) for value in row)


def number(env: Mapping[str, str], name: str, default: int, most: int) -> int:
    text = env.get(name, "")
    if not text:
        return default
    if not text.isdigit() or not 1 <= int(text) <= most:
        sys.exit(f"{name} must be a whole number from 1 to {most}")
    return int(text)


def filters(env: Mapping[str, str]) -> tuple[str, dict[str, Any]]:
    """The optional narrowing, as SQL after the window and the values it names."""
    found: dict[str, Any] = {}
    sql = ""
    for key, name, column in (
        ("actor", "AUDIT_ACTOR", "actor"),
        ("session", "AUDIT_SESSION", "invocation"),
        ("engagement", "AUDIT_ENGAGEMENT", ENGAGEMENT),
        ("document", "AUDIT_DOCUMENT", DOCUMENT),
        ("workflow", "AUDIT_WORKFLOW", WORKFLOW),
        ("reason", "AUDIT_REASON", REASON),
    ):
        if env.get(name):
            sql += f" AND {column} = %({key})s"
            found[key] = env[name]
    return sql, found


def application_actors(env: Mapping[str, str]) -> list[str]:
    more = [name.strip() for name in env.get("AUDIT_APPLICATION_ACTORS", "").split(",")]
    return [*DEFAULT_APPLICATION_ACTORS, *(name for name in more if name)]


def require(env: Mapping[str, str], name: str) -> None:
    if not env.get(name):
        sys.exit(f"{name} is required for this question")


LAST = "ORDER BY seq DESC LIMIT %(limit)s"
TOOL_CALLS = "operation LIKE 'agent:tool_call:%%'"
# Each question: the setting it needs, and its lists. A list is a heading, then the query, in which
# {where} is the narrowing the settings ask for. What each question means is in the page.
QUESTIONS: dict[str, tuple[str | None, list[tuple[str, str]]]] = {
    # Who did what: one person's calls, tool calls and model calls, newest first.
    "person": (
        "AUDIT_ACTOR",
        [
            (
                "frames of the person",
                f"SELECT at, operation, status, {ENGAGEMENT}, {DOCUMENT} {WINDOW}{{where}} {LAST}",
            )
        ],
    ),
    # One session's record, oldest first. The host's own frames about a document carry no session.
    "session": (
        "AUDIT_SESSION",
        [
            (
                "frames of the session",
                f"SELECT at, operation, status, {ENGAGEMENT} {WINDOW}{{where}} "
                "ORDER BY seq LIMIT %(limit)s",
            )
        ],
    ),
    "engagement": (
        "AUDIT_ENGAGEMENT",
        [
            (
                "frames of the engagement",
                f"SELECT at, actor, operation, status, {DOCUMENT} {WINDOW}{{where}} {LAST}",
            )
        ],
    ),
    # Sessions, turns, tool calls and refusals of each version of each workflow.
    "workflow": (
        None,
        [
            (
                "workflow versions (workflow, version, sessions, turns, tool calls, refusals)",
                f"SELECT {WORKFLOW}, {VERSION}, "
                "count(DISTINCT invocation) FILTER (WHERE operation LIKE 'agent:session:%%'), "
                "count(*) FILTER (WHERE operation LIKE 'agent:turn:%%' "
                "AND status LIKE 'turn_started%%'), "
                f"count(*) FILTER (WHERE {TOOL_CALLS}), "
                "count(*) FILTER (WHERE operation LIKE 'agent:refusal:%%') "
                f"{WINDOW}{{where}} AND {WORKFLOW} IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2",
            )
        ],
    ),
    # A read is a `read_document` frame that succeeded. Its frame names the document and not its
    # engagement or session; a person who only listed or searched an engagement is in `engagement`.
    "documents": (
        None,
        [
            (
                "document reads (at, person, document, via)",
                f"SELECT at, actor, {DOCUMENT}, coalesce(frame ->> 'via', '-') "
                f"{WINDOW}{{where}} AND operation = 'read_document' AND status = 'succeeded' {LAST}",
            )
        ],
    ),
    "refusals": (
        None,
        [
            (
                "refusals by reason",
                f"SELECT {REASON}, count(*) {WINDOW}{{where}} AND {REFUSAL} "
                "GROUP BY 1 ORDER BY 2 DESC, 1",
            ),
            (
                "refusals, newest first (at, person, operation, reason, engagement, document, tool)",
                f"SELECT at, actor, operation, {REASON}, {ENGAGEMENT}, {DOCUMENT}, {TOOL} "
                f"{WINDOW}{{where}} AND {REFUSAL} {LAST}",
            ),
        ],
    ),
    # One frame for every tool call of a turn. It names the tool and its effect and says whether
    # the call went through; not what it was asked or what it gave.
    "tools": (
        None,
        [
            (
                "tool calls by tool and result",
                f"SELECT {TOOL}, {RESULT}, count(*) {WINDOW}{{where}} AND {TOOL_CALLS} "
                "GROUP BY 1, 2 ORDER BY 3 DESC, 1",
            ),
            (
                "tool calls, newest first (at, person, session, tool, effect, result, engagement)",
                f"SELECT at, actor, invocation, {TOOL}, substring(status from 'effect=(\\S+)'), "
                f"{RESULT}, {ENGAGEMENT} {WINDOW}{{where}} AND {TOOL_CALLS} {LAST}",
            ),
        ],
    ),
    # The names the application runs as, and no person's. A name that is not listed is a person,
    # or an identity the list does not know: the second list shows every name.
    "application": (
        None,
        [
            (
                "operations run as the application (name, operation, count, first, last)",
                f"SELECT actor, operation, count(*), min(at), max(at) {WINDOW} "
                "AND actor = ANY(%(application)s) GROUP BY 1, 2 ORDER BY 1, 2",
            ),
            (
                "every name in the window (name, frames, listed as the application)",
                f"SELECT actor, count(*), actor = ANY(%(application)s) {WINDOW} "
                "GROUP BY 1 ORDER BY 2 DESC, 1",
            ),
        ],
    ),
    # The record's size, for the retention figures: nothing removes a row, so these only grow.
    "size": (
        None,
        [
            (
                "audit table (rows, first, last, bytes with indexes)",
                f"SELECT count(*), min(at), max(at), pg_total_relation_size('{TABLE}') FROM {TABLE}",
            ),
            (
                "rows a day (day, rows, names)",
                f"SELECT at::date, count(*), count(DISTINCT actor) FROM {TABLE} "
                "WHERE at >= now() - make_interval(days => %(days)s) GROUP BY 1 ORDER BY 1 DESC",
            ),
        ],
    ),
}
NAMES = tuple(QUESTIONS)


def answer(db: psycopg.Connection[Any], name: str, env: Mapping[str, str]) -> list[str]:
    """The lines of one question's answer. It reads and changes nothing."""
    if name not in QUESTIONS:
        sys.exit("AUDIT_QUERY must be one of: " + ", ".join(NAMES))
    needs, lists = QUESTIONS[name]
    if needs is not None:
        require(env, needs)
    where, values = filters(env)
    values = {
        "days": number(env, "AUDIT_DAYS", 7, 366),
        "limit": number(env, "AUDIT_LIMIT", 200, 1000),
        "application": application_actors(env),
        **values,
    }
    out: list[str] = []
    for header, text in lists:
        # The text is this file's constants and the narrowing above: no setting's value is in it.
        query = cast(LiteralString, text.replace("{where}", where))
        found = db.execute(query, values).fetchall()
        out.append(f"{header}: {len(found)}")
        out.extend(line(row) for row in found)
    return out


def main() -> None:
    name = os.environ.get("AUDIT_QUERY", "")
    with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
        db.read_only = True
        print("\n".join(answer(db, name, os.environ)))


if __name__ == "__main__":
    main()
