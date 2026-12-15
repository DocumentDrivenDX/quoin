---
ddx:
  id: ADR-011
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: FEAT-014
      kind: informed_by
    - id: FEAT-015
      kind: informed_by
    - id: ADR-005
      kind: informed_by
    - id: ADR-007
      kind: informed_by
---

# ADR-011: Scheduled work uses the platform scheduler through batten; no job acts as a person

**Status**: Accepted. Owner decision 2026-12-14: BFR-03 (leased runs and host-driven schedules) is
deferred and Quoin uses the platform scheduler. Topic watch is the first job built
on it, on the local host.

Depends on: batten CONTRACT-020 and CONTRACT-021 (exist), ADR-018.

## Problem

praxis owns its clock (praxis ADR-087): a `databricks` driver for job-compute work and an in-app
tick over its own queue. Person-acting schedules need the in-app tick, because Databricks does not
re-check the person before a run (praxis ADR-083 key point 15; praxis-harness origin/main 9ac842eb,
`praxis/plugin_job_identity.py`).

batten runs no clock on Databricks Apps (ADR-018 decision 2). A batten run executes as the
application's batch service identity and cannot impersonate a person (CONTRACT-021).

## Decision

1. Quoin declares schedules and jobs through batten: Databricks Jobs in production, batten's local
   supervisor in development. Quoin has no scheduler, queue or tick of its own.
2. Every job runs as the application's batch identity, including its egress, model calls
   (application-mode aliases) and data access. It reads public sources and Quoin's own records and
   makes no governed-data read, which batten CONTRACT-017 allows only as a person. No job acts as a person, and no job returns
   engagement content to a person. Person-acting jobs are deferred with BFR-03.
3. A job that serves a person, such as a topic watch, first checks in Quoin code that its owner is
   still active in the identity map and that the record is still confirmed. If not, it records
   the skip and ends with no effect.
4. Quoin makes each job's effects idempotent, because leases, heartbeat and progress are deferred
   with BFR-03.

## Why We Chose This

### Over a host-driven schedule in batten (BFR-03)
It reverses batten ADR-018 for a need only person-acting jobs have. Topic watch reads public
sources and does not need a person's authority.

### Over Quoin keeping praxis's scheduler
A second queue and clock in one deployment, against ADR-001.

## Consequences

**Good**: no clock to run or lease; the schedule rows no longer wait on a batten change.

**Trade-offs**: praxis's person-acting schedules, job fairness and live job progress are not
carried until BFR-03 is reopened. The owner check runs inside the job, after the platform has
started it.

**Drift signals to watch**: a Quoin tick loop; a job that reads engagement content for a person;
a job whose second run repeats an effect.

## Open questions

None. Reopen BFR-03 when a workflow needs a job to act as a person.

## Sources

- Owner decision, 2026-12-14; batten docs/helix/plan-praxis-on-batten.md (draft): A.5, C.4.
- batten ADR-018, CONTRACT-020, CONTRACT-021.
- praxis-harness origin/main 9ac842eb,
  `docs/helix/02-design/adr/ADR-087-scheduled-work-runs-from-one-scheduler-under-a-declared-principal-and-per-app-limits.md`.
