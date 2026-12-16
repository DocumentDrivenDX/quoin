"""Quoin's UMF model: records, row rules, table commands and the fabricated seed.

`uv run python -m novirhyza_quoin.model` writes `models/quoin.umf.json`, the file the host
installs. A unit test fails when that file is stale.

Row rules decide what each person reads (ADR-006 decision 5). `EngagementAccess` and
`DocumentAccess` hold one row per resource and person who may read it, filled from the
entitlement rows; people see only their own rows and nobody changes them through the host.
"""

from __future__ import annotations

import json
from collections.abc import Iterable
from dataclasses import astuple
from pathlib import Path
from typing import Any

from .policy import Entitlement, readers
from .seed import DOCUMENTS, ENGAGEMENTS, ENTITLEMENTS, GROUPS, PEOPLE

MODULE = "quoin"
PATH = Path(__file__).with_name("models") / "quoin.umf.json"
NATIVE_PEOPLE = {person: f"quoin_{person}" for person in PEOPLE}
SERVICE = "watcher"  # what a scheduled run is; nobody signs in as it
RUNNERS = (
    "watch_runner"  # the group role that lets it read watches and keep what it finds
)
NATIVE_SERVICE = {SERVICE: f"quoin_{SERVICE}"}
DATABASE: dict[str, Any] = {
    "module": MODULE,
    "schema": "quoin_app",
    "ownerRole": "quoin_owner",
    "personRole": "quoin_person",
    "batchRole": "quoin_batch",
    "groupRoles": {group: f"quoin_{group}" for group in (*GROUPS, RUNNERS)},
}
# record -> (table, fields, number of leading fields that form the key)
RECORDS: dict[str, tuple[str, tuple[str, ...], int]] = {
    "Engagement": ("engagements", ("eng_id", "eng_title"), 1),
    "EngagementAccess": ("engagement_access", ("ea_engagement", "ea_person"), 2),
    "Document": (
        "documents",
        ("doc_id", "doc_engagement", "doc_title", "doc_body"),
        1,
    ),
    "DocumentAccess": ("document_access", ("da_document", "da_person"), 2),
    "Entitlement": (
        "entitlements",
        (
            "ent_id",
            "ent_subject_kind",
            "ent_subject",
            "ent_action",
            "ent_resource_kind",
            "ent_resource_id",
            "ent_effect",
            "ent_expires_at",
        ),
        1,
    ),
    "Session": ("sessions", ("ses_id", "ses_owner", "ses_engagement"), 2),
    # Company research (FEAT-013). `sub_session` is empty while the subject is only proposed.
    "Subject": (
        "research_subjects",
        (
            "sub_id",
            "sub_owner",
            "sub_name",
            "sub_website",
            "sub_kind",
            "sub_session",
            "sub_withheld",
        ),
        1,
    ),
    "Source": (
        "research_sources",
        (
            "src_id",
            "src_owner",
            "src_subject",
            "src_track",
            "src_url",
            "src_title",
            "src_text",
            "src_archived_on",
        ),
        1,
    ),
    # `dr_key` is the key of the call that saved the draft; `dr_body` holds its statements.
    "Draft": (
        "research_drafts",
        ("dr_id", "dr_owner", "dr_subject", "dr_key", "dr_body"),
        1,
    ),
    # Topic watch (FEAT-014). Lists hold one entry a line. `wat_revision` names what the owner
    # saw, so a change made meanwhile is not confirmed with it.
    "Watch": (
        "watches",
        (
            "wat_id",
            "wat_owner",
            "wat_session",
            "wat_withheld",
            "wat_topics",
            "wat_sources",
            "wat_recipients",
            "wat_cadence",
            "wat_status",
            "wat_revision",
        ),
        1,
    ),
    # What scheduled runs keep. `run_skipped` says why a run did nothing. A source of a run with
    # no coverage row was not attempted. An item version never changes, and it is kept once for
    # everybody. A finding that is not relevant only says that the item was judged.
    "WatchRun": (
        "watch_runs",
        (
            "run_id",
            "run_watch",
            "run_owner",
            "run_started_at",
            "run_sources",
            "run_skipped",
        ),
        1,
    ),
    "Coverage": (
        "watch_coverage",
        (
            "cov_id",
            "cov_run",
            "cov_owner",
            "cov_source",
            "cov_result",
            "cov_code",
            "cov_found",
            "cov_unscreened",
        ),
        1,
    ),
    "ItemVersion": (
        "watch_items",
        (
            "ver_id",
            "ver_url",
            "ver_title",
            "ver_text",
            "ver_published",
            "ver_sha256",
            "ver_collected_at",
        ),
        1,
    ),
    "Finding": (
        "watch_findings",
        (
            "fin_id",
            "fin_watch",
            "fin_owner",
            "fin_item",
            "fin_source",
            "fin_title",
            "fin_relevant",
            "fin_evidence",
            "fin_found_at",
        ),
        1,
    ),
    # One for each recipient and item version, whichever watch found it.
    "Alert": (
        "watch_alerts",
        (
            "al_id",
            "al_recipient",
            "al_owner",
            "al_watch",
            "al_finding",
            "al_state",
        ),
        1,
    ),
}
# Batten reads the entitlement rows by these column names (CONTRACT-035). A value outside
# `VALUES` would make it refuse every call the row could be about, so the table refuses it.
EXPIRES = "ent_expires_at"  # empty when the row holds for good; the only such field
ENTITLEMENT_PREFIX = "ent_"
VALUES = {
    "ent_subject_kind": ("person", "group"),
    "ent_action": ("read", "write", "manage", "*"),
    "ent_resource_kind": ("engagement", "document"),
    "ent_effect": ("allow", "deny"),
}
WATCH_CONTENT = ("wat_topics", "wat_sources", "wat_recipients", "wat_cadence")
Rule = dict[str, object]
DENY: Rule = {"kind": "deny"}
ALLOW: Rule = {"kind": "allow"}


def ref(element: str) -> dict[str, str]:
    return {"module": MODULE, "element": element}


def owner(field: str) -> Rule:
    return {"kind": "owner", "field": ref(field)}


def granted(record: str, source: str, target: str, person: str) -> Rule:
    """The reader has a row of their own in the access record `record`."""
    return {
        "kind": "related",
        "record": ref(record),
        "matches": [{"source": ref(source), "target": ref(target)}],
        "rule": owner(person),
    }


def rules(**commands: Rule) -> dict[str, Rule]:
    return {c: commands.get(c, DENY) for c in ("select", "insert", "update", "delete")}


RUNNER: Rule = {"kind": "memberOfRole", "role": RUNNERS}


def _or_runner(rule: Rule) -> Rule:
    return {"kind": "any", "rules": [rule, RUNNER]}


def _found_by_a_run(reader: Rule) -> dict[str, Rule]:
    """Only a scheduled run adds it, and nothing changes it."""
    return rules(select=_or_runner(reader), insert=RUNNER)


def _of_a_subject(person: str, subject: str) -> dict[str, Rule]:
    """The caller adds and reads their own rows, for their own research subject."""
    own_subject = granted("Subject", subject, "sub_id", "sub_owner")
    return rules(
        select=owner(person),
        insert={"kind": "all", "rules": [owner(person), own_subject]},
    )


PERSON_RULES: dict[str, dict[str, Rule]] = {
    "Engagement": rules(
        select=granted("EngagementAccess", "eng_id", "ea_engagement", "ea_person")
    ),
    "EngagementAccess": rules(select=owner("ea_person")),
    "Document": rules(
        select=granted("DocumentAccess", "doc_id", "da_document", "da_person")
    ),
    "DocumentAccess": rules(select=owner("da_person")),
    "Entitlement": rules(),
    # A session names its engagement once: no rule lets anyone change or remove the row.
    "Session": rules(
        select=owner("ses_owner"),
        insert={
            "kind": "all",
            "rules": [
                owner("ses_owner"),
                granted(
                    "EngagementAccess", "ses_engagement", "ea_engagement", "ea_person"
                ),
            ],
        },
    ),
    "Subject": rules(
        select=owner("sub_owner"), insert=owner("sub_owner"), update=owner("sub_owner")
    ),
    # An archived page never changes, so a quotation found in it stays found.
    "Source": _of_a_subject("src_owner", "src_subject"),
    "Draft": _of_a_subject("dr_owner", "dr_subject"),
    "Watch": rules(
        select=_or_runner(owner("wat_owner")),
        insert=owner("wat_owner"),
        update=owner("wat_owner"),
    ),
    "WatchRun": _found_by_a_run(owner("run_owner")),
    "Coverage": _found_by_a_run(owner("cov_owner")),
    "ItemVersion": _found_by_a_run(
        granted("Finding", "ver_id", "fin_item", "fin_owner")
    ),
    "Finding": _found_by_a_run(owner("fin_owner")),
    "Alert": {**_found_by_a_run(owner("al_owner")), "update": RUNNER},
}
BATCH_RULES = rules(select=ALLOW, insert=ALLOW, delete=ALLOW)


def _one_of(field: str, values: tuple[str, ...]) -> dict[str, object]:
    return {
        "id": field,
        "name": field,
        "expression": {
            "op": "in",
            "arg": {"op": "field", "field": ref(field)},
            "values": [{"string": value} for value in values],
        },
    }


def _table(record: str) -> dict[str, object]:
    name, fields, _keys = RECORDS[record]
    return {
        "id": name,
        "record": ref(record),
        "name": name,
        "columns": [
            {
                "field": ref(f),
                "name": f.removeprefix(ENTITLEMENT_PREFIX),
                "nativeType": {"kind": "timestamptz" if f == EXPIRES else "text"},
            }
            for f in fields
        ],
        "indexes": [],
        "checks": [_one_of(f, VALUES[f]) for f in fields if f in VALUES],
        "foreignKeys": [],
        "policy": {
            "mode": "native-rls",
            "person": PERSON_RULES[record],
            "batch": BATCH_RULES,
        },
    }


def _value(field: str, value: str | None) -> dict[str, object]:
    """`value`, or the parameter that has the field's name."""
    if value is None:
        return {"kind": "parameter", "parameter": field}
    return {"kind": "literal", "value": {"string": value}}


def _equal(field: str, value: str | None = None) -> dict[str, object]:
    return {"op": "eq", "field": ref(field), "value": _value(field, value)}


def _set(field: str, value: str | None = None) -> dict[str, object]:
    return {"field": ref(field), "value": _value(field, value)}


def _read(
    name: str,
    record: str,
    fields: tuple[str, ...],
    where: str | None = None,
    *,
    one: bool = False,
    only: dict[str, object] | None = None,
) -> dict[str, object]:
    """Rows whose field `where` is the caller's value, and that meet the condition `only`."""
    table, _fields, keys = RECORDS[record]
    key = RECORDS[record][1][:keys]
    conditions = [] if where is None else [_equal(where)]
    conditions += [] if only is None else [only]
    body: dict[str, object] = {
        "kind": "read",
        "table": table,
        "fields": [ref(f) for f in fields],
        "where": {"op": "all"}
        if not conditions
        else conditions[0]
        if len(conditions) == 1
        else _all(*conditions),
        "orderBy": [] if one else [{"field": ref(k), "direction": "asc"} for k in key],
        "result": "optional" if one else "page",
        "maxRows": 1 if one else 50,
    }
    if not one:
        body["cursorKey"] = "primary"
    return {
        "version": "umf.table-operation/0.1",
        "id": name,
        "parameters": [] if where is None else [{"id": where, "field": ref(where)}],
        "consistency": "statement",
        "replay": "none",
        "body": body,
    }


def _write(name: str, parameters: tuple[str, ...], body: Rule) -> dict[str, object]:
    return {
        "version": "umf.table-operation/0.1",
        "id": name,
        "parameters": [{"id": f, "field": ref(f)} for f in parameters],
        "consistency": "transaction",
        "replay": "caller-key-required",
        "body": {**body, "maxRows": 1},
    }


def _add(name: str, record: str, owner_field: str = "") -> dict[str, object]:
    """Insert one row. `owner_field` is the caller; every other field is a parameter."""
    table, fields, _keys = RECORDS[record]
    mine = {"field": ref(owner_field), "value": {"kind": "currentPrincipal"}}
    return _write(
        name,
        tuple(f for f in fields if f != owner_field),
        {
            "kind": "insert",
            "table": table,
            "values": [mine if f == owner_field else _set(f) for f in fields],
            "returning": [ref(f) for f in fields],
        },
    )


def _all(*conditions: dict[str, object]) -> dict[str, object]:
    return {"op": "and", "args": list(conditions)}


def _update(
    name: str,
    record: str,
    parameters: tuple[str, ...],
    where: dict[str, object],
    *values: dict[str, object],
) -> dict[str, object]:
    return _write(
        name,
        parameters,
        {
            "kind": "update",
            "table": RECORDS[record][0],
            "where": where,
            "values": list(values),
            "returning": [ref(RECORDS[record][1][0])],
        },
    )


def _commands() -> list[dict[str, object]]:
    return [
        _read("list_engagements", "Engagement", ("eng_id", "eng_title")),
        _read(
            "get_engagement", "Engagement", ("eng_id", "eng_title"), "eng_id", one=True
        ),
        _read(
            "list_documents",
            "Document",
            ("doc_id", "doc_title"),
            "doc_engagement",
        ),
        _read("get_document", "Document", RECORDS["Document"][1], "doc_id", one=True),
        _read("get_session", "Session", ("ses_engagement",), "ses_id", one=True),
        _add("add_session", "Session", "ses_owner"),
        _add("add_subject", "Subject", "sub_owner"),
        _read("get_subject", "Subject", RECORDS["Subject"][1], "sub_id", one=True),
        _read("list_session_subjects", "Subject", RECORDS["Subject"][1], "sub_session"),
        _update(
            "confirm_subject",
            "Subject",
            ("sub_id", "sub_session", "sub_withheld"),
            # Only a subject no session holds, so a second confirmation changes nothing.
            _all(_equal("sub_id"), _equal("sub_session", "")),
            _set("sub_session"),
            _set("sub_withheld"),
        ),
        _update(
            "reopen_subject",
            "Subject",
            ("sub_id",),
            _equal("sub_id"),
            _set("sub_session", ""),
        ),
        _add("add_source", "Source", "src_owner"),
        _read("get_source", "Source", RECORDS["Source"][1], "src_id", one=True),
        _read(
            "list_sources",
            "Source",
            tuple(f for f in RECORDS["Source"][1] if f != "src_text"),
            "src_subject",
        ),
        _add("add_draft", "Draft", "dr_owner"),
        _read("get_draft", "Draft", RECORDS["Draft"][1], "dr_id", one=True),
        _read("list_drafts", "Draft", ("dr_id", "dr_key"), "dr_subject"),
        _add("add_watch", "Watch", "wat_owner"),
        _read("get_watch", "Watch", RECORDS["Watch"][1], "wat_id", one=True),
        _read(
            "list_watches",
            "Watch",
            ("wat_id", "wat_session", "wat_topics", "wat_status"),
        ),
        # Any change is a new draft for the owner to confirm.
        _update(
            "change_watch",
            "Watch",
            ("wat_id", *WATCH_CONTENT, "wat_revision"),
            _equal("wat_id"),
            *(_set(field) for field in WATCH_CONTENT),
            _set("wat_revision"),
            _set("wat_status", "draft"),
        ),
        _update(
            "confirm_watch",
            "Watch",
            ("wat_id", "wat_revision"),
            _all(
                _equal("wat_id"), _equal("wat_revision"), _equal("wat_status", "draft")
            ),
            _set("wat_status", "running"),
        ),
        _update(
            "pause_watch",
            "Watch",
            ("wat_id",),
            _all(_equal("wat_id"), _equal("wat_status", "running")),
            _set("wat_status", "paused"),
        ),
        _update(
            "resume_watch",
            "Watch",
            ("wat_id",),
            _all(_equal("wat_id"), _equal("wat_status", "paused")),
            _set("wat_status", "running"),
        ),
        _read(
            "list_running_watches",
            "Watch",
            ("wat_id",),
            "wat_cadence",
            only=_equal("wat_status", "running"),
        ),
        _add("add_run", "WatchRun"),
        _read("get_run", "WatchRun", ("run_id",), "run_id", one=True),
        _read("list_runs", "WatchRun", RECORDS["WatchRun"][1], "run_watch"),
        _add("add_coverage", "Coverage"),
        _read("get_coverage", "Coverage", ("cov_id",), "cov_id", one=True),
        _read("list_coverage", "Coverage", RECORDS["Coverage"][1], "cov_run"),
        _add("add_item", "ItemVersion"),
        _read("get_item", "ItemVersion", RECORDS["ItemVersion"][1], "ver_id", one=True),
        _add("add_finding", "Finding"),
        _read("get_finding", "Finding", RECORDS["Finding"][1], "fin_id", one=True),
        _read(
            "list_findings",
            "Finding",
            RECORDS["Finding"][1],
            "fin_watch",
            only=_equal("fin_relevant", "yes"),
        ),
        _add("add_alert", "Alert"),
        _read("get_alert", "Alert", ("al_state",), "al_id", one=True),
        _read("list_alerts", "Alert", ("al_id", "al_state"), "al_watch"),
        _read(
            "list_waiting_alerts",
            "Alert",
            RECORDS["Alert"][1],
            "al_watch",
            only=_equal("al_state", "waiting"),
        ),
        _update(
            "adopt_alert",
            "Alert",
            ("al_id", "al_owner", "al_watch", "al_finding"),
            _all(_equal("al_id"), _equal("al_state", "waiting")),
            _set("al_owner"),
            _set("al_watch"),
            _set("al_finding"),
        ),
        # Before it is sent, so that whatever happens next it is never sent twice.
        _update(
            "claim_alert",
            "Alert",
            ("al_id",),
            _all(_equal("al_id"), _equal("al_state", "waiting")),
            _set("al_state", "unsure"),
        ),
        _update(
            "settle_alert",
            "Alert",
            ("al_id", "al_state"),
            _all(_equal("al_id"), _equal("al_state", "unsure")),
            _set("al_state"),
        ),
    ]


def _rows() -> list[tuple[str, tuple[str, ...]]]:
    """Every seed row but the entitlements, as (record, values in field order)."""
    people = tuple(PEOPLE)
    rows: list[tuple[str, tuple[str, ...]]] = []
    for ident, title in ENGAGEMENTS.items():
        rows.append(("Engagement", (ident, title)))
        chain = (("engagement", ident),)
        rows += [
            ("EngagementAccess", (ident, NATIVE_PEOPLE[person]))
            for person in readers(chain, ENTITLEMENTS, people, GROUPS)
        ]
    for doc in DOCUMENTS:
        rows.append(("Document", (doc.id, doc.engagement, doc.title, doc.body)))
        chain = (("document", doc.id), ("engagement", doc.engagement))
        rows += [
            ("DocumentAccess", (doc.id, NATIVE_PEOPLE[person]))
            for person in readers(chain, ENTITLEMENTS, people, GROUPS)
        ]
    return rows


def _seed_row(record: str, values: tuple[str, ...]) -> dict[str, object]:
    """A seeded entitlement never expires, so that field is left out."""
    fields = [f for f in RECORDS[record][1] if f != EXPIRES]
    return {
        "table": RECORDS[record][0],
        "values": [
            {"field": ref(field), "value": {"string": value}}
            for field, value in zip(fields, values, strict=True)
        ],
    }


def entitlement_rows(rows: Iterable[Entitlement]) -> list[dict[str, object]]:
    """Policy rows as the model's seed holds them."""
    return [_seed_row("Entitlement", astuple(row)) for row in rows]


def _seed_set() -> dict[str, object]:
    return {
        "id": "fabricated",
        "conflict": "error",
        "rows": [
            *(_seed_row(record, values) for record, values in _rows()),
            *entitlement_rows(ENTITLEMENTS),
        ],
    }


def _elements() -> list[dict[str, object]]:
    fields: list[dict[str, object]] = [
        {
            "id": name,
            "name": name,
            "kind": "field",
            "scalarType": "timestamp" if name == EXPIRES else "string",
            "cardinality": "one",
            "nullability": "absent-allowed" if name == EXPIRES else "required",
            "extensions": {},
        }
        for _table_name, names, _keys in RECORDS.values()
        for name in names
    ]
    records: list[dict[str, object]] = [
        {
            "id": record,
            "name": record,
            "kind": "record",
            "members": [ref(f) for f in names],
            "keys": [
                {
                    "id": "primary",
                    "name": "primary",
                    "primary": True,
                    "fields": [ref(f) for f in names[:keys]],
                }
            ],
            "extensions": {},
        }
        for record, (_table_name, names, keys) in RECORDS.items()
    ]
    return [*fields, *records]


def build() -> dict[str, object]:
    return {
        "umf": "0.10.0",
        "id": "quoin.engagements",
        "title": "Quoin engagements and documents (fabricated)",
        "vocabularies": {"umf.tables": {"version": "0.1.0"}},
        "modules": [
            {
                "id": MODULE,
                "namespace": "quoin.engagements",
                "elements": _elements(),
                "extensions": {
                    "umf.tables": {
                        "profile": "postgresql18/0.1",
                        "tables": [_table(record) for record in RECORDS],
                        "seedSets": [_seed_set()],
                        "commands": _commands(),
                    }
                },
            }
        ],
    }


def text() -> str:
    return json.dumps(build(), indent=1) + "\n"


if __name__ == "__main__":
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text(text())
