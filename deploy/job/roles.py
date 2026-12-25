import os
import psycopg

with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
    print(db.execute("SELECT rolname FROM pg_roles WHERE rolname LIKE 'databricks%' ORDER BY 1").fetchall())
    print(db.execute("SELECT oid FROM pg_database WHERE datname = current_database()").fetchall())
