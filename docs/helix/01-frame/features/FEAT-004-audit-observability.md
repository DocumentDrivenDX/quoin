---
ddx:
  id: FEAT-004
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

# FEAT-004: Audit and observability

**Status**: Draft
**Feature ID**: FEAT-004
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Audit and observability
**Covered PRD Requirements**: FR-21–26
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Every session leaves a complete audit record the organization owns: who acted, on which
engagement, with which workflow, model and tools, and what was refused. The record is the
batten host's append-only audit table, written in the same call as each operation
(ADR-010); the model gateway's records may be joined to it by session, if the gateway
keeps the request tags (ADR-010, open question). It carries no engagement content.

## Ideal Future State

A risk reviewer queries by engagement and sees each session, each tool call and each
refusal with its reason, the workflow version and model alias. A completeness check
runs nightly and lists no gaps. When the host cannot write its row, the call is refused,
and no agent entry is lost silently (not yet met: ADR-010, open question).

## Problem Statement

- **Current situation**: praxis emits spans through its own tracing module. Batten
  0.1.0a7 writes every frame to its append-only table in the application's database,
  with Quoin's attributes and denial codes, and sends the gateway a `traceparent` and
  request tags on every model call. No query reads the gateway's side.
- **Pain points**: App disk is not durable on Databricks Apps; a document read names no
  session or engagement; persona kind is not recorded; no completeness check.
- **Desired outcome**: Quoin declares audit semantics; batten records them.

## Traceability

- praxis ADR-002 (audit is an OpenTelemetry trace), ADR-012 (calls as the user),
  ADR-006 and ADR-007 (telemetry); praxis FEAT-001 Audit record area.
- praxis modules: `audit.py`, `tracing.py` (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3, OR-6.

## Ownership

- **batten mechanism**: audit export, trace-context propagation, app attribute slots
  and denial capture (batten feature request BFR-04); browser OTLP relay.
- **Tether mechanism**: correlation ids and attempt records.
- **Quoin policy and content**: which events are audited and with which attributes
  (engagement, workflow version, persona kind); the completeness check; the reviewed
  queries; the gateway inference-table read (ADR-010).

## Requirements

#### Record
- **AUD-01**: Each session's record must hold principal, persona kind, session, engagement
  when present, workflow and version, model alias, every tool call, every retrieval
  and every authorization decision. (FR-21)
- **AUD-02**: Denials must be recorded with their typed reason. (FR-21)
- **AUD-03**: No prompt, document, artifact or answer text may appear in the record.
  (FR-22)

#### Query
- **AUD-04**: The record must be queryable by session, person, engagement, workflow and
  refusal reason. (FR-23)

#### Join
- **AUD-05**: Every model call must carry to the model gateway the session id, turn id,
  model call id and a `traceparent`, so the gateway's records can be joined to the
  session's record when needed; tool servers get the same when they exist (BFR-06). The
  record must not depend on the join. (FR-24)

#### Integrity
- **AUD-06**: A call whose host audit row cannot be written must be refused before it
  runs; a failed end row must leave a call with no recorded end that the queries show.
  Readiness must report the record unavailable when the App's login cannot insert into
  it or reach it. No agent entry may be lost silently: not yet met, since a lost
  background entry shows only in the App's log (ADR-010, decision 2 and open question).
  (FR-25)
- **AUD-07**: A completeness check must flag any session missing a required element and
  every call with no recorded end. For the first deployment, on fabricated data, the
  operator runs the queries by hand. Before real client records, the half that needs only
  the table runs automatically; the half that compares with the gateway's records follows
  when they can be read. (FR-26)

#### Before real client records
- **AUD-08**: A document read must be recorded with its session and its engagement, and
  the record must name the kind of persona (AUD-01). (FR-21)

### Non-Functional Requirements

- **Security**: Attribute values are identifiers, never content.

## User Stories

None yet.

## Acceptance Criteria

- A turn that reads a document yields records with tool, engagement, decision and model
  alias, and a search for a sentinel string from the document finds nothing.
- A denial frame carries code and app attributes and no document text.
- The completeness check flags a session with a deliberately dropped tool record.

## Edge Cases and Error Handling

- **Capture failure**: a failed start row refuses the call (ADR-010). A failed end row
  after a change ran leaves the change possibly committed and only its start row in the
  table; queries show it as a call with no recorded end. An agent entry written in the
  background that fails or is dropped is logged and counted in the App's log, not
  refused (ADR-010, decision 2).
- **Export backlog**: an exported trace is a copy; losing it loses nothing of the record.

## Constraints and Assumptions

- OTLP export is out of the prototype and optional after it; attributes, denial capture
  and the durable table are in (plan B.1).
- The first deployment holds fabricated data only: nothing is deleted from the record, and
  only the operator reads it, through the reviewed queries run as a job step, deleting the
  run's output once read.

## Dependencies

- **Other features**: FEAT-003, FEAT-005, FEAT-018.
- **External**: batten's durable audit store; for the optional copy, batten feature
  request BFR-04 and a collector on Databricks.

## Out of Scope

- An audit record kept by Quoin beside the host's. Retention of any trace copy
  (operator).

## Open Questions

- Retention period of the record, and who besides the operator may read it. Owner,
  before real client records. Batten has no retention command and no reader role for the table (ADR-010).
- How no agent entry is lost silently (recommended: the turn stops, as for host rows).
  Owner, before real client records (ADR-010).
- Does the gateway keep the request tags? Not checked (ADR-010).
- Capture-failure policy: settled by ADR-010, accepted as amended by the owner on
  2026-12-25: a failed capture refuses the call.
