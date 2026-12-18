---
ddx:
  id: ADR-009
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: FEAT-003
      kind: informed_by
    - id: FEAT-017
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-006
      kind: informed_by
    - id: ADR-010
      kind: informed_by
---

# ADR-009: Personas are Quoin data over batten roles and groups

**Status**: Proposed. Design only; nothing is built.

Depends on: batten ROADMAP (group admission; batten SD-022, proposed) and the UMF shared-role change,
which FR-19 waits for; batten roster roles and `groupRoles` (exist).

## Problem

praxis separates the persona from the Databricks login (praxis ADR-029): a persona id, a kind
(organization-defined kinds such as analyst, lead and reviewer), a picker, a mapping from groups to kinds, a
runtime-editable identity map with an admin UI, and a staff-directory identifier (praxis-harness origin/main
9ac842eb, `praxis/persona.py`, `praxis/persona_groups.py`). batten has roster roles and
`groupRoles`, but no persona, no switching and no runtime-editable map. Persona kinds are organization
content and fail ADR-003's neutral-app test.

## Decision

1. Persona is a Quoin UMF record (`Person`: persona id, login, kind, staff-directory identifier), with the
   identity map and admin operations in Quoin.
2. batten supplies the verified login, admission by group, and roles. Quoin maps a login to a
   persona and a persona kind to the batten roles it may use. Until admission by group is built,
   batten admits only the people on its roster, fixed at install (FR-19).
3. Switching persona narrows authority, never widens it: the active persona's roles are a subset
   of the login's roles. The request to narrow is a batten mechanism (not yet a record).
4. Entitlements and audit key on the login; the persona kind is an audit attribute (ADR-010).
5. Persona switching is out of the prototype (plan B.1).

## Why We Chose This

### Over persona as a batten identity concept
Kinds, the staff-directory identifier and the organization's group mapping are domain content; a support desk would
not use them. batten already has the generic parts (roles, groups).

### Over roles only, no persona
praxis needs a persona id distinct from the login (shared logins, delegated personas) and an
editable map without a redeploy.

## Consequences

**Good**: batten stays free of organization kinds; the admin can edit the map at runtime.

**Trade-offs**: two layers to keep consistent (login roles and persona kind); a narrowing request
must exist in batten before switching ships.

**Drift signals to watch**: a persona that grants a role its login lacks; an entitlement keyed on
persona id alone.

## Open questions

- Which batten record carries "narrow to a subset of my roles"?
- Should the host admit any verified workspace person with a default role (plan C.5)?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 2 ("Persona"), A.6.
- praxis-harness origin/main 9ac842eb,
  `docs/helix/02-design/adr/ADR-029-a-praxis-persona-is-separate-from-the-databricks-login.md`.
