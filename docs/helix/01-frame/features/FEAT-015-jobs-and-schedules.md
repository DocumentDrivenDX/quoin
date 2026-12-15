---
ddx:
  id: FEAT-015
  type: feature-specification
  activity: frame
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
    - id: quoin.product-vision
      kind: informed_by
---

# FEAT-015: Background jobs and schedules

**Status**: Draft
**Feature ID**: FEAT-015
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Background jobs and schedules
**Covered PRD Requirements**: FR-83–88
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Background work (ingestion, collection, alerts, scheduled summaries) runs as leased,
retried jobs with visible progress. Schedules declare the principal they run under; a
job acting for a person re-checks that person's authority when it fires.

## Ideal Future State

An analyst schedules a weekly engagement summary and confirms it. Each week it runs as
them; if they have left the engagement team, the run is refused and recorded. An operator
sees every job's history and the limits that applied.

## Problem Statement

- **Current situation**: praxis has its own PostgreSQL job queue, an in-app clock and
  person-acting jobs through role switching.
- **Pain points**: batten jobs lack a PostgreSQL store, leases and progress; batten
  ADR-018 forbids an in-app clock on Databricks Apps.
- **Desired outcome**: batten's job and schedule semantics; Quoin declares who may be
  acted for.

## Traceability

- praxis ADR-036 (durable job queue), ADR-087 (one scheduler, declared principal),
  ADR-083 and `plugin_job_identity.py` (person-acting work); praxis CONTRACT-034
  (scheduled work).
- praxis modules: `postgres_jobs.py` (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: leased and retried runs with heartbeat, progress, subject
  dedupe and transactional enqueue (batten feature request BFR-03); schedule record with
  `platform` and `host` drivers and `acting_for` principals (batten feature request BFR-03);
  operator ceilings and breaker.
- **Tether mechanism**: none.
- **Quoin policy and content**: who may be acted for, the firing re-check policy,
  confirmation wording, each job's work.

## Requirements

- **JOB-01**: Runs must be leased, retried within limits, report progress and survive
  restart without another instance killing them. (FR-83)
- **JOB-02**: A schedule must declare its principal; a person-owned schedule must have
  the owner's confirmation. (FR-84)
- **JOB-03**: A run acting for a person must re-check their authority at firing and
  refuse if it lapsed. (FR-85)
- **JOB-04**: Operator ceilings must cap concurrency and spend per workflow. (FR-86)
- **JOB-05**: Owners and operators must see job and schedule history. (FR-87)
- **JOB-06**: Job calls must be audited like interactive calls. (FR-88)

### Non-Functional Requirements

- **Reliability**: At-least-once runs declare idempotency; at-most-once runs never
  repeat an effect.

## User Stories

None yet.

## Acceptance Criteria

- Killing a worker mid-run leads to a retried run on another instance.
- A person removed from an engagement team causes their scheduled run to be refused.

## Edge Cases and Error Handling

- **Two instances tick together**: one lease wins.

## Constraints and Assumptions

- Out of the prototype; Quoin keeps no scheduler of its own (OR-3).

## Dependencies

- **Other features**: FEAT-003, FEAT-004.
- **External**: batten feature request BFR-03, BFR-03; batten CONTRACT-020, CONTRACT-021.

## Out of Scope

- Workflow orchestration engines.

## Open Questions

- Clock ownership on Databricks: may a batten host run its own leased schedule tick,
  superseding batten ADR-018 decision 2 (plan A.5, C4)? Owner.
