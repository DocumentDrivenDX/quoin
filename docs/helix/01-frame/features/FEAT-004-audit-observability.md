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
joined OpenTelemetry trace across Quoin, the model gateway and tool servers, and it
carries no engagement content.

## Ideal Future State

A risk reviewer queries by engagement and sees each session, each tool call and each
refusal with its reason, the workflow version and model alias. A completeness check
runs nightly and lists no gaps. When the export path fails, readiness says so.

## Problem Statement

- **Current situation**: praxis emits spans through its own tracing module; batten
  writes observations to JSONL on App disk with no OTLP export, no propagation and no
  app attributes, and does not capture denials.
- **Pain points**: App disk is not durable on Databricks Apps; two telemetry paths.
- **Desired outcome**: Quoin declares audit semantics; batten exports them.

## Traceability

- praxis ADR-002 (audit is an OpenTelemetry trace), ADR-012 (calls as the user),
  ADR-006 and ADR-007 (telemetry); praxis FEAT-001 Audit record area.
- praxis modules: `audit.py`, `tracing.py` (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3, OR-6.

## Ownership

- **batten mechanism**: audit export, trace-context propagation, app attribute slots
  and denial capture (batten CONTRACT-036, Proposed); browser OTLP relay.
- **Tether mechanism**: correlation ids and attempt records.
- **Quoin policy and content**: which events are audited and with which attributes
  (engagement, workflow version, persona kind); the completeness check; the gateway
  inference-table read (ADR-010).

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
- **AUD-05**: Trace context must reach the model gateway and tool servers. (FR-24)

#### Integrity
- **AUD-06**: Loss of the export path must show in readiness. (FR-25)
- **AUD-07**: A completeness check must flag any session missing a required element.
  (FR-26)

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

- **Export backlog**: capture continues locally and readiness degrades; capture-failure
  policy (fail closed or not) is the operator's.

## Constraints and Assumptions

- OTLP export is out of the prototype; attributes and denial capture are in (plan B.1).

## Dependencies

- **Other features**: FEAT-003, FEAT-005, FEAT-018.
- **External**: batten CONTRACT-036 (Proposed); the gateway's collector on Databricks.

## Out of Scope

- A second audit store to reconcile with the trace. Retention policy for the
  platform's trace tables (operator).

## Open Questions

- Capture-failure policy on Databricks: refuse turns or continue degraded? Owner.
