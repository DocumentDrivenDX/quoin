---
ddx:
  id: FEAT-012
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

# FEAT-012: Legal workflow catalog

**Status**: Draft
**Feature ID**: FEAT-012
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Legal workflow catalog
**Covered PRD Requirements**: FR-66–71
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

The catalog is the set of legal workflows Quoin ships: declarations, prompts and
eval suites on fabricated data. It carries praxis's catalog forward on Quoin's
mechanism. matter-query is first (prototype M8).

## Ideal Future State

Each in-scope workflow appears in the catalog with its version, passes its eval suite
in CI, and behaves as its praxis counterpart on the same fabricated data.

## Problem Statement

- **Current situation**: praxis ships workflow plug-ins as manifests on its own
  harness, plus workspace-hosted workflows.
- **Pain points**: Their content is tied to praxis's manifest format and harness tools.
- **Desired outcome**: The same content as Quoin agent profiles over FEAT-006 and
  FEAT-007.

## Traceability

praxis-harness origin/main 9ac842eb, `plugins/` and `plugins-hosted/`:

| Workflow | praxis source | Parity |
|----------|---------------|--------|
| General assistant | `plugins/assistant` | Proposed in scope |
| Matter query | `plugins/matter-query` | In scope (prototype) |
| NDA review | `plugins/nda-review-playbook` (with skills) | Proposed in scope |
| Pre-bill review | `plugins/prebill-review` | Proposed in scope |
| Opposing party profile | `plugins/opposing-party-bio` | FEAT-013 |
| Public research | `plugins/public-research` | Proposed in scope |
| Precedent search | `plugins/precedent-search` | With FEAT-011 |
| Hosted data Q&A, trace search | `plugins-hosted/*` | Owner decision |
| Example plug-in | `plugins/example` | Proposed drop (template) |

Owner requirement: OR-1.

## Ownership

- **batten mechanism**: none directly; uses FEAT-005–008 mechanism.
- **Tether mechanism**: engine, states and skills providers.
- **Quoin policy and content**: every prompt, tool list, tier, state, skill and eval
  suite in this catalog.

## Requirements

- **CAT-01**: The general assistant must answer requests that need no matter, with no
  matter tools. (FR-66)
- **CAT-02**: Matter query must list and read documents on the session's matter and
  cite document ids. (FR-67)
- **CAT-03**: NDA review must compare a document against playbook positions and cite
  the position used. (FR-68)
- **CAT-04**: Pre-bill review must review a matter's time entries and invoices. (FR-69)
- **CAT-05**: Public research must never put the client name or a withheld term in a
  query. (FR-70)
- **CAT-06**: Every in-scope workflow must ship an eval suite on fabricated data.
  (FR-71)

### Non-Functional Requirements

- **Hygiene**: Prompts and suites contain no client, firm or person names (OR-5).

## User Stories

None yet.

## Acceptance Criteria

- matter-query: 4 of praxis's 5 eval cases pass on the double; case 4 (`needs_model`)
  is run manually (plan M8).
- Each in-scope workflow's suite runs in CI.

## Edge Cases and Error Handling

- **Workflow asked about a matter not set**: asks for the matter (FEAT-002).

## Constraints and Assumptions

- praxis prompts and suites are rewritten where they contain firm-specific text.

## Dependencies

- **Other features**: FEAT-006, FEAT-007, FEAT-010, FEAT-011, FEAT-016.

## Out of Scope

- New legal workflows beyond parity.

## Open Questions

- Which praxis workflows are in scope for parity and which are dropped? Owner.
