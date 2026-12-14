---
ddx:
  id: FEAT-007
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

# FEAT-007: Tools as operations and confirmations

**Status**: Draft
**Feature ID**: FEAT-007
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Tools as operations and confirmations
**Covered PRD Requirements**: FR-40–45
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Each tool the model can call is a declared batten operation: validated, authorized,
engagement-checked and audited on the same path as any other call. Tools that need a
person's approval pause the turn until the person approves, narrows or rejects.

## Ideal Future State

The model asks to send a public search. The person sees the exact query, removes a
term, and approves; the record shows the narrowed call that ran. A denied call comes
back to the model as a typed denial it can explain.

## Problem Statement

- **Current situation**: praxis runs tools through its own tool runner, confirmation
  module and plugin-operation adapters (route, chat tool, bundle).
- **Pain points**: One operation can have several handlers; approval state is
  praxis-only.
- **Desired outcome**: One operation, one handler; Tether approvals.

## Traceability

- praxis FEAT-002 (Tool declaration, Harness gates, Denial); praxis FEAT-001 (Approval,
  Tool switches, Tools areas); praxis ADR-021 (web search), ADR-022 (URL load), ADR-060
  (approving a call).
- praxis modules: `tool_runner.py`, `confirmation.py`, `plugin_operations.py`
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: operations as model tools (batten CONTRACT-032, Proposed);
  operation validation, permission and idempotency (batten CONTRACT-001, exists).
- **Tether mechanism**: gate sequence, pending approval, resume, `ArgumentTransform`
  for narrowed arguments (Tether CONTRACT-002 §9).
- **Quoin policy and content**: domain operations, which tools need approval, tool
  policy defaults, web-tool provider settings.

## Requirements

- **TOL-01**: A tool's schema must equal its operation's schema; invalid arguments
  must not invoke. (FR-40)
- **TOL-02**: A denied invoke must return a typed denial to the model and the record.
  (FR-41)
- **TOL-03**: A tool marked for approval must pause the turn; approve, narrow and
  reject must each be recorded with the arguments that ran. (FR-42)
- **TOL-04**: A person must be able to switch a tool off for a session; an operator
  must be able to set the default for everyone. (FR-43)
- **TOL-05**: A replayed call with the same idempotency key must not repeat its
  effect. (FR-44)
- **TOL-06**: URL load must fetch only an address the person typed or a search
  returned. (FR-45)

### Non-Functional Requirements

- **Security**: Narrowing may only remove or restrict; it never widens arguments.

## User Stories

None yet.

## Acceptance Criteria

- Invalid arguments: no invoke, typed error to the model.
- Denied invoke: typed denied tool result; audit carries the reason.
- Approval narrowed: the record shows the narrowed arguments.
- Replay with the same key: one effect.

## Edge Cases and Error Handling

- **Approval pending at redeploy**: the pending call survives in Tether's journal and
  resumes.
- **Person closes the session while a call is pending**: the call is rejected.

## Constraints and Assumptions

- Prototype tools are read-only (`list_documents`, `read_document`).

## Dependencies

- **Other features**: FEAT-002, FEAT-003, FEAT-004, FEAT-017.
- **External**: batten CONTRACT-032 (Proposed); Tether CONTRACT-002.

## Out of Scope

- Tool servers (FEAT-008).

## Open Questions

- Who approves a pending call: the person per call, the operator ledger, or both as
  ceiling and narrowing (gap analysis Q8)? Owner.
