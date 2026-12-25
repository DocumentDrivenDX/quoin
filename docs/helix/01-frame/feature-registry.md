---
ddx:
  id: quoin.feature-registry
  type: feature-registry
  activity: frame
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
---

# Feature registry

**Status**: Draft
**Last Updated**: 2026-12-14

## Active Features

Praxis sources are praxis-harness origin/main 9ac842eb. Owner for every feature:
Erik LaBianca.

| ID | Name | Description | Priority | PRD | Praxis source | Owner reqs |
|----|------|-------------|----------|-----|---------------|------------|
| FEAT-001 | Governed sessions and streamed turns | Owner-scoped durable sessions, one turn at a time, streamed and followable turns on Tether. | P0 | FR-1–8 | praxis FEAT-001; harness, turn loop, stream and watch routes | OR-1, OR-4 |
| FEAT-002 | Engagements and resource entitlements | Engagement inference, team members minus exclusions, fail closed, typed reasons, engagement lock, storage backstop. | P0 | FR-9–14 | praxis FEAT-001, FEAT-012, ADR-013, ADR-020; engagements, entitlements, engagement lock | OR-1, OR-6 |
| FEAT-003 | Identity, personas and authorization | Host identity, personas over batten roles, identity map, one deny-by-default decision point. | P0 | FR-15–20 | persona, identity map, authz decision point (SEC-003) | OR-1, OR-3, OR-6 |
| FEAT-004 | Audit and observability | Complete text-free audit record in the host's append-only table; completeness check. | P0 | FR-21–26 | audit, tracing; ADR-002, ADR-012 | OR-1, OR-3, OR-6 |
| FEAT-005 | Model access through batten | Tiers as batten aliases, streaming with tools, caller identity, per-person budgets, doubles. | P0 | FR-27–31 | model, gateway modules, tiers, OBO, plugin model port | OR-1, OR-3 |
| FEAT-006 | Workflow plug-ins and registry | Workflow declarations, pins, routing, states, skills, injection scan, author checks. | P0 | FR-32–39 | praxis FEAT-002; workflows, manifests, routing, ADR-063, skills, scan | OR-1, OR-4 |
| FEAT-007 | Tools as operations and confirmations | Tools are gated operations; typed denials; approvals; tool switches; web tools. | P0 | FR-40–45 | tool runner, confirmation (ADR-060), plugin operations | OR-1, OR-3 |
| FEAT-008 | MCP tool sources and sandboxed workers | Operator-listed tool servers, OBO hosted servers, sandboxed plug-in workers. MCP is deferred (BFR-06); workers stay in Stage 4. | P1 | FR-46–50 | MCP modules, server sandbox, plugin process and broker | OR-1, OR-3 |
| FEAT-009 | Artifacts | Versioned documents in a pane, session- and engagement-scoped, safe rendering. | P1 | FR-51–54 | praxis FEAT-007 | OR-1 |
| FEAT-010 | Organization context on UMF | Organization entities as UMF records extending the domain pack; person reads; engagement-bound statements. | P0 | FR-55–60 | praxis FEAT-012; the fabricated organization-data plug-in, UMF records, grant-model pack | OR-1, OR-3 |
| FEAT-011 | Document corpus and retrieval | Attachments, extraction, chunks, keyword and semantic search, organization corpus. | P1 | FR-61–65 | docproc, chunks, vector search, ADR-064, ADR-065 | OR-1, OR-3 |
| FEAT-012 | Workflow catalog | Three general business workflows declared as batten agent workflows (CONTRACT-033) with states, facts, tool subsets, prompts and eval suites. | P1 | FR-66–71 | praxis document-query workflow (CAP-093); industry-specific workflows not carried | OR-1, OR-7 |
| FEAT-013 | Company research workflow | Confirm the subject, then state-gated web research, archived sources, verified citations, internal and shareable brief. | P1 | FR-72–76 | praxis FEAT-008 confirm-then-research pattern | OR-1, OR-7 |
| FEAT-014 | Topic watch workflow | Define and confirm a watch on public sources; scheduled collection; findings; one alert per item; coverage. | P1 | FR-77–82 | praxis FEAT-009 monitoring pipeline | OR-1, OR-7 |
| FEAT-015 | Background jobs and schedules | Jobs and schedules on the platform scheduler, run as the application's batch identity; no job acts as a person. | P1 | FR-83–88 | ADR-036 queue, ADR-087 clock, praxis CONTRACT-034 schedules, ADR-083 | OR-1, OR-3 |
| FEAT-016 | Evaluation and grading | JSONL eval suites in CI on doubles; graders; recorded results. | P0 | FR-89–92 | graders, workflow evals, evals.jsonl suites | OR-1, OR-4 |
| FEAT-017 | Web application and frames | First UI on the approval-desk pattern with Tether's browser packages: turn view, PDF viewer, admin UI, CSP. SPA shell and frames later (BFR-10 deferred). | P1 | FR-93–99 | frontend SPA, praxis CONTRACT-033 frames, PDF viewer, admin UI | OR-1, OR-3 |
| FEAT-018 | Deployment on batten hosts | Local PostgreSQL host, embedded Databricks profile, readiness, settings, migrations. | P0 | FR-100–106 | bundle targets, settings layers, health and ready, previews | OR-2, OR-3 |

praxis FEAT-011 (plugin SDK) is not a Quoin feature. It retires into batten
composition, packaging and workers (plan A.4; ADR-007). FEAT-006 and FEAT-018 keep the
parts Quoin owns.

## Product Lifecycle

None released. Parity dispositions per praxis capability live in SD-001.

## Dependencies

| Feature | Depends On | Type | Notes |
|---------|------------|------|-------|
| FEAT-001 | FEAT-003, FEAT-004, FEAT-005, FEAT-006 | Required | A turn needs a principal, audit, a model and a workflow. |
| FEAT-002 | FEAT-003, FEAT-010 | Required | Entitlement reads persona and organization context. |
| FEAT-004 | FEAT-003 | Required | Records carry principal and persona kind. |
| FEAT-006 | FEAT-007 | Required | Workflows name tools that are operations. |
| FEAT-007 | FEAT-002, FEAT-003, FEAT-004 | Required | Each tool call is authorized, engagement-checked and audited. |
| FEAT-008 | FEAT-007 | Required | Server tools take the operation gates. |
| FEAT-009 | FEAT-001 | Required | Artifacts belong to a session. |
| FEAT-011 | FEAT-002, FEAT-007 | Required | Retrieval is engagement-scoped and exposed as tools. |
| FEAT-012 | FEAT-002, FEAT-006, FEAT-007, FEAT-016 | Required | Workflows need entitlements, the registry, tools and evals. |
| FEAT-013 | FEAT-007, FEAT-009, FEAT-011, FEAT-012 | Required | Approvals, the brief artifact, archived sources and the catalog declaration. |
| FEAT-014 | FEAT-009, FEAT-011, FEAT-015, FEAT-017 | Required | Findings, collected items, collection jobs and schedules, and browse screens. |
| FEAT-015 | FEAT-003, FEAT-004 | Required | Jobs run as the batch identity, check the owner is active, and are audited. |
| FEAT-016 | FEAT-005, FEAT-006 | Required | Suites run workflows on doubles. |
| FEAT-017 | FEAT-001, FEAT-007 | Required | Turn view and approval prompts. |
| FEAT-018 | none | — | Hosts every other feature. |

## Relevant References

[Product vision](../00-discover/product-vision.md),
[technology assessment](../00-discover/technology-assessment-TA-001-batten-and-tether.md),
[PRD](prd.md), [concerns](concerns.md). The parity inventory and SD-001 map each
praxis capability to these features.

## Feature Categories

### Governed core
- FEAT-001, FEAT-002, FEAT-003, FEAT-004

### Agent execution
- FEAT-005, FEAT-006, FEAT-007, FEAT-008, FEAT-016

### Domain content
- FEAT-009, FEAT-010, FEAT-011, FEAT-012, FEAT-013, FEAT-014

### Platform and delivery
- FEAT-015, FEAT-017, FEAT-018

## ID Rules

1. Sequential numbering: FEAT-XXX (zero-padded 3 digits).
2. Never reuse IDs, even for cancelled features.
3. Quoin FEAT ids are independent of praxis FEAT ids; cite praxis ids with the
   "praxis" prefix.
4. Keep full behavior in feature specifications.

## Deprecated/Cancelled

| ID | Name | Status | Reason | Date |
|----|------|--------|--------|------|
| — | — | — | — | — |
