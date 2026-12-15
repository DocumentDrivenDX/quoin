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

# FEAT-010: Organization context on UMF

**Status**: Draft
**Feature ID**: FEAT-010
**Priority**: P0 (FR-59 grant-model pack: P2)
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Organization context on UMF
**Covered PRD Requirements**: FR-55–60
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

The organization context Quoin reads on every call (clients, engagements, teams, exclusions, documents,
personas and grants) is defined once as UMF records. The same definitions generate the
local and deployed stores, and interactive operations read them as the signed-in person.

## Ideal Future State

An analyst sees the same fabricated engagements on a laptop and in a deployed preview.
A developer adds a column by editing the record definition, and a check fails when a
generated store disagrees. An organization can later supply its own provider of the same
records without Quoin's reads changing.

## Problem Statement

- **Current situation**: praxis carries the organization pack in a fabricated-data plugin as a
  dataset component and generates PostgreSQL DDL with its own UMF emitter.
- **Pain points**: Two UMF-to-PostgreSQL paths (praxis's emitter and batten's
  `umf_postgres`).
- **Desired outcome**: One path through batten's UMF binding; Quoin owns the pack.

## Traceability

- praxis FEAT-012 Governed organization context; praxis ADR-069, ADR-070, ADR-071; ADR-056
  (example tables).
- praxis sources: praxis's fabricated organization-data plug-in (fabricated rows), its per-module grant-model catalog
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: UMF record install and access on PostgreSQL and Lakebase,
  row rules, governed reads with named statements (batten feature request BFR-11).
- **Tether mechanism**: none.
- **Quoin policy and content**: the organization pack, fabricated
  seed, which parameter (`engagement`) is required on each statement (ADR-008).
- **Upstream**: UMF; releases of the grant-model pack.

## Requirements

- **FCX-01**: Each organization-context entity must be defined once as a UMF record. (FR-55)
- **FCX-02**: Local and deployed stores must be generated from the same definitions; a
  check must fail on drift. (FR-56)
- **FCX-03**: Interactive reads must run as the signed-in person, and no job may read organization
  context through governed data; Quoin must keep no copy in its
  own state. (FR-57)
- **FCX-04**: Named, engagement-bound statements must be offered as tools bound to the
  session's engagement. (FR-58)
- **FCX-05**: The per-module grant model must be a second pack pinned to a release. (FR-59)
- **FCX-06**: The seed must cover several engagements, an exclusion that removes a team member, every
  persona kind, empty and large engagements, using only fabricated names. (FR-60)

### Non-Functional Requirements

- **Security**: No real client, engagement or person names in definitions or seed (OR-5).

## User Stories

None yet.

## Acceptance Criteria

- Init on the local host loads the seed; row counts match the seed manifest.
- A statement tool called with another engagement id is refused.
- Editing a definition without regenerating fails the drift check.

## Edge Cases and Error Handling

- **Organization provider missing a required record**: entitlement fails closed (FEAT-002).

## Constraints and Assumptions

- UMF tables cannot install on Lakebase until an upstream UMF fix lands; local first.
- Seed ids may reuse praxis's fabricated ids (for example `m-sandbox`).

## Dependencies

- **Other features**: FEAT-002, FEAT-003.
- **External**: UMF 0.10.18; batten UMF binding; batten feature request BFR-11.
- **Entitlements**: engagement-bound statements declare resource `engagement` with action
  `read` (ADR-006 decision 2).

## Out of Scope

- Loading real organization data; integration with practice-management systems.

## Open Questions

- Does praxis's UMF emitter move upstream to UMF/Weft, and who owns the lift
  (plan C10)? Owner.
