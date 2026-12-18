---
ddx:
  id: ADR-005
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: TA-001
      kind: informed_by
    - id: FEAT-005
      kind: informed_by
    - id: FEAT-015
      kind: informed_by
    - id: FEAT-017
      kind: informed_by
    - id: FEAT-018
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-008
      kind: informed_by
    - id: ADR-011
      kind: informed_by
---

# ADR-005: Deploy embedded on Databricks; prototype on the local PostgreSQL host

**Status**: Proposed. The prototype runs on the local host (decision 2). Batten's embedded Databricks
host is built and cannot serve Quoin's own operations yet, so decision 1 is not built; the
[deployment checklist](../../05-deploy/deployment-checklist.md) lists what is missing.

Depends on: batten CONTRACT-004 (`embedded` mode named, not built), ROADMAP (generic host profiles, `embedded`), ROADMAP (readiness, CONTRACT-001),
BFR-05, CONTRACT-035 rule 7, ROADMAP (group admission).

## Problem

OR-2 requires Quoin to deploy as a batten app. The organization's data, models and governance are on
Databricks: the Apps OBO token, AI Gateway tiers and inference tables, UC governance, volumes,
Vector Search. batten's strongest qualified tier is local PostgreSQL; its Databricks host serves
one UMF release on fixed routes and cannot host an app with its own SPA and streaming routes
(`packages/batten-local/src/batten/hosting/databricks/__main__.py:154-171`).

## Decision

1. **Production**: Quoin runs as a Databricks App. Quoin's ASGI app is the root; it opens one
   batten host in ROADMAP (generic host profiles, `embedded`) `embedded` mode in its lifespan and receives identity gate, ledger,
   governed data, stores, jobs and model capabilities as objects. Database: Lakebase PostgreSQL.
2. **Development and prototype**: the batten local host on pgserver PostgreSQL 18, loopback
   only, with model doubles. The prototype scope is plan B.1 (no Databricks, OBO, MCP, workers,
   uploads, vector search, persona switching, schedules).
3. Quoin serves its own UI (first the authored pages of FEAT-017, later an SPA), CSP, deep links, `/health` and `/ready`; readiness aggregates
   batten's probe registry (ROADMAP (readiness, CONTRACT-001)) with Quoin's model probes. MCP probes are added only
   if BFR-06 (deferred) is reopened.
4. The App never migrates. A provisioning identity installs Quoin's schema and batten's before a
   deploy (this answers plan C.7).
5. Environment layers, bundle targets and preview databases are operator and CI tooling, not
   runtime (ADR-003 refinement 5).

## Why We Chose This

### Over rebuilding on Cloudflare Workers (gap analysis option B)
Almost nothing exists: no Workers host, identity, jobs, realtime or vector provider, and no
qualified run. Workers rules out processes and long SSE turns, and loses the Apps OBO token and
UC row enforcement, so every engagement decision becomes app-only policy.

### Over self-hosted PostgreSQL as production (option C)
The local factory refuses non-loopback origins and is not a production host. It is where the
prototype runs.

### Over the standalone batten Databricks host
Fixed routes for one UMF release; no app SPA, CSP or streaming route.

## Consequences

**Good**: Quoin keeps every Databricks-only governance feature; batten's gains arrive
incrementally; the prototype runs in CI on batten's strongest tier.

**Trade-offs**:
- Stage 3 needs unbuilt batten work: ROADMAP (generic host profiles, `embedded`), ROADMAP (readiness, CONTRACT-001), group admission, BFR-05
  and model OBO. The first deployment does not wait for group admission: it has two named people,
  fixed at install, and invented data (FR-19).
- UMF `HostedTables` install is refused on Lakebase today (an open UMF issue). It does not block
  the prototype; it blocks the same model in Stage 3.
- Provisional turn text is visible only in the owning process. Several App instances need sticky
  routing or a relay.

**Drift signals to watch**: Databricks-specific code in a module the local host also loads;
batten reading environment variables in embedded mode; a production deploy on the local factory.

## Open questions

- Admission and defaults (plan C.5): should the host admit any verified workspace person with a
  default role, and should `grants: required` be the default now or on a new profile version?
- RTO, RPO and instance count for production are not set.

## Sources

- batten docs/helix/gap-analysis-praxis-on-batten.md (draft): options A-C, staged path.
- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 6, B.1, B.5, C.5, C.7.
- batten ROADMAP (generic host profiles, `embedded`).
