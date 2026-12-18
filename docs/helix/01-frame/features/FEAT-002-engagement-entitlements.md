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

# FEAT-002: Engagements and resource entitlements

**Status**: Draft
**Feature ID**: FEAT-002
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Engagements and resource entitlements
**Covered PRD Requirements**: FR-9–14
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Engagement work runs only on an engagement the person is entitled to: on its team and not
behind an exclusion. This feature resolves the engagement, decides entitlement on every
engagement-scoped call, refuses with typed reasons, locks a session to its engagement and
backs the decision with row-level enforcement in storage.

## Ideal Future State

An analyst names an engagement in a request and Quoin takes it. A team member excluded
from an engagement finds its documents hidden: a tool that reaches for one is refused as if the
document did not exist (`not_entitled`), and a direct read returns nothing. When the entitlement source is down,
every engagement call is refused as unavailable rather than allowed.

## Problem Statement

- **Current situation**: praxis computes team members minus exclusions in its own code and checks
  it before tool calls; batten has no person × resource-instance authorization and its
  host allows operations with no declared grants.
- **Pain points**: Exclusions are enforced in one layer only; the mechanism is not shared.
- **Desired outcome**: Quoin supplies the engagement policy through a batten entitlement
  port, with a storage backstop.

## Traceability

- praxis FEAT-001 (Engagement, Lock, Authorization areas); praxis FEAT-012 (entitlements
  from organization context); praxis ADR-008 (engagement lock), ADR-013 (central authorize),
  ADR-020 (engagement work needs an engagement).
- praxis modules: praxis's engagement-resolution module, `entitlements.py`, praxis's engagement gate module, `context_gate.py`
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-6.

## Ownership

- **batten mechanism**: the resource authorization port, fail-closed behavior and typed
  reason slots (batten CONTRACT-035, Proposed; owner direction: a batten concept, not Quoin
  code); materialized access table writes and
  the UMF `related` row rule.
- **Tether mechanism**: pinning a scope value after first use (`tether.scope`,
  unbuilt); the check that each call stays inside the held engagement is batten CONTRACT-035
  (Proposed).
- **Quoin policy and content**: policy data the port reads (engagement teams, exclusions), the
  teams-minus-exclusions fill rule,
  the `engagement` and `document` kind declarations, the `engagement` scope kind
  (ADR-006).

## Requirements

#### Resolution
- **MAT-01**: The system must take the engagement from a request that names one the person
  is entitled to, and ask only when engagement work needs an engagement and none is set. (FR-9)
- **MAT-02**: Conversation without engagement work must run with no engagement. (FR-10)

#### Decision
- **MAT-03**: Every engagement-scoped tool, retrieval and context read must be checked
  against the person's entitlement before invoke. (FR-10, FR-11)
- **MAT-04**: Entitlement must equal team grants minus exclusions, re-evaluated per call so
  a new exclusion applies at the next call. (FR-11)
- **MAT-05**: A provider failure must refuse with `entitlement_unavailable` and must
  not query engagement data. (FR-11)
- **MAT-06**: Refusals must carry one typed batten reason (`not_entitled`, `excluded`,
  `entitlement_unavailable`, `resource_required`, `outside_scope`), mapped per surface as
  ADR-006 lists: on `Host.invoke` as is; at agent dispatch as `x.batten.denied` with the reason in
  audit; in the agent session policy as Tether `policy_denied`. (FR-12)
- **MAT-06a**: Document operations must declare the document id as their resource; the
  engagement is resolved from the record as the caller, never taken from an input. (FR-10)
- **MAT-06b**: Each entitlement-bearing operation must declare the action it performs: `read`
  for reads, `write` for mutations, `manage` for entitlement-row writes (ADR-006 table). The
  document-level access record reflects effective `read` permission only. (FR-10, FR-14)

#### Lock
- **MAT-07**: After a model has seen the transcript under an engagement, a call on another
  engagement must be refused at dispatch with `x.batten.denied` (audit `outside_scope`),
  including a document of another engagement the person is also entitled to. (FR-13)

#### Backstop
- **MAT-08**: Direct reads of documents must return only rows in the person's document-level
  access record, with engagement and document deny rows applied. (FR-14)
- **MAT-09**: An administrator of an engagement must be able to add and remove a team, and to exclude
  a person from the engagement or from one document and end that, while Quoin runs, each with an
  optional end. Nobody else may. (FR-11, FR-14)
- **MAT-10**: A person who gets access to the database after the install must read exactly what the
  entitlement rows allow them from their first visit. (FR-14)

### Non-Functional Requirements

- **Security**: Fail closed on every error path; no reason leaks the existence of an
  excluded engagement's content.
- **Reliability**: Access-table refresh after a team or exclusion change completes before
  the change is reported applied (exact bound in design).

## User Stories

None yet.

## Acceptance Criteria

- Allowed read on an entitled engagement succeeds.
- A person excluded from an engagement reads one of its documents through `Host.invoke`:
  `not_entitled` (the document is hidden, as if absent); a direct read returns no rows.
- On a readable document with a `write`-only deny row for that person, `annotate_document`
  (action `write`) is refused
  `excluded` and the read still succeeds.
- A person entitled to engagements A and B, in a session pinned to A, calls `read_document` on a
  B document: refused at dispatch with `x.batten.denied` (audit `outside_scope`), nothing
  invoked, even when the arguments name A.
- In that session, a document of A with its own `read` deny row: `x.batten.denied` (audit
  `not_entitled`); the session goes on.
- A caller reads a document id that is invisible to them through `Host.invoke`: `not_entitled`,
  the same as an absent id.
- Engagement A has documents D1 and D2 and a team member has a deny row on D1 only: a direct
  read returns D2 and hides D1.
- The held engagement loses its allow row mid-session: a new turn and a tool call are refused at
  once, and a running turn at its first gate one second or more later. The refusal is Tether
  `policy_denied` (or `x.batten.denied` if the revocation is first seen at dispatch), and the
  audit frame carries `not_entitled`.
- Missing document id on a document tool: `resource_required`.
- Provider raises: `entitlement_unavailable`, and no engagement table query runs.
- A session locked to one engagement refuses a tool call on another.
- A person who cannot see an engagement sees it, its documents and its search results once their team
  is added, and nothing of it once the team is removed or, from the next visit, its time has ended.
- A person excluded from an engagement does not see it, whichever of their teams is added afterwards.
- A change of access by somebody without the role, or without a `manage` row for that engagement, is
  refused and changes nothing. So is a change by an administrator about themselves, such as ending
  their own exclusion from a document.

## Edge Cases and Error Handling

- **Exclusion added mid-session**: the next call is refused; prior answers stay in the
  owner's transcript.
- **Request names two engagements**: Quoin asks which one; it never picks.

## Constraints and Assumptions

- UMF row rules cannot negate; exclusions rely on the materialized access table (plan,
  "What changed" 2).
- The `related` rule is untested in batten (prototype M1); fallback `via`, then an
  app-side guard.

## Dependencies

- **Other features**: FEAT-003, FEAT-004, FEAT-010.
- **External**: batten CONTRACT-035 (Proposed), BFR-02; UMF row rules.

## Out of Scope

- A per-module grant model as a second provider (FEAT-010, later). Deciding who should be
  excluded from an engagement (organization systems own it).

## Open Questions

- Is a generic resource-entitlement port the right altitude (plan C3)? Owner.
- Is the batch-written access table acceptable for exclusions, or should UMF gain a
  negating rule (plan C6)? Owner.
