---
ddx:
  id: FEAT-010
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

# FEAT-010: Firm context on UMF

**Status**: Draft
**Feature ID**: FEAT-010
**Priority**: P0 (FR-59 Hohfeld pack: P2)
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Firm context on UMF
**Covered PRD Requirements**: FR-55–60
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

The firm context Quoin reads on every call (clients, matters, teams, walls, documents,
time entries, invoices, playbook positions, personas and grants) is defined once as
UMF records that extend UMF's public legal pack. The same definitions generate the
local and deployed stores, and Quoin reads them as the signed-in person.

## Ideal Future State

A fee-earner sees the same fabricated matters on a laptop and in a deployed preview.
A developer adds a column by editing the record definition, and a check fails when a
generated store disagrees. A firm can later supply its own provider of the same
records without Quoin's reads changing.

## Problem Statement

- **Current situation**: praxis carries the firm pack in its legal-firm plugin as a
  dataset component and generates PostgreSQL DDL with its own UMF emitter.
- **Pain points**: Two UMF-to-PostgreSQL paths (praxis's emitter and batten's
  `umf_postgres`).
- **Desired outcome**: One path through batten's UMF binding; Quoin owns the pack.

## Traceability

- praxis FEAT-012 Governed firm context; praxis ADR-069, ADR-070, ADR-071; ADR-056
  (example tables).
- praxis sources: `plugins/legal-firm/` (fabricated rows), the Hohfeld catalog module
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: UMF record install and access on PostgreSQL and Lakebase,
  row rules, governed reads with named statements (batten CONTRACT-017 v2, Proposed).
- **Tether mechanism**: none.
- **Quoin policy and content**: the firm pack extending UMF's legal pack, fabricated
  seed, which parameter (`matter`) is required on each statement (ADR-008).
- **Upstream**: UMF legal pack; Hohfeld releases.

## Requirements

- **FCX-01**: Each firm-context entity must be defined once, extending UMF's legal pack
  unchanged. (FR-55)
- **FCX-02**: Local and deployed stores must be generated from the same definitions; a
  check must fail on drift. (FR-56)
- **FCX-03**: Reads must run as the signed-in person; Quoin must keep no copy in its
  own state. (FR-57)
- **FCX-04**: Named, matter-bound statements must be offered as tools bound to the
  session's matter. (FR-58)
- **FCX-05**: The Hohfeld catalog must be a second pack pinned to a release. (FR-59)
- **FCX-06**: The seed must cover several matters, a wall, a lateral hire, every
  persona kind, empty and large matters, using only fabricated names. (FR-60)

### Non-Functional Requirements

- **Security**: No real client, matter or person names in definitions or seed (OR-5).

## User Stories

None yet.

## Acceptance Criteria

- Init on the local host loads the seed; row counts match the seed manifest.
- A statement tool called with another matter id is refused.
- Editing a definition without regenerating fails the drift check.

## Edge Cases and Error Handling

- **Firm provider missing a required record**: entitlement fails closed (FEAT-002).

## Constraints and Assumptions

- UMF tables cannot install on Lakebase until an upstream UMF fix lands; local first.
- Seed ids may reuse praxis's fabricated ids (for example `m-sandbox`).

## Dependencies

- **Other features**: FEAT-002, FEAT-003.
- **External**: UMF 0.10.18; batten UMF binding; batten CONTRACT-017 v2 (Proposed).

## Out of Scope

- Loading real firm data; integration with practice-management systems.

## Open Questions

- Does praxis's UMF emitter move upstream to UMF/Weft, and who owns the lift
  (plan C10)? Owner.
