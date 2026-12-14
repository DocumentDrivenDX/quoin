---
ddx:
  id: ADR-001
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: TA-001
      kind: informed_by
    - id: FEAT-003
      kind: informed_by
    - id: FEAT-007
      kind: informed_by
    - id: FEAT-018
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-005
      kind: informed_by
---

# ADR-001: Build Quoin on the batten host contract

**Status**: Accepted. Owner-directed 2026-12-14. Design only; nothing is built.

## Problem

praxis-harness is its own application platform. It parses proxy identity, runs its own PDP,
queue, scheduler, plug-in SDK with a UMF-to-PostgreSQL emitter, packaging, frame UI and sandboxed
workers (praxis ADR-089, ADR-090; praxis CONTRACT-033 frames, CONTRACT-034 schedules). The gap
analysis found that this overlaps batten almost item for item, and that until one platform is
chosen per concern "every port is a guess" (gap analysis, blocker 6).

Owner requirement OR-3 says Quoin uses the batten stack instead of ad hoc functionality.

## Decision

We will build Quoin as a batten application. Quoin declares records, operations, capability
requirements, agent profiles and policy values, and consumes host capabilities through batten's
public host API (batten CONTRACT-001) and the capability contracts the architecture lists.

1. Quoin builds no host, identity parser, PDP mechanism, ledger, secret store, job queue,
   scheduler, packaging tool, worker sandbox or frame transport of its own.
2. Where batten lacks a mechanism Quoin needs, the gap is closed by a batten record that passes
   the neutral-app test (ADR-003), not by Quoin code. Interim Quoin code is allowed only where
   ADR-007 names an interim rule.
3. Quoin runs on two batten host profiles: the local host for development and the prototype,
   and the `embedded` profile on Databricks for production (ADR-005).

## Why We Chose This

### Over continuing praxis-harness as its own platform
Two platforms double the maintenance of identity, jobs, packaging and UI transport, and praxis's
copies lack batten's verified identity (SCIM `Me` check), permission ledger and idempotent
operations (gap analysis, section 2).

### Over a standalone UMF-only batten app
The standalone Databricks host serves one UMF release on fixed routes
(`packages/batten-local/src/batten/hosting/databricks/__main__.py:154-171`). Quoin needs its own
ASGI root, SPA, CSP and streaming routes. Embedded mode keeps those while borrowing batten
capabilities (ADR-005).

## Consequences

**Good**: identity, ledger, secrets, operations, stores and jobs are qualified once in batten.
Quoin's code shrinks to domain policy and content.

**Trade-offs**: Quoin's schedule depends on batten records that are Proposed (ADR-022,
CONTRACT-032, CONTRACT-033, the CONTRACT-024 amendment), on batten ROADMAP items and on the
batten feature requests BFR-01 to BFR-11 (architecture, Batten dependency register). Batten's acceptance criteria and neutral-app test gate features Quoin wants.

**Drift signals to watch**:
- a Quoin module that parses proxy headers, signs tokens or keeps its own queue;
- a Quoin operation reachable without passing the batten gate;
- a batten change request that names an engagement, exclusion or persona kind.

## Assumptions

- The batten records Quoin depends on are accepted roughly as drafted. A rejection moves that
  concern into a Quoin ADR.

## Sources

- batten docs/helix/gap-analysis-praxis-on-batten.md (draft): summary, blocker 6, option A.
- batten docs/helix/plan-praxis-on-batten.md (draft): A.1, A.3.
- praxis-harness origin/main 9ac842eb, `docs/helix/02-design/adr/ADR-089-*.md`, `ADR-090-*.md`.
