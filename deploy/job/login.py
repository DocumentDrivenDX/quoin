"""Creates the host login and sets its password, as the provisioning identity, from the step script.

Refusals, in this order, before any statement that holds the password:
- `pgaudit.log` is anything but `none`: always. The statement's text would go to an audit table for good.
- the `pg_stat_statements` module is loaded, unless the step's `env` carries THROWAWAY with the one value that
  says the installation is a throwaway whose database project is deleted at the end of the run.
See the runbook, "A. The host login", for what was verified and when."""

import os
import sys

THROWAWAY = "QUOIN_THROWAWAY_INSTALLATION"
THROWAWAY_VALUE = "database-project-deleted-at-the-end"
LOADED = "SELECT count(*) FROM pg_settings WHERE name LIKE 'pg_stat_statements.%'"
AUDIT = "SELECT current_setting('pgaudit.log', true)"


def refusal(db, env) -> str | None:
    audit = db.execute(AUDIT).fetchone()[0]
    if audit is not None and audit.strip().lower() != "none":
        return "pgaudit.log is not none: no password was set"
    if db.execute(LOADED).fetchone()[0] > 0 and env.get(THROWAWAY) != THROWAWAY_VALUE:
        return "the pg_stat_statements module is loaded: no password was set"
    return None


def declared(env) -> str | None:
    """The line for the run record when the settings file declares a throwaway installation."""
    if env.get(THROWAWAY) == THROWAWAY_VALUE:
        return f"throwaway installation declared by the settings file ({THROWAWAY})"
    return None


def create_and_set(db, login: str, password: str) -> None:
    from psycopg import sql

    if (
        db.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (login,)).fetchone()
        is None
    ):
        db.execute(
            sql.SQL(
                "CREATE ROLE {} LOGIN NOREPLICATION NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS"
            ).format(sql.Identifier(login))
        )
    db.execute(
        sql.SQL("ALTER ROLE {} PASSWORD {}").format(
            sql.Identifier(login), sql.Literal(password)
        )
    )


if __name__ == "__main__":
    import psycopg

    login = os.environ["HOST_LOGIN"]
    with psycopg.connect(
        os.environ["BATTEN_PROVISION_DATABASE_URL"], autocommit=True
    ) as db:
        why = refusal(db, os.environ)
        if why:
            sys.exit(why)
        if line := declared(os.environ):
            print(line)
        create_and_set(db, login, os.environ["NEW_PASSWORD"])
        attributes = (
            "SELECT rolname, rolreplication, rolsuper FROM pg_roles WHERE rolname = %s"
        )
        print(db.execute(attributes, (login,)).fetchall())
