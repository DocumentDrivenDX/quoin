---
ddx:
  id: FEAT-013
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

# FEAT-013: Party research

**Status**: Draft
**Feature ID**: FEAT-013
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Party research
**Covered PRD Requirements**: FR-72–76
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

A fee-earner attaches a matter's documents; the workflow proposes the opposing
counsel named in them; the person confirms who to research and which terms to
withhold; only then does public research open. The result is one sourced profile per
lawyer, assembled into one document that saves as a PDF.

## Ideal Future State

The assistant finds two lawyers in a fabricated complaint. The person unticks one,
adds a withheld term and approves. Research runs, rejects a namesake, and ends with
one document listing each lawyer as Found or Not found, with every statement sourced.

## Problem Statement

- **Current situation**: praxis implements this as a stateful workflow with a
  harness-held research record and person-approved calls.
- **Pain points**: The record, approvals and states are praxis harness code.
- **Desired outcome**: The same behavior from Quoin content on Tether approvals and
  states.

## Traceability

- praxis FEAT-008 Party research (FR-36–40 there); praxis ADR-059, ADR-060, ADR-061,
  ADR-062, ADR-063.
- praxis source: `plugins/opposing-party-bio/` with its state prompts (praxis-harness
  origin/main 9ac842eb).
- Owner requirement: OR-1.

## Ownership

- **batten mechanism**: egress for web search; document downloads.
- **Tether mechanism**: approvals with narrowed arguments; state hooks.
- **Quoin policy and content**: the research record, states, prompts, the withheld-term
  rule, profile shape.

## Requirements

- **PTY-01**: The workflow must propose counsel from attachments; the person must
  confirm the list and the withheld terms. (FR-72)
- **PTY-02**: Public search must be unavailable until confirmation and must never
  include a withheld term or the client. (FR-73)
- **PTY-03**: Each profile statement must name its source. (FR-74)
- **PTY-04**: The session must produce one document that saves as a PDF. (FR-75)
- **PTY-05**: The person must see Found or Not found per lawyer. (FR-76)

### Non-Functional Requirements

- **Security**: The withheld-term check runs in the tool gate, not only in the prompt.

## User Stories

None yet.

## Acceptance Criteria

- A search call before confirmation is refused.
- A query containing a withheld term is refused with a typed reason.
- The final document lists every confirmed lawyer with a status.

## Edge Cases and Error Handling

- **No lawyer found in attachments**: the person can add one or start over.

## Constraints and Assumptions

- Fixtures use fabricated lawyers and firms only.

## Dependencies

- **Other features**: FEAT-007, FEAT-009, FEAT-011, FEAT-012.

## Out of Scope

- Paid people-search providers.

## Open Questions

- In scope for parity? (owner decision on the workflow list).
