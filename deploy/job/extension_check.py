import os
import sys

import psycopg

with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
    found = db.execute(
        "SELECT 1 FROM pg_extension WHERE extname = 'pg_stat_statements'"
    ).fetchone()
if found is not None:
    sys.exit("pg_stat_statements is installed: stop and tell the owner")
print("pg_stat_statements is not installed")
