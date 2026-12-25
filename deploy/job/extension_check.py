"""Checks whether Lakebase records statements: the `pg_stat_statements` module is loaded when any of its
settings exists. Any role can read them. The extension need not be installed in the database for the module to
record `ALTER ROLE ... PASSWORD` in plain text (verified 2026-12-25; see the runbook, "A. The host login")."""

import os
import sys

import psycopg

LOADED = "SELECT count(*) FROM pg_settings WHERE name LIKE 'pg_stat_statements.%'"


def loaded(db) -> bool:
    return db.execute(LOADED).fetchone()[0] > 0


if __name__ == "__main__":
    with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
        found = loaded(db)
    if found:
        sys.exit("the pg_stat_statements module is loaded: stop and tell the owner")
    print("the pg_stat_statements module is not loaded")
