---
ddx:
  id: ADR-006
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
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

# ADR-006: Engagement entitlements are a Quoin provider on the batten entitlement port, with a materialized access table as backstop

**Status**: Proposed. Design only; nothing is built. batten PR 78 did not adopt the entitlement
port (CONTRACT-035): batten CONTRACT-033 leaves resource rules to the application's `authorize`
hook and row policies. Layer 1 below therefore runs as Quoin code behind that hook unless batten
later adopts a port; the reasons and the two-layer design are unchanged.

Depends on: batten CONTRACT-033 `authorize` hook (Proposed); deny by default and the UMF rule
matrix (plan items, not adopted batten records).

## Problem

OR-6 requires per-user authorization: a person reaches an engagement's documents only if they are on
the engagement team and not behind an exclusion, deny by default, with typed denials. praxis does
this in one PDP (praxis-harness origin/main 9ac842eb, `praxis/authz.py`, `praxis/entitlements.py`,
praxis's organization-context module; praxis ADR-013).

batten authorizes operation × role and app × capability, never person × resource instance, and
allows every operation when no grants are declared
(`packages/batten-local/src/batten/hosting/databricks/identity.py:431-436`). UMF row rules cannot
negate, so "team minus exclusions" cannot be a row rule alone.

## Decision

We will enforce engagement access in two layers.

1. **Port first.** Quoin registers resource kind `engagement` (actions `read`, `write`) with batten's
   entitlement port (CONTRACT-035) and supplies the provider. Each engagement-scoped operation
   declares its `engagement` input. The host calls the provider before invoke and fails closed.
   - Host reasons: `not_entitled`, `entitlement_unavailable`, `resource_required`,
     `outside_scope`.
   - Quoin-registered reasons: `exclusion` and others the organization pack needs, within the
     contract's limit (16 slugs).
2. **Row-rule backstop.** Quoin keeps `EngagementAccess(login, engagement_id)`, written only by the batch
   role. A Quoin hook fills it from engagement grants minus exclusions. `Document` and other
   engagement-scoped records use `related(EngagementAccess on engagement_id, owner(login))`, so a direct read
   returns only permitted rows, exclusions included.
3. The fill rule, engagement resolution and inference, combinability and reason values are Quoin's.
   The record shape, batch write and `related` rule are batten mechanism (ADR-003 refinement 3).
4. Hosts deny by default (`grants: required`, batten ADR-024).
5. Denials are audited with their code and Quoin attributes, never with document text (ADR-010).

## Why We Chose This

### Over app code plus row rules only
Every operation would repeat the check by hand, and a forgotten one is open. The port is
declared per operation and enforced at admission.

### Over the port only
A direct table read, or a future operation that omits its declaration, would bypass exclusions. The
backstop holds when the port is misdeclared.

### Over a negating UMF row rule
Needs an upstream UMF change (plan C.6) with no date.

## Consequences

**Good**: typed, fail-closed decisions before any data is touched; a storage-level guarantee
that does not depend on operation authors.

**Trade-offs**:
- Two representations of access must agree. A grant or exclusion change is visible only after the
  access table is recomputed; recompute timing is a Quoin policy value.
- `related` is untested in batten (plan B.4, risk 2). Fallback `via`, then an app-side guard.

**Drift signals to watch**: an engagement-scoped operation without a resource declaration; a person
role with write access to `EngagementAccess`; an exclusion honoured by the port but not the table.

## Validation

**Result**: not tested.
**Evidence**: plan M3 and M8 native tests (typed `exclusion` from the port while the direct
read returns nothing); batten ADR-028 rule matrix rows 1, 2, 7.

## Open questions

- Is a generic resource-entitlement port the right altitude (plan C.3)?
- Is the batch-written access table acceptable, or should UMF gain a negating rule (plan C.6)?
- Does Quoin's `outside_session_engagement` duplicate the host's `outside_scope`?
- per-module grant model: a second provider later, or out of parity scope?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 2, B.1 "Enforcement", B.4.
- batten CONTRACT-035, ADR-028 (Proposed).
