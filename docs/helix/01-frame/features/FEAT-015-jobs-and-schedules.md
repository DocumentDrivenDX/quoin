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

Background work (ingestion, collection, alerts, scheduled summaries) runs on the
platform scheduler through batten's jobs. Every job runs as the application's batch identity; no
job acts as a person (ADR-011).

## Ideal Future State

An analyst confirms a daily topic watch. Each day it collects from public sources; if the
analyst has left the organization, the run records a skip and sends nothing. An operator sees
every job's history and the limits that applied.

## Problem Statement

- **Current situation**: praxis has its own PostgreSQL job queue, an in-app clock and
  person-acting jobs through role switching.
- **Pain points**: A second queue and clock to run; batten ADR-018 forbids an in-app clock on
  Databricks Apps.
- **Desired outcome**: batten's jobs and schedules on the platform scheduler, with no clock in
  Quoin.

## Traceability

- praxis ADR-036 (durable job queue), ADR-087 (one scheduler, declared principal),
  ADR-083 and `plugin_job_identity.py` (person-acting work); praxis CONTRACT-034
  (scheduled work).
- praxis modules: `postgres_jobs.py` (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: scheduled jobs and background runs (CONTRACT-020, CONTRACT-021) on the
  platform scheduler (ADR-018), and run history.
- **Tether mechanism**: none.
- **Quoin policy and content**: each job's work and idempotency, the owner check, confirmation
  wording.

## Requirements

- **JOB-01**: Work must run through the platform scheduler; each run's outcome must be recorded,
  and repeating a run must repeat no effect. (FR-83)
- **JOB-02**: A schedule must name its owner, have the owner's confirmation and run as the
  application's batch identity. (FR-84)
- **JOB-03**: No job may act as a person or return engagement content to one. A person-owned job
  must check that its owner is still active before any effect, and record a skip if not. (FR-85)
- **JOB-04**: Operator ceilings must cap concurrency and spend per workflow. (FR-86)
- **JOB-05**: Owners and operators must see job and schedule history. (FR-87)
- **JOB-06**: Job calls must be audited like interactive calls. (FR-88)

### Non-Functional Requirements

- **Reliability**: A run that fails or is interrupted is visible in history and safe to run again.

## User Stories

None yet.

## Acceptance Criteria

- Running the same job twice for one window produces one set of effects.
- A deactivated owner causes the scheduled run to record a skip with no effect.

## Edge Cases and Error Handling

- **Two runs overlap**: the second finds the items already collected and adds nothing.

## Constraints and Assumptions

- Out of the prototype; Quoin keeps no scheduler of its own (OR-3).

## Dependencies

- **Other features**: FEAT-003, FEAT-004.
- **External**: batten CONTRACT-020, CONTRACT-021, ADR-018.

## Out of Scope

- Workflow orchestration engines.
- Person-acting jobs, leases, heartbeat and live progress (deferred, BFR-03).

## Open Questions

None.
