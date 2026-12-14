---
ddx:
  id: ADR-006
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: derived_from
    - id: FEAT-002
      kind: informed_by
    - id: FEAT-003
      kind: informed_by
    - id: FEAT-010
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-008
      kind: informed_by
    - id: ADR-009
      kind: informed_by
    - id: ADR-010
      kind: informed_by
---

# ADR-006: Matter entitlements are a Quoin provider on the batten entitlement port, with a materialized access table as backstop

**Status**: Proposed. Design only; nothing is built.

Depends on: batten CONTRACT-035, ADR-024, ADR-028 (rule matrix), CONTRACT-036 (all Proposed).

## Problem

OR-6 requires per-user authorization: a person reaches a matter's documents only if they are on
the matter team and not behind an ethical wall, deny by default, with typed denials. praxis does
this in one PDP (praxis-harness origin/main 9ac842eb, `praxis/authz.py`, `praxis/entitlements.py`,
`praxis/firm_context_*.py`; praxis ADR-013).

batten authorizes operation × role and app × capability, never person × resource instance, and
allows every operation when no grants are declared
(`packages/batten-local/src/batten/hosting/databricks/identity.py:431-436`). UMF row rules cannot
negate, so "team minus walls" cannot be a row rule alone.

## Decision

We will enforce matter access in two layers.

1. **Port first.** Quoin registers resource kind `matter` (actions `read`, `write`) with batten's
   entitlement port (CONTRACT-035) and supplies the provider. Each matter-scoped operation
   declares its `matter` input. The host calls the provider before invoke and fails closed.
   - Host reasons: `not_entitled`, `entitlement_unavailable`, `resource_required`,
     `outside_scope`.
   - Quoin-registered reasons: `ethical_wall` and others the firm pack needs, within the
     contract's limit (16 slugs).
2. **Row-rule backstop.** Quoin keeps `MatterAccess(login, matter_id)`, written only by the batch
   role. A Quoin hook fills it from matter grants minus ethical walls. `Document` and other
   matter-scoped records use `related(MatterAccess on matter_id, owner(login))`, so a direct read
   returns only permitted rows, walls included.
3. The fill rule, matter resolution and inference, combinability and reason values are Quoin's.
   The record shape, batch write and `related` rule are batten mechanism (ADR-003 refinement 3).
4. Hosts deny by default (`grants: required`, batten ADR-024).
5. Denials are audited with their code and Quoin attributes, never with document text (ADR-010).

## Why We Chose This

### Over app code plus row rules only
Every operation would repeat the check by hand, and a forgotten one is open. The port is
declared per operation and enforced at admission.

### Over the port only
A direct table read, or a future operation that omits its declaration, would bypass walls. The
backstop holds when the port is misdeclared.

### Over a negating UMF row rule
Needs an upstream UMF change (plan C.6) with no date.

## Consequences

**Good**: typed, fail-closed decisions before any data is touched; a storage-level guarantee
that does not depend on operation authors.

**Trade-offs**:
- Two representations of access must agree. A grant or wall change is visible only after the
  access table is recomputed; recompute timing is a Quoin policy value.
- `related` is untested in batten (plan B.4, risk 2). Fallback `via`, then an app-side guard.

**Drift signals to watch**: a matter-scoped operation without a resource declaration; a person
role with write access to `MatterAccess`; a wall honoured by the port but not the table.

## Validation

**Result**: not tested.
**Evidence**: plan M3 and M8 native tests (typed `ethical_wall` from the port while the direct
read returns nothing); batten ADR-028 rule matrix rows 1, 2, 7.

## Open questions

- Is a generic resource-entitlement port the right altitude (plan C.3)?
- Is the batch-written access table acceptable, or should UMF gain a negating rule (plan C.6)?
- Does Quoin's `outside_session_matter` duplicate the host's `outside_scope`?
- Hohfeld per-module grants: a second provider later, or out of parity scope?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 2, B.1 "Enforcement", B.4.
- batten CONTRACT-035, ADR-028 (Proposed).
