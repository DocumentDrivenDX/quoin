---
ddx:
  id: FEAT-003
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

# FEAT-003: Identity, personas and authorization

**Status**: Draft
**Feature ID**: FEAT-003
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Identity, personas and authorization
**Covered PRD Requirements**: FR-15–20
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Quoin takes the principal from the batten host's verified identity, maps it to a
organization persona and authorizes every workflow run, tool call, retrieval and model call
through one deny-by-default decision point.

## Ideal Future State

An analyst signs in through the organization's workspace and Quoin shows who it takes them
to be: login, persona kind, groups. An operator changes a person's persona kind in
the admin screen and the next call uses it; the change is in the audit record. An
operation nobody granted is refused with a typed reason.

## Problem Statement

- **Current situation**: praxis parses proxy headers itself and holds the OBO token
  per request; batten verifies identity but admits only rostered people and allows
  every operation when no grants are declared.
- **Pain points**: Two identity paths; batten's default is the opposite of praxis's
  deny-by-default requirement (praxis SEC-003).
- **Desired outcome**: batten identity and admission; Quoin personas as data.

## Traceability

- praxis FEAT-001 (Identity area); praxis security requirement SEC-003; ADR-011
  (apps-proxy identity), ADR-012 (on-behalf-of).
- praxis modules: `identity.py`, `user_token.py`, `token_scopes.py`, `persona.py`,
  `persona_groups.py`, `authz.py`; admin identities route (praxis-harness origin/main
  9ac842eb).
- Owner requirements: OR-1, OR-3, OR-6.

## Ownership

- **batten mechanism**: request gate, token verification, token vault, group admission
  and default role, deny by default (batten CONTRACT-035 rule 7), group admission (batten ROADMAP), delegated person
  credentials (batten feature request BFR-05), ledger and secrets (exist).
- **Tether mechanism**: none.
- **Quoin policy and content**: persona tables, kinds, picker, identity map, staff-directory
  link, admin UI (ADR-009).

## Requirements

#### Identity
- **IDN-01**: The principal must come from the host's verified identity; Quoin must
  not parse identity headers. (FR-15)
- **IDN-02**: A person must be able to see their login, persona and kind, and groups.
  (FR-16)

#### Personas
- **IDN-03**: Persona kinds must be organization data, not code. (FR-16)
- **IDN-04**: An operator must be able to edit the identity map at run time; each
  change must be audited and apply at the next call. (FR-17)
- **IDN-05**: A person may narrow to a declared subset of their roles; narrowing can
  never widen. (FR-20)

#### Authorization
- **IDN-06**: One decision point must authorize every workflow run, tool call,
  retrieval and model call. (FR-18)
- **IDN-07**: Anything not granted must be denied, including operations with no
  declared grants. (FR-18)
- **IDN-08**: Admission must follow operator settings for groups and default role.
  (FR-19) Waits for batten SD-022 and the UMF shared-role change, as FR-19 says. Until then the
  host admits only the people on its roster, who are fixed at install.

### Non-Functional Requirements

- **Security**: A test fails if the host reverts to allow-by-default (plan B.4 risk 6).

## User Stories

None yet.

## Acceptance Criteria

- An operation with no grant under required grants is denied with a typed reason.
- A person outside admitted groups is refused before any Quoin code runs. Until IDN-08 is built:
  a person who is not on the roster.
- An identity-map change applies at the next call and appears in the audit record.
- The "who am I" view matches the persona the decision point used.

## Edge Cases and Error Handling

- **Persona missing for an admitted login**: default role applies; engagement work is
  refused until mapped.
- **Token scope changed on the platform**: a diagnostic names the missing scope.

## Constraints and Assumptions

- Local host uses explicit fabricated identities only.

## Dependencies

- **Other features**: FEAT-004, FEAT-017 (admin UI).
- **External**: batten CONTRACT-035 rule 7, batten ROADMAP (group admission; batten SD-022,
  proposed), BFR-05; batten identity (exists). The UMF shared-role change, for IDN-08.

## Out of Scope

- An identity provider of Quoin's own. Organization HR or staff-directory systems.

## Open Questions

- Admit any verified workspace person with a default role; make required grants the
  default now or on a new profile version (plan C5)? Owner.
