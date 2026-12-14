---
ddx:
  id: FEAT-002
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

# FEAT-002: Matters and matter entitlements

**Status**: Draft
**Feature ID**: FEAT-002
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Matters and matter entitlements
**Covered PRD Requirements**: FR-9–14
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Matter work runs only on a matter the person is entitled to: on its team and not
behind an ethical wall. This feature resolves the matter, decides entitlement on every
matter-scoped call, refuses with typed reasons, locks a session to its matter and
backs the decision with row-level enforcement in storage.

## Ideal Future State

A fee-earner names a matter in a request and Quoin takes it. A lateral hire walled off
from a matter gets an `ethical_wall` refusal when a tool reaches for it, and a direct
read of that matter's documents returns nothing. When the entitlement source is down,
every matter call is refused as unavailable rather than allowed.

## Problem Statement

- **Current situation**: praxis computes teams minus walls in its own code and checks
  it before tool calls; batten has no person × resource-instance authorization and its
  host allows operations with no declared grants.
- **Pain points**: Walls are enforced in one layer only; the mechanism is not shared.
- **Desired outcome**: Quoin supplies the matter policy through a batten entitlement
  port, with a storage backstop.

## Traceability

- praxis FEAT-001 (Matter, Lock, Authorization areas); praxis FEAT-012 (entitlements
  from firm context); praxis ADR-008 (matter lock), ADR-013 (central authorize),
  ADR-020 (matter work needs a matter).
- praxis modules: `matters.py`, `entitlements.py`, `matter_gate.py`, `context_gate.py`
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-6.

## Ownership

- **batten mechanism**: resource-entitlement port, fail-closed behavior and typed
  reason slots (batten CONTRACT-035, Proposed); materialized access table writes and
  the UMF `related` row rule.
- **Tether mechanism**: pinning a scope value after first use (`tether.scope`,
  unbuilt) or a batten kind registry; owner decision.
- **Quoin policy and content**: the matter provider, the teams-minus-walls fill rule,
  reason values (`ethical_wall`, `outside_session_matter`), the `matter` scope kind
  (ADR-006).

## Requirements

#### Resolution
- **MAT-01**: The system must take the matter from a request that names one the person
  is entitled to, and ask only when matter work needs a matter and none is set. (FR-9)
- **MAT-02**: Conversation without matter work must run with no matter. (FR-10)

#### Decision
- **MAT-03**: Every matter-scoped tool, retrieval and context read must be checked
  against the person's entitlement before invoke. (FR-10, FR-11)
- **MAT-04**: Entitlement must equal team grants minus walls, re-evaluated per call so
  a new wall applies at the next call. (FR-11)
- **MAT-05**: A provider failure must refuse with `entitlement_unavailable` and must
  not query matter data. (FR-11)
- **MAT-06**: Refusals must carry one typed reason: `not_entitled`, `ethical_wall`,
  `entitlement_unavailable`, `resource_required` or `outside_session_matter`. (FR-12)

#### Lock
- **MAT-07**: After a model has seen the transcript under a matter, a call on another
  matter must be refused as `outside_session_matter`. (FR-13)

#### Backstop
- **MAT-08**: Direct reads of matter-scoped records must return only rows in the
  person's materialized access set, walls applied. (FR-14)

### Non-Functional Requirements

- **Security**: Fail closed on every error path; no reason leaks the existence of a
  walled matter's content.
- **Reliability**: Access-table refresh after a team or wall change completes before
  the change is reported applied (exact bound in design).

## User Stories

None yet.

## Acceptance Criteria

- Allowed read on an entitled matter succeeds.
- Lateral-hire persona on a walled matter: typed `ethical_wall` from the port; a direct
  read returns no rows.
- Missing matter input on a matter tool: `resource_required`.
- Provider raises: `entitlement_unavailable`, and no matter table query runs.
- A session locked to one matter refuses a tool call on another.

## Edge Cases and Error Handling

- **Wall added mid-session**: the next call is refused; prior answers stay in the
  owner's transcript.
- **Request names two matters**: Quoin asks which one; it never picks.

## Constraints and Assumptions

- UMF row rules cannot negate; walls rely on the materialized access table (plan,
  "What changed" 2).
- The `related` rule is untested in batten (prototype M1); fallback `via`, then an
  app-side guard.

## Dependencies

- **Other features**: FEAT-003, FEAT-004, FEAT-010.
- **External**: batten CONTRACT-035 (Proposed); UMF 0.10.18 row rules.

## Out of Scope

- Hohfeld per-module grants as a second provider (FEAT-010, later). Conflict checking
  at intake (firm systems own it).

## Open Questions

- Is a generic resource-entitlement port the right altitude (plan C3)? Owner.
- Is the batch-written access table acceptable for walls, or should UMF gain a
  negating rule (plan C6)? Owner.
