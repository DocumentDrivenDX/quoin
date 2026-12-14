---
ddx:
  id: ADR-011
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: derived_from
    - id: FEAT-014
      kind: informed_by
    - id: FEAT-015
      kind: informed_by
    - id: ADR-005
      kind: informed_by
    - id: ADR-007
      kind: informed_by
---

# ADR-011: Scheduled work uses batten's schedule drivers; Quoin runs no clock of its own

**Status**: Proposed. Design only; nothing is built. Depends on an owner decision (see Open
questions).

Depends on: batten ADR-026, ADR-027 (Proposed; ADR-027 supersedes batten ADR-018 decision 2 if
accepted), CONTRACT-037 (Proposed).

## Problem

praxis owns its clock (praxis ADR-087): a `databricks` driver for job-compute work and a `praxis`
driver, an in-app tick over the Lakebase queue. Person-acting schedules must use the in-app
driver, because Databricks cannot re-check the subject before a run; the run uses `SET ROLE` to
the person's role (praxis ADR-083 key point 15; praxis-harness origin/main 9ac842eb,
`praxis/plugin_job_identity.py`). Court-opinion monitoring (FEAT-014) and person-acting jobs
(FEAT-015) depend on this.

batten ADR-018 decision 2 says batten runs no clock on Databricks Apps. batten ADR-027 proposes
one schedule record with `driver: platform | host`, where `acting_for(person)` and firing
re-checks require `host`.

## Decision

1. Quoin declares schedules and jobs through batten (`batten.jobs`, ADR-026 run semantics,
   ADR-027 drivers). Quoin keeps no scheduler or queue after Stage 4 (ADR-007).
2. Quoin supplies policy: who may be acted for, the firing re-check rule, the confirmation
   wording.
3. Interim: the prototype needs no clock; Stage 3 keeps praxis's scheduler unchanged.

## Why We Chose This

### Over Quoin keeping praxis's scheduler
A second queue and clock in one database, against ADR-001 and the interim rule "one queue per
database".

### Over Databricks Jobs only
Gives up `acting_for` schedules and the firing re-check, which FEAT-014 and FEAT-015 need.

## Consequences

**Good**: one run history and one set of operator ceilings for every scheduled run.

**Trade-offs**: blocked on an owner decision that reverses a batten ADR. If the owner keeps
batten ADR-018 decision 2, Quoin drops person-acting schedules or runs them as the service
identity with an app-side check, and FEAT-014 and FEAT-015 must say so.

**Drift signals to watch**: a Quoin tick loop; a platform job that runs as a person.

## Open questions

1. Owner decision (plan C.4): "On Databricks, may a batten host run its own leased schedule tick
   (the `host` driver) for light and person-acting work, with Databricks Jobs remaining the
   driver for job-compute work, superseding ADR-018 decision 2? Or must all scheduled work on
   Databricks be Databricks jobs, which means praxis gives up `acting_for` schedules and the
   firing re-check?"

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.5, C.4.
- batten ADR-018, ADR-026, ADR-027.
- praxis-harness origin/main 9ac842eb,
  `docs/helix/02-design/adr/ADR-087-scheduled-work-runs-from-one-scheduler-under-a-declared-principal-and-per-app-limits.md`.
