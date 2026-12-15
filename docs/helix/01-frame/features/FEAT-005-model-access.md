---
ddx:
  id: FEAT-005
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

# FEAT-005: Model access through batten

**Status**: Draft
**Feature ID**: FEAT-005
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Model access through batten
**Covered PRD Requirements**: FR-27–31
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Every model call Quoin makes goes through a batten model alias that maps to a tier,
streams, carries tool calls and declares whose identity it uses. Tests use
deterministic doubles. Quoin owns no gateway wire code.

## Ideal Future State

An analyst picks "deep" for a hard question; the call runs as them through the AI
Gateway and the gateway's record names them. A plug-in's summarisation call runs as
the app and is charged to the person's budget. CI runs every turn on a scripted or
replayed model.

## Problem Statement

- **Current situation**: praxis has its own gateway client, wire and stream code, and
  a plugin model port; batten's model capability has no tools, no streaming and no OBO.
- **Pain points**: A third copy of gateway code would follow if Quoin kept praxis's.
- **Desired outcome**: batten model aliases (CONTRACT-024 amendment) behind Tether's model port; Quoin supplies
  tier values only.

## Traceability

- praxis ADR-012 (on-behalf-of), ADR-014 (model tiers are gateway services); praxis
  FEAT-001 Model tier and Effort areas.
- praxis modules: `model.py`, `gateway.py`, `gateway_wire.py`, `gateway_stream.py`,
  `plugin_models_port.py`, `demo_model.py` (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: model aliases under the CONTRACT-024 amendment: streaming and tool calls through `batten.tether`, effort, timeout,
  identity mode and `traceparent` (the batten CONTRACT-024 amendment; Proposed); alias
  budgets and per-person charging.
- **Tether mechanism**: `ModelPort`, Databricks AI Gateway profile, `ScriptedModel`
  and `ReplayModel` (Tether CONTRACT-001, ADR-011, ADR-013).
- **Quoin policy and content**: tier-to-alias settings, per-workflow tier and effort
  limits, demo-model rules for doubles.

## Requirements

- **MOD-01**: Every model call must use a batten alias; a person may choose tier and
  effort within the workflow's limits. (FR-27)
- **MOD-02**: Calls must stream deltas and end in one completion carrying tool calls.
  (FR-28)
- **MOD-03**: A caller-mode alias with no person credential must be refused before
  the backend is called. (FR-29)
- **MOD-03a**: Scheduled and background work must use an application-mode alias; a caller-mode
  alias called from a job is refused. (FR-29, ADR-011)
- **MOD-04**: App-identity calls from plug-ins must be charged to the person's budget
  and refused when it is exhausted. (FR-30)
- **MOD-05**: CI must use scripted or replayed models only. (FR-31)

### Non-Functional Requirements

- **Security**: Audit holds alias and identity mode, never prompt text.

## User Stories

None yet.

## Acceptance Criteria

- Stream yields deltas then one completion; tool calls round-trip.
- Caller-mode alias with no credential is refused pre-backend, including a call from a job.
- A replay cassette reproduces a recorded turn byte for byte.

## Edge Cases and Error Handling

- **Gateway policy block**: mapped to a typed model refusal shown to the person.
- **Alias missing at startup**: readiness fails (FEAT-018).

## Constraints and Assumptions

- Request tags and policy-block mapping are checked against Tether ADR-013 (plan A.4).

## Dependencies

- **Other features**: FEAT-004, FEAT-018.
- **External**: the batten CONTRACT-024 amendment; Tether CONTRACT-001.

## Out of Scope

- Embeddings (FEAT-011). Model selection by quality benchmarks.

## Open Questions

- Does every interactive call run as the person, or only those routed to caller-mode
  aliases? Owner.
