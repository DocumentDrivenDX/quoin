"""Step 8.4, in one job: the number of audit rows, the first one's time, and the newest 20.

Run it with the step script's `script` key."""

import os

import psycopg

TOTAL = "SELECT count(*), min(at) FROM batten_store.audit_events"
QUERY = "SELECT at, operation, status FROM batten_store.audit_events ORDER BY seq DESC LIMIT 20"

with psycopg.connect(os.environ["BATTEN_PROVISION_DATABASE_URL"]) as db:
    counted = db.execute(TOTAL).fetchone()
    total, first = counted if counted else (0, None)
    if not total or first is None:
        print("audit rows in all 0: no rows")
    else:
        print(
            "audit rows in all", total, "first at", first.isoformat(timespec="seconds")
        )
        rows = db.execute(QUERY).fetchall()
        print("audit rows", len(rows))
        for at, operation, status in rows:
            print(at.isoformat(timespec="seconds"), operation, status)
