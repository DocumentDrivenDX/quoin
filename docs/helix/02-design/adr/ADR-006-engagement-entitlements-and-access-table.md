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

# ADR-006: Engagement entitlements use batten's resource authorization port with Quoin policy data, and a materialized access table as backstop

**Status**: Proposed. Design only; nothing is built. Owner direction (2026-12-14): entitlements
are a batten concept, not Quoin code. The port is batten feature request BFR-01 (a request is
being drafted for batten); until batten adopts it, FEAT-002's enforcement is open.

Depends on: batten feature request BFR-01 (resource authorization port) and BFR-02 (row-rule
qualification); batten ROADMAP (deny by default, group admission); batten CONTRACT-033 (audit
frames, policy composition).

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

1. **Port first.** batten's resource authorization port (BFR-01) decides person × engagement
   before every invoke and fails closed. Quoin consumes it: it registers resource kind
   `engagement` (actions `read`, `write`), declares the `engagement` input on each engagement-scoped
   operation, and supplies **policy data**: engagement teams and exclusions as records the port
   reads. Quoin writes no decision code.
   - Port reasons: `not_entitled`, `entitlement_unavailable`, `resource_required`,
     `outside_scope`.
   - Quoin-registered reasons: `exclusion` and any others the organization pack needs.
2. **Row-rule backstop.** Quoin keeps `EngagementAccess(login, engagement_id)`, written only by the batch
   role. A Quoin hook fills it from engagement grants minus exclusions. `Document` and other
   engagement-scoped records use `related(EngagementAccess on engagement_id, owner(login))`, so a direct read
   returns only permitted rows, exclusions included.
3. The policy data, the fill rule, engagement resolution and inference, combinability and reason
   values are Quoin's. The port, the record shape, the batch write and the `related` rule are
   batten mechanism (ADR-003 refinement 3).
4. Hosts deny by default (`grants: required`, batten ROADMAP (deny by default, group admission)).
5. Denials are audited with their code and Quoin attributes, never with document text (ADR-010).

## Why We Chose This

### Over Quoin code behind the CONTRACT-033 `authorize` hook
The hook runs only for agent tool calls, so non-agent operations would need a second copy of
the check, and every other batten application with resource-level access would build its own.
The owner wants one batten mechanism that Quoin feeds with data.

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
read returns nothing); batten feature request BFR-02 rule matrix rows 1, 2, 7.

## Open questions

- Answered (owner, 2026-12-14): entitlements are a batten concept (BFR-01).
- What policy-data shape does BFR-01 accept (records the port reads, or a provider the app
  registers)? Settled in the batten request.
- Is the batch-written access table acceptable, or should UMF gain a negating rule (plan C.6)?
- Does Quoin's `outside_session_engagement` duplicate the host's `outside_scope`?
- per-module grant model: a second provider later, or out of parity scope?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 2, B.1 "Enforcement", B.4.
- batten feature request BFR-01, BFR-02.
