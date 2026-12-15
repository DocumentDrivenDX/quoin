"""Quoin's UMF model: records, row rules, table commands and the fabricated seed.

`uv run python -m novirhyza_quoin.model` writes `models/quoin.umf.json`, the file the host
installs. A unit test fails when that file is stale.

Row rules decide what each person reads (ADR-006 decision 5). `EngagementAccess` and
`DocumentAccess` hold one row per resource and person who may read it, filled from the
entitlement rows; people see only their own rows and nobody changes them through the host.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .policy import readers
from .seed import DOCUMENTS, ENGAGEMENTS, ENTITLEMENTS, GROUPS, PEOPLE

MODULE = "quoin"
PATH = Path(__file__).with_name("models") / "quoin.umf.json"
NATIVE_PEOPLE = {person: f"quoin_{person}" for person in PEOPLE}
DATABASE: dict[str, Any] = {
    "module": MODULE,
    "schema": "quoin_app",
    "ownerRole": "quoin_owner",
    "personRole": "quoin_person",
    "batchRole": "quoin_batch",
    "groupRoles": {group: f"quoin_{group}" for group in GROUPS},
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
        ),
        1,
    ),
    "Session": ("sessions", ("ses_id", "ses_owner", "ses_engagement"), 2),
}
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
}
BATCH_RULES = rules(select=ALLOW, insert=ALLOW, delete=ALLOW)


def _table(record: str) -> dict[str, object]:
    name, fields, _keys = RECORDS[record]
    return {
        "id": name,
        "record": ref(record),
        "name": name,
        "columns": [
            {"field": ref(f), "name": f, "nativeType": {"kind": "text"}} for f in fields
        ],
        "indexes": [],
        "checks": [],
        "foreignKeys": [],
        "policy": {
            "mode": "native-rls",
            "person": PERSON_RULES[record],
            "batch": BATCH_RULES,
        },
    }


def _equal(field: str) -> dict[str, object]:
    value = {"kind": "parameter", "parameter": field}
    return {"op": "eq", "field": ref(field), "value": value}


def _read(
    name: str,
    record: str,
    fields: tuple[str, ...],
    where: str | None = None,
    *,
    one: bool = False,
) -> dict[str, object]:
    table, _fields, keys = RECORDS[record]
    key = RECORDS[record][1][:keys]
    body: dict[str, object] = {
        "kind": "read",
        "table": table,
        "fields": [ref(f) for f in fields],
        "where": {"op": "all"} if where is None else _equal(where),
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


def _commands() -> list[dict[str, object]]:
    session = RECORDS["Session"][1]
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
        {
            "version": "umf.table-operation/0.1",
            "id": "add_session",
            "parameters": [
                {"id": f, "field": ref(f)} for f in ("ses_id", "ses_engagement")
            ],
            "consistency": "transaction",
            "replay": "caller-key-required",
            "body": {
                "kind": "insert",
                "table": "sessions",
                "values": [
                    {
                        "field": ref("ses_id"),
                        "value": {"kind": "parameter", "parameter": "ses_id"},
                    },
                    {"field": ref("ses_owner"), "value": {"kind": "currentPrincipal"}},
                    {
                        "field": ref("ses_engagement"),
                        "value": {"kind": "parameter", "parameter": "ses_engagement"},
                    },
                ],
                "returning": [ref(f) for f in session],
                "maxRows": 1,
            },
        },
    ]


def _rows() -> list[tuple[str, tuple[str, ...]]]:
    """Every seed row, as (record, values in field order)."""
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
    rows += [
        (
            "Entitlement",
            (
                row.id,
                row.subject_kind,
                row.subject,
                row.action,
                row.resource_kind,
                row.resource_id,
                row.effect,
            ),
        )
        for row in ENTITLEMENTS
    ]
    return rows


def _seed_set() -> dict[str, object]:
    return {
        "id": "fabricated",
        "conflict": "error",
        "rows": [
            {
                "table": RECORDS[record][0],
                "values": [
                    {"field": ref(field), "value": {"string": value}}
                    for field, value in zip(RECORDS[record][1], values, strict=True)
                ],
            }
            for record, values in _rows()
        ],
    }


def _elements() -> list[dict[str, object]]:
    fields: list[dict[str, object]] = [
        {
            "id": name,
            "name": name,
            "kind": "field",
            "scalarType": "string",
            "cardinality": "one",
            "nullability": "required",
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
