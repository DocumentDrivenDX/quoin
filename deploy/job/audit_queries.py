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
AUDIT_APPLICATION_ACTORS (more names, separated by commas, that the application runs as), and
AUDIT_RETENTION_DAYS (the `retention` question only, and required: the age, in days, to count the rows beyond; no period is chosen here).
The `completeness` question takes none of the narrowing settings, defaults AUDIT_DAYS to 366, and
ends the step with exit status 1 when it lists a lead and 2 when it could not look at the whole table
(a window that does not reach the table's first row, an empty table), so a scheduled run of it fails
where an operator looks. A list longer than AUDIT_LIMIT says how many rows it holds in all."""

from __future__ import annotations

import os
import sys
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from typing import Any, LiteralString, cast

import psycopg

TABLE = "batten_store.audit_events"
GRACE_MINUTES = 5  # a call that began less than this long ago may still be running
BASE = f"FROM {TABLE} WHERE at >= now() - make_interval(days => %(days)s)"
# What most questions start from: the frames of the window that end something, minus the host's own
# lookups, which every turn repeats, and minus the authorization decisions that were allowed.
WINDOW = (
    f"{BASE} AND status <> 'started' "
    "AND NOT (operation LIKE 'agent:authorization:%%' AND status LIKE '%%allowed=true%%') "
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
# The reasons for which batten refuses a model call before it is sent.
MODEL_DENIALS = "('unknown_alias', 'permission_denied', 'budget_exhausted')"
# batten's capability rows: an outbound call is `egress:<connection>` with the status `<method> <outcome>`
# (the outcome is `started`, an HTTP code or a word), and a secret lookup is `secret:<purpose>` with the
# status `resolved` or an error code. They share the invocation of the operation that made them.
EGRESS = "operation LIKE 'egress:%%'"
SECRET = "operation LIKE 'secret:%%'"
OUTCOME = "split_part(status, ' ', 2)"
EGRESS_REFUSALS = "('permission_denied', 'method_not_allowed', 'egress_refused')"
# A refusal is a frame that says so: a tool refused in a turn, a call the host denied, a model call
# batten refused, an outbound call the host refused (not permitted, a method the connection does not
# allow, a redirect to another host) or a secret it refused. An authorization decision that was not
# allowed is not counted here: batten does not always write a refusal beside it, so it has its own list.
REFUSAL = (
    "(operation LIKE 'agent:refusal:%%' OR status = 'denied' "
    f"OR (operation LIKE 'model:stream:%%' AND status IN {MODEL_DENIALS}) "
    f"OR ({EGRESS} AND {OUTCOME} IN {EGRESS_REFUSALS}) "
    f"OR ({SECRET} AND status = 'permission_denied'))"
)
# A failure is a call that ended in a way that is neither success nor refusal: a model call that did
# not complete, an operation that ended `unavailable`, `uncertain`, `cancelled` or `invalid`, an outbound
# call that is not started, not a 2xx or 3xx code and not a refusal, or a secret that is not `resolved`
# and not a refusal. Whatever outcome a later batten adds to those two lands here and is shown.
FAILURE = (
    "((operation LIKE 'model:stream:%%' AND status <> 'started' AND status NOT LIKE 'ok%%' "
    f"AND status NOT IN {MODEL_DENIALS}) "
    f"OR (NOT ({EGRESS}) AND NOT ({SECRET}) AND operation NOT LIKE 'agent:%%' "
    "AND operation NOT LIKE 'model:stream:%%' "
    "AND status IN ('unavailable', 'uncertain', 'cancelled', 'invalid')) "
    f"OR ({EGRESS} AND {OUTCOME} <> 'started' AND {OUTCOME} !~ '^[23][0-9][0-9]$' "
    f"AND {OUTCOME} NOT IN {EGRESS_REFUSALS}) "
    f"OR ({SECRET} AND status <> 'resolved' AND status <> 'permission_denied'))"
)
REASON = (
    "CASE WHEN operation LIKE 'egress:%%' THEN split_part(status, ' ', 2) ELSE "
    "coalesce(frame ->> 'code', substring(status from 'reason=(\\S+)'), split_part(status, ' ', 1)) END"
)
DEFAULT_APPLICATION_ACTORS = (
    "system",
    "watcher",
)  # startup, and the scheduled runs of watches
# A call whose first row says it began and that has no other row. batten writes the first row before
# the call and the last after it; a call that crashed, or whose last row could not be written
# (a change may then have been committed), has only the first.
UNFINISHED = (
    f"FROM {TABLE} s WHERE at >= now() - make_interval(days => %(days)s) "
    f"AND at < now() - make_interval(mins => {GRACE_MINUTES}) AND status = 'started' "
    f"AND NOT EXISTS (SELECT 1 FROM {TABLE} e WHERE e.application = s.application "
    "AND e.invocation = s.invocation AND e.operation = s.operation AND e.status <> 'started')"
)
SHOWN = (
    "at, actor, operation, "
    "CASE WHEN mutation THEN 'a change: it may have been committed' ELSE 'a read' END, "
    f"{ENGAGEMENT}, {DOCUMENT}"
)
UNFINISHED_HEADER = (
    "calls with no recorded end (at, person, operation, kind, engagement, document)"
)
UNFINISHED_ALL = (
    "calls with no recorded end, all people and engagements in the window",
    f"SELECT count(*) {UNFINISHED}",
)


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


LIMIT = " LIMIT %(limit)s"
LAST = "ORDER BY seq DESC" + LIMIT
TOOL_CALLS = "operation LIKE 'agent:tool_call:%%'"
TURN_STARTS = "operation LIKE 'agent:turn:%%' AND status LIKE 'turn_started%%'"
TURN_ENDS = "operation LIKE 'agent:turn:%%' AND status LIKE 'turn_ended%%'"
TOOLS_AGENT = f"{TOOL_CALLS} AND status LIKE '%%status=ok%%'"
TOOLS_HOST = "frame ->> 'via' = 'tether' AND status = 'succeeded' AND operation NOT LIKE 'locate\\_%%'"
MODEL_CALL_ID = "substring(status from 'model_call_id=(\\S+)')"
MODELS_AGENT = "operation LIKE 'agent:model_call:%%' AND status LIKE '%%status=ok%%'"
MODELS_HOST = "operation LIKE 'model:stream:%%' AND status LIKE 'ok%%'"
UNFINISHED_LIST = (
    UNFINISHED_HEADER,
    f"SELECT {SHOWN} {UNFINISHED}{{where}} {LAST}",
)
TURNS_DIFFER = (
    "sessions whose turn starts and ends differ (session, person, starts, ends)",
    f"SELECT invocation, actor, count(*) FILTER (WHERE {TURN_STARTS}), "
    f"count(*) FILTER (WHERE {TURN_ENDS}) {BASE}{{where}} AND operation LIKE 'agent:turn:%%' "
    f"GROUP BY 1, 2 HAVING count(*) FILTER (WHERE {TURN_STARTS}) "
    f"<> count(*) FILTER (WHERE {TURN_ENDS}) "
    f"AND min(at) < now() - make_interval(mins => {GRACE_MINUTES}) ORDER BY max(seq) DESC",
)
TOOLS_DIFFER = (
    "person and day where the agent's and the host's tool call counts differ "
    "(day, person, tool calls of the agent, of the host)",
    f"SELECT at::date, actor, count(*) FILTER (WHERE {TOOLS_AGENT}), "
    f"count(*) FILTER (WHERE {TOOLS_HOST}) {BASE}{{where}} GROUP BY 1, 2 "
    f"HAVING count(*) FILTER (WHERE {TOOLS_AGENT}) <> count(*) FILTER (WHERE {TOOLS_HOST}) "
    "ORDER BY 1 DESC, 2",
)
AGENT_MODEL_NO_HOST = (
    "model calls the agent says went through and the host has no row for "
    "(at, person, session, model call)",
    f"SELECT at, actor, invocation, {MODEL_CALL_ID} FROM {TABLE} a "
    "WHERE at >= now() - make_interval(days => %(days)s) "
    f"AND {MODELS_AGENT}{{where}} AND NOT EXISTS (SELECT 1 FROM {TABLE} h "
    "WHERE h.application = a.application AND h.invocation = "
    "substring(a.status from 'model_call_id=(\\S+)') "
    "AND h.operation LIKE 'model:stream:%%' AND h.status LIKE 'ok%%') " + LAST,
)


def host_model_no_agent(people_only: bool) -> tuple[str, str]:
    """Model calls the host says went through and the agent has no entry for. The list of `compare`
    labels each one `application` (a name the application runs as, whose scheduled screening has no agent
    entry by design) or `person`; the leads of `completeness` are the people's alone."""
    if people_only:
        head = "(at, name, operation, model call, made by) made as a person"
        extra = " AND NOT actor = ANY(%(application)s)"
    else:
        head = (
            "(at, name, operation, model call, made by: `application` for a name the application runs as, "
            "whose scheduled screening has no agent entry by design, or `person`)"
        )
        extra = ""
    return (
        "model calls the host says went through and the agent has no entry for " + head,
        "SELECT at, actor, operation, invocation, "
        f"CASE WHEN actor = ANY(%(application)s) THEN 'application' ELSE 'person' END FROM {TABLE} h "
        "WHERE at >= now() - make_interval(days => %(days)s) "
        f"AND {MODELS_HOST}{extra}{{where}} AND NOT EXISTS (SELECT 1 FROM {TABLE} a "
        "WHERE a.application = h.application AND a.at BETWEEN h.at - interval '1 minute' "
        "AND h.at + interval '1 minute' AND a.operation LIKE 'agent:model_call:%%' "
        "AND a.status LIKE '%%model_call_id=' || h.invocation || '%%') " + LAST,
    )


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
            ),
            UNFINISHED_LIST,
            UNFINISHED_ALL,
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
            ),
            UNFINISHED_ALL,
        ],
    ),
    "engagement": (
        "AUDIT_ENGAGEMENT",
        [
            (
                "frames of the engagement",
                f"SELECT at, actor, operation, status, {DOCUMENT} {WINDOW}{{where}} {LAST}",
            ),
            (UNFINISHED_HEADER, f"SELECT {SHOWN} {UNFINISHED}{{where}} {LAST}"),
            UNFINISHED_ALL,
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
                f"count(*) FILTER (WHERE {TURN_STARTS}), "
                f"count(*) FILTER (WHERE {TOOL_CALLS}), "
                "count(*) FILTER (WHERE operation LIKE 'agent:refusal:%%') "
                f"{WINDOW}{{where}} AND {WORKFLOW} IS NOT NULL GROUP BY 1, 2 ORDER BY 1, 2",
            )
        ],
    ),
    # A read is a `read_document` frame that succeeded. Its frame names the document and, on a
    # frame written since the engagement was declared on it, the engagement; it never names a session.
    "documents": (
        None,
        [
            (
                "document reads (at, person, document, engagement, via)",
                f"SELECT at, actor, {DOCUMENT}, {ENGAGEMENT}, coalesce(frame ->> 'via', '-') "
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
            (
                "decisions not allowed, not counted above (at, person, operation, status)",
                f"SELECT at, actor, operation, status {WINDOW}{{where}} "
                f"AND operation LIKE 'agent:authorization:%%' AND status LIKE '%%allowed=false%%' {LAST}",
            ),
        ],
    ),
    # Calls that ended neither well nor in a refusal, and calls that have no end at all.
    "failures": (
        None,
        [
            (
                "failures by operation, status and code",
                f"SELECT operation, status, coalesce(frame ->> 'code', '-'), count(*) "
                f"{BASE}{{where}} AND {FAILURE} GROUP BY 1, 2, 3 ORDER BY 4 DESC, 1, 2",
            ),
            (
                "failures, newest first (at, person, operation, status, code)",
                f"SELECT at, actor, operation, status, coalesce(frame ->> 'code', '-') "
                f"{BASE}{{where}} AND {FAILURE} {LAST}",
            ),
            (UNFINISHED_HEADER, f"SELECT {SHOWN} {UNFINISHED}{{where}} {LAST}"),
            UNFINISHED_ALL,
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
    # What can be compared from the table alone. A difference is a lead and not a verdict: a turn or
    # a call in progress, or one that crossed midnight, shows too. The host's rows carry no session,
    # so tool calls are compared for each person and day; model calls are paired one by one, by the
    # model call id, which is the host row's invocation and is named in the agent's entry.
    "compare": (
        None,
        [TURNS_DIFFER, TOOLS_DIFFER, AGENT_MODEL_NO_HOST, host_model_no_agent(False)],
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

# The completeness check of ADR-010 decision 5, from the table alone: the lists of `failures` and
# `compare` that point at a call or an entry with no counterpart. Every row of these lists is a lead;
# a model call the host made for a name the application runs as has no agent entry by design and is
# not one. It looks at the whole table or says it did not: no narrowing setting is taken, and the
# window must reach the table's first row (see `run`).
NARROWING = (
    "AUDIT_APPLICATION_ACTORS",  # names exempted from the model-call leads: a narrowing in effect
    "AUDIT_ACTOR",
    "AUDIT_SESSION",
    "AUDIT_ENGAGEMENT",
    "AUDIT_DOCUMENT",
    "AUDIT_WORKFLOW",
    "AUDIT_REASON",
)
COMPLETENESS_DAYS = 366  # the most AUDIT_DAYS allows, and the default of this question
COMPLETENESS: list[tuple[str, str]] = [
    UNFINISHED_LIST,
    TURNS_DIFFER,
    TOOLS_DIFFER,
    AGENT_MODEL_NO_HOST,
    host_model_no_agent(True),
]
QUESTIONS["completeness"] = (None, COMPLETENESS)
# The rows a retention period would reach, for the owner's choice of one: nothing is removed.
QUESTIONS["retention"] = (
    "AUDIT_RETENTION_DAYS",
    [
        (
            "rows older than AUDIT_RETENTION_DAYS (rows, oldest, newest of them, bytes of frames)",
            f"SELECT count(*), min(at), max(at), coalesce(sum(octet_length(frame::text)), 0) "
            f"FROM {TABLE} WHERE at < now() - make_interval(days => %(retention)s)",
        ),
        (
            "rows kept at that age (rows, oldest)",
            f"SELECT count(*), min(at) FROM {TABLE} "
            "WHERE at >= now() - make_interval(days => %(retention)s)",
        ),
        (
            "rows older than that, a month at a time (month, rows)",
            f"SELECT date_trunc('month', at)::date, count(*) FROM {TABLE} "
            "WHERE at < now() - make_interval(days => %(retention)s) GROUP BY 1 ORDER BY 1",
        ),
    ],
)
NAMES = tuple(QUESTIONS)


def answer(db: psycopg.Connection[Any], name: str, env: Mapping[str, str]) -> list[str]:
    """The lines of one question's answer. It reads and changes nothing."""
    return run(db, name, env)[0]


COMPLETE, LEADS, NOT_CHECKED = (
    0,
    1,
    2,
)  # the exit status of `completeness`; other questions give 0


def run(
    db: psycopg.Connection[Any], name: str, env: Mapping[str, str]
) -> tuple[list[str], int]:
    """The lines of an answer and the step's exit status. Only `completeness` gives another than 0:
    1 when it lists a lead, else 2 when it could not look at the whole table, else 0."""
    if name not in QUESTIONS:
        sys.exit("AUDIT_QUERY must be one of: " + ", ".join(NAMES))
    needs, lists = QUESTIONS[name]
    if needs is not None:
        require(env, needs)
    where, values = filters(env)
    if name == "completeness" and (where or env.get("AUDIT_APPLICATION_ACTORS")):
        sys.exit(
            "completeness looks at the whole table: do not set " + ", ".join(NARROWING)
        )
    values = {
        "days": number(
            env, "AUDIT_DAYS", COMPLETENESS_DAYS if name == "completeness" else 7, 366
        ),
        "limit": number(env, "AUDIT_LIMIT", 200, 1000),
        "application": application_actors(env),
        "retention": number(env, "AUDIT_RETENTION_DAYS", 0, 36500)
        if name == "retention"
        else 0,
        **values,
    }
    out: list[str] = []
    leads = 0
    cut = False
    for header, text in lists:
        # The text is this file's constants and the narrowing above: no setting's value is in it.
        query = cast(LiteralString, text.replace("{where}", where))
        found = db.execute(query, values).fetchall()
        shown = f"{len(found)}"
        rows = len(found)
        if query.endswith(LIMIT):
            counted = f"SELECT count(*) FROM ({query.removesuffix(LIMIT)}) counted"
            total = db.execute(counted, values).fetchone()
            if total is not None and total[0] > len(found):
                shown = f"{len(found)} shown of {total[0]}, cut by AUDIT_LIMIT"
                rows = total[0]
        out.append(f"{header}: {shown}")
        out.extend(line(row) for row in found)
        if name == "completeness":
            leads += rows
            cut = cut or rows > len(found)
    if name != "completeness":
        return out, 0
    verdict, code = completeness_verdict(db, values, leads, cut)
    return [*out, *verdict], code


def completeness_verdict(
    db: psycopg.Connection[Any], values: Mapping[str, Any], leads: int, cut: bool
) -> tuple[list[str], int]:
    """The last lines of `completeness`: the leads, and whether the window reached the first row."""
    first = db.execute(
        f"SELECT min(at), now() - make_interval(days => %(days)s) FROM {TABLE}", values
    ).fetchone()
    assert first is not None
    start, window = first
    unchecked = None
    if start is None:
        unchecked = "the table holds no rows"
    elif start < window:
        unchecked = (
            f"the window of {values['days']} days begins after the table's first row "
            f"({cell(start)}): raise AUDIT_DAYS, at most 366"
        )
    if leads:
        out = [
            f"leads: {leads}"
            + (", the newest of each list shown, cut by AUDIT_LIMIT" if cut else "")
        ]
    elif unchecked is None:
        out = [
            f"leads: 0 in the window of {values['days']} days, which reaches the table's first row"
        ]
    else:
        out = ["leads: 0 in the window"]
    if unchecked:
        out.append(f"not checked: {unchecked}")
    return out, LEADS if leads else NOT_CHECKED if unchecked else COMPLETE


def main() -> None:
    name = os.environ.get("AUDIT_QUERY", "")
    with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
        db.read_only = True
        lines, code = run(db, name, os.environ)
        print("\n".join(lines))
    if code:
        sys.exit(code)


if __name__ == "__main__":
    main()
