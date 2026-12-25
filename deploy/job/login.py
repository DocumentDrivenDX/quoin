import os
import sys

import psycopg
from psycopg import sql

login = os.environ["HOST_LOGIN"]
with psycopg.connect(
    os.environ["BATTEN_PROVISION_DATABASE_URL"], autocommit=True
) as db:
    if db.execute(
        "SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements'"
    ).fetchone():
        sys.exit("pg_stat_statements is installed: no password was set")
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
            sql.Identifier(login), sql.Literal(os.environ["NEW_PASSWORD"])
        )
    )
    attributes = (
        "SELECT rolname, rolreplication, rolsuper FROM pg_roles WHERE rolname = %s"
    )
    print(db.execute(attributes, (login,)).fetchall())
