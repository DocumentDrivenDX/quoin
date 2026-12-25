"""Checks whether Lakebase records statements, and whether it audits them. Any role can read what it reads.

The `pg_stat_statements` module is loaded when any of its settings exists. It need not be installed in the
database to record `ALTER ROLE ... PASSWORD` in plain text (verified 2026-12-25; see the runbook, "A. The host
login"). `pgaudit.log` anything but `none` sends statements to an audit table. Either is a reason to stop."""

import os
import sys

import psycopg

LOADED = "SELECT count(*) FROM pg_settings WHERE name LIKE 'pg_stat_statements.%'"
AUDIT = "SELECT current_setting('pgaudit.log', true)"


def loaded(db) -> bool:
    return db.execute(LOADED).fetchone()[0] > 0


def audited(db) -> bool:
    setting = db.execute(AUDIT).fetchone()[0]
    return setting is not None and setting.strip().lower() != "none"


def reasons(db) -> list[str]:
    found = []
    if loaded(db):
        found.append("the pg_stat_statements module is loaded")
    if audited(db):
        found.append("pgaudit.log is not none")
    return found


if __name__ == "__main__":
    with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
        found = reasons(db)
    if found:
        sys.exit("; ".join(found) + ": stop and tell the owner")
    print(
        "the pg_stat_statements module is not loaded and pgaudit.log is none or absent"
    )
