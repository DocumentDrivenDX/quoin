import os

import psycopg

with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
    names = "SELECT rolname FROM pg_roles WHERE rolname LIKE 'databricks%' ORDER BY 1"
    print(db.execute(names).fetchall())
    number = "SELECT oid FROM pg_database WHERE datname = current_database()"
    print(db.execute(number).fetchall())
