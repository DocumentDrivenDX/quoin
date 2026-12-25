---
ddx:
  id: quoin.concerns
  type: concerns
  activity: frame
  authoring:
    home: repo
  links:
    - id: quoin.product-vision
      kind: informed_by
    - id: quoin.prd
      kind: informed_by
---

# Project concerns

**Status**: Draft

Genesis seed, 2026-12-14. Quoin is a Python web application with an interactive UI,
relational storage, model calls and per-person authorization (PRD). Sources follow
the HELIX concern-resolution reference: `operator-override` is an owner requirement
or direction (OR-n, ADR); `shipped-default` is a HELIX new-project quality default;
`assumption` is an inference to confirm. No `concerns.local.yml` exists yet; slot
fillers below record their source here.

## Active Concerns

| Concern | Source | Areas | Why Active | Key Practices |
|---------|--------|-------|------------|---------------|
| python-uv | operator-override (OR-2, OR-3); slot `language-runtime` | all | Quoin is a batten app; batten and Tether are Python wheels. | uv lock and build; Ruff, ty, pytest; batten's Python 3.11 consumer floor; no runtime installer. |
| testing | shipped-default | all | Source will be implemented. | One test per observable behavior; table-driven cases; tests at public boundaries; fabricated fixtures only. |
| verification | shipped-default | all | Buildable product with runtime boundaries (host, model, database, browser). | Evidence at the justified layer; changed runtime boundaries need real-path proof on the local host; live-model checks are manual and recorded. |
| modularity-and-encapsulation | shipped-default (baseline) | all | Handwritten source; the ADR-003 ownership boundary must be enforceable. | Depend on batten and Tether public surfaces only; import allowlists; no private batten or Tether imports; boundary map in the architecture. |
| code-shape-ceilings | shipped-default | all | Greenfield source. | Strict default ceilings; ceilings only go down; no source exceptions without the exception contract. |
| o11y-otel | shipped-default; operator-override (OR-6) | all | Running service with agent runs and GenAI operations; the host's audit table is the audit record, and traces are telemetry (ADR-010). | Service signals, agent run diagnostics and GenAI operation spans; `traceparent` to gateway and tool servers; audit attributes declared into batten audit slots (BFR-04); no content in spans. |
| a11y-wcag-aa | shipped-default | ui | Interactive web UI for analysts and operators. | WCAG 2.1 AA on core flows; axe in Playwright runs; keyboard paths for approvals and the session list. |
| e2e-playwright | shipped-default (slots.yml); slot `e2e-framework` | ui | UI web app; prototype M6 and M8 acceptance are Playwright flows. | At least one core flow (streamed turn) runs green against the running app on the local host. |
| relational-data-modeling | shipped-default | data | PostgreSQL 18 locally, Lakebase in production; UMF records. | Keys and relationships declared in UMF; materialized access table for exclusions; migrations reviewed; no raw-SQL state outside the declared interim. |
| sample-data | assumption | data | Value shows through engagements, documents and exclusions. | Fabricated, varied seed covering exclusions, team changes, every persona kind and empty and large engagements; idempotent, seeded generator; no real names. |
| authorization-model | operator-override (OR-6) | api, data | Per-person, per-engagement authorization beyond login. | One decision point, deny by default, typed denial reasons, negative tests for every gate, storage backstop. |
| security-owasp | assumption | all | Model output, tool results and uploads are untrusted input; organization data is sensitive. | Input validation at boundaries; no credentials in files or declarations; CSP; injection scan on tool results; dependency audit. |
| model-gateway | operator-override (OR-3) | api, infra | All model access goes through batten model aliases and the AI Gateway. | Product aliases per tier; caller-mode identity never falls back; one adapter (Tether's) owns gateway wire; evals gate alias rebinds. |
| databricks-apps | operator-override (OR-2); slot `deploy-target` | infra | Production is the batten `embedded` profile on Databricks Apps. | Process contract, one origin, bundle deploy from CI, OBO denial negative controls on the deployed app. |
| react-vite | assumption; slot `frontend-framework` | ui | praxis's SPA is React and Vite; the plan keeps React for Quoin's SPA. | Vite build output served by the app; no new UI library without owner approval. Prototype pages may be authored TypeScript without React (plan B.1). |
| hexagonal-architecture | assumption; slot `architecture-style` | all | Quoin is driven by UI, tools and jobs and drives batten and Tether ports. | Quoin domain policy behind ports; batten and Tether are adapters wired at the composition root. |
| public-repository-hygiene | operator-override (OR-5); project-local | all | The repository will be public. | MIT OR Apache-2.0, copyright Synaptiq; no client, organization or personal names; no local paths, internal hosts, credentials or private ticket ids; fabricated fixtures. |

`auth` is not selected: identity and sign-in are batten's (FEAT-003, OR-3); Quoin adds
personas over batten roles and groups (ADR-009). `datastore` is filled by the batten
host's PostgreSQL 18 (local) and Lakebase (Databricks) providers, not by a Quoin
concern (assumption, ADR-005). `mcp-server` is not selected: Quoin consumes tool
servers and exposes none.

## Project Overrides

| Concern | Practice | Override | Authority |
|---------|----------|----------|-----------|
| modularity-and-encapsulation | Project owns its mechanism | Agent loop, journal and approvals are Tether's; host mechanism is batten's; Quoin may not reimplement them | ADR-002, ADR-003 |
| o11y-otel | Audit store separate from telemetry | Kept: the batten host's append-only table is the audit record; Quoin declares audit attributes; an exported trace is a copy for analysis | ADR-010 |
| testing | Live integration tests | No live model in CI; deterministic doubles and cassettes only; `needs_model` cases run manually | PRD FR-31, FR-91 |

## Area Labels

- `area:ui` — the SPA, frames, PDF viewer and admin screens.
- `area:api` — operations, tools, workflows, authorization and the turn route.
- `area:data` — UMF records, organization context, corpus and retrieval.
- `area:infra` — batten host profiles, settings, deployment and CI.
- `area:cli` — author commands for workflow checks and evals.
- `area:docs` — HELIX documents.

## Concern Conflicts

| Conflict | Resolution |
|----------|------------|
| react-vite vs prototype authored pages | Prototype pages follow batten's authored TypeScript pattern; the production SPA uses React and Vite. Revisit when BFR-10 (deferred) is reopened. |
| databricks-apps vs local host | Local PostgreSQL host is development only; production obligations apply to the `embedded` profile. |
| python-uv + databricks-apps | No exported requirements file in the app directory; the bundle installs from `uv.lock` (HELIX composed-concern friction). |
