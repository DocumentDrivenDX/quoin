"""Step 8.4, in one job: how many audit rows there are, the first one's time, and the newest 20. Run it with the step script's `script` key."""

import os

import psycopg

TOTAL = "SELECT count(*), min(at) FROM batten_store.audit_events"
QUERY = "SELECT at, operation, status FROM batten_store.audit_events ORDER BY seq DESC LIMIT 20"

with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
    total, first = db.execute(TOTAL).fetchone()
    print("audit rows in all", total, "first at", first.isoformat(timespec="seconds"))
    rows = db.execute(QUERY).fetchall()
    print("audit rows", len(rows))
    for at, operation, status in rows:
        print(at.isoformat(timespec="seconds"), operation, status)
