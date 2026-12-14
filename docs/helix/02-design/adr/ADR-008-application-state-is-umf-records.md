---
ddx:
  id: ADR-008
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: FEAT-001
      kind: informed_by
    - id: FEAT-002
      kind: informed_by
    - id: FEAT-009
      kind: informed_by
    - id: ADR-002
      kind: informed_by
    - id: ADR-005
      kind: informed_by
    - id: ADR-006
      kind: informed_by
---

# ADR-008: Application state is UMF records; agent coordination is Tether's journal

**Status**: Proposed. Design only; nothing is built.

Depends on: batten ADR-028, ADR-021, CONTRACT-033, CONTRACT-040 schema coexistence rules
(Proposed); Tether CONTRACT-003 (built).

## Problem

praxis keeps about 20 raw-SQL core tables (sessions, turns, messages, jobs, turn events,
artifacts) with `jsonb`, generated columns, advisory locks and `SKIP LOCKED`
(praxis-harness origin/main 9ac842eb, `praxis/migrations/versions/0001..0017`). batten's
`TablePort` runs declared UMF operations only. Raw SQL beside batten means two migration paths,
two role sets and state no row policy or operation audit covers.

UMF 0.10.18 has `jsonb` and the row rules `memberOf`, `memberOfRole`, `via` and `related`; batten
tests only `owner`, `any` and `deny`.

## Decision

1. **Domain state is UMF records in Quoin's application schema**: `Person`, `Engagement`,
   `EngagementGrant`, `Exclusion`, `EngagementAccess`, `Document`, `Session` (owner, workflow, engagement
   set once), artifacts, annotations, per-person rate windows. Open shapes use `jsonb`. Row rules:
   `owner`, `via` for child records, `related` for engagement-scoped records (ADR-006). Writes are
   declared operations with idempotent keys.
2. **Turn coordination is Tether's store**: turn lease, turn journal with follow and replay,
   pending approvals, in the schema batten binds for it (`batten_agent`, CONTRACT-033), owned
   under batten ADR-021. Quoin's `Session` record holds the reference; Quoin reads turn history
   through `batten.agent/1`, never by SQL.
3. **Raw SQL is an interim only**: in Stage 3 embedded mode, praxis's existing tables may coexist
   under CONTRACT-040's rules while they move to records. No new raw table is added.
4. **Prove the rules first**: batten ADR-028's rule matrix must pass before Quoin relies on
   `related`, `via` or `jsonb`.

## Why We Chose This

### Over keeping praxis's raw-SQL schema
It is the second migration path and role set OR-3 removes, and it keeps praxis's advisory-lock
turn lock that Tether replaces.

### Over a batten `agent_sessions` store
Tether's store already has the lease and journal; a batten copy would be a second owner of turn
state (plan, departure from the persistence slice).

## Consequences

**Good**: row policy and operation audit cover all domain state; one migration path through the
provisioning identity.

**Trade-offs**: untested rules (`related`, `via`, `jsonb`) carry risk until the matrix passes.
Reading messages for search or export needs the agent capability, not a join.

**Drift signals to watch**: a Quoin migration creating a non-UMF table; a Quoin query against
`batten_agent`; a turn lock outside Tether.

## Open questions

- Messages: batten ADR-028 decision 1 lists messages as application records, while the plan's
  data model keeps message state in Tether's journal and Tether ADR-018 makes the journal the
  conversation's authority. Which holds the message a person reads back?
- Migrations (plan C.7): does Quoin migrate its interim schema at startup in Stage 3?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): "What changed" item 2, A.2 table 4, B.1.
- batten ADR-028 (Proposed); Tether ADR-018.
