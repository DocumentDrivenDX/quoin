---
ddx:
  id: FEAT-018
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

# FEAT-018: Deployment on batten hosts

**Status**: Draft
**Feature ID**: FEAT-018
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Deployment on batten hosts
**Covered PRD Requirements**: FR-100–106
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Quoin runs as a batten app: on the local PostgreSQL host for development and the
prototype, and in batten's `embedded` host profile on Databricks for production.
Quoin keeps its own process, SPA, settings layers and readiness probes; batten
supplies embedded capabilities, readiness registry, migrations and drain.

## Ideal Future State

A developer clones the repository, runs one command and has Quoin on a local
PostgreSQL host with fabricated people and engagements. A release deploys to Databricks
from CI after migrations run under a provisioning identity; readiness reports the
model and database probes.

## Problem Statement

- **Current situation**: praxis deploys its own FastAPI app with bundle targets,
  settings layers, health routes and preview branches; batten's Databricks host
  serves only fixed routes for one UMF release.
- **Pain points**: Hosting praxis needs batten's unbuilt `embedded` profile.
- **Desired outcome**: Quoin deploys through batten host profiles.

## Traceability

- praxis ADR-058 and ADR-102 (typed layered settings), ADR-068 (release and preview
  branches); praxis `databricks.yml` targets, health and ready routes (praxis-harness
  origin/main 9ac842eb).
- Owner requirements: OR-2, OR-3.

## Ownership

- **batten mechanism**: local host; `embedded` host profile with gate, ledger,
  governed data, stores, jobs, own pool, schema coexistence and `drain()` (batten
  ROADMAP (generic host profiles, `embedded`)); readiness registry (batten ROADMAP (readiness, CONTRACT-001));
  `stores-migrate`; Lakebase credentials.
- **Tether mechanism**: none.
- **Quoin policy and content**: bundle targets, settings layers, model and tool-server
  probes, CI deploy steps.
- **Operator and CI tooling**: preview branches and environment layering (plan A.1
  refinement 5).

## Requirements

- **DEP-01**: Quoin must run on the local PostgreSQL host with fabricated identity and
  data. (FR-100)
- **DEP-02**: Quoin must run in the `embedded` profile on Databricks. (FR-101)
- **DEP-03**: Readiness must include model and database probes, and tool-server probes once MCP is
  enabled (BFR-06, deferred). (FR-102)
- **DEP-04**: Settings must be typed and layered per environment; secrets must come
  from the vault. (FR-103)
- **DEP-05**: Migrations must run before deploy under a provisioning identity. (FR-104)
- **DEP-06**: Each branch must be deployable to a preview environment. (FR-105)
- **DEP-07**: Shutdown must drain running turns and jobs. (FR-106)

### Non-Functional Requirements

- **Security**: No credential in settings files or the repository.

## User Stories

None yet.

## Acceptance Criteria

- Fresh checkout to a working local session with one documented command sequence.
- Readiness fails when the model alias is missing.
- A deploy without migrations is refused by CI.

## Edge Cases and Error Handling

- **Turn in flight at drain**: recorded interrupted if not finished by the deadline.
- **Streaming across instances on Databricks**: needs sticky routing or a relay
  (plan B.4 risk 5).

## Constraints and Assumptions

- The local host is development only; it refuses non-loopback origins.

## Dependencies

- **Other features**: all.
- **External**: batten ROADMAP (generic host profiles, `embedded`), ROADMAP (readiness, CONTRACT-001); Databricks Apps,
  Lakebase.

## Out of Scope

- Cloudflare or other non-Databricks production hosts (assessment, Option B).

## Open Questions

- Does Quoin migrate its own schema at startup during the Databricks stage while
  batten schemas use the provisioning identity (plan C7)? Owner.
- Final distribution name (working `novirhyza-quoin`). Owner.
