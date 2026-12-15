---
ddx:
  id: ADR-003
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
    - id: FEAT-001
      kind: informed_by
    - id: FEAT-002
      kind: informed_by
    - id: FEAT-003
      kind: informed_by
    - id: FEAT-004
      kind: informed_by
    - id: FEAT-005
      kind: informed_by
    - id: FEAT-006
      kind: informed_by
    - id: FEAT-011
      kind: informed_by
    - id: FEAT-017
      kind: informed_by
    - id: FEAT-018
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-002
      kind: informed_by
    - id: ADR-007
      kind: informed_by
---

# ADR-003: batten owns host mechanism, Tether owns agent mechanism, Quoin owns domain policy and content

**Status**: Accepted. Owner-directed 2026-12-14. Design only; nothing is built.

## Problem

ADR-001 and ADR-002 put Quoin on batten and Tether. Every praxis concern still needs one owner,
or the same mechanism gets built twice, or domain vocabulary leaks into a general SDK.

## Decision

We will assign each concern by this rule (plan A.1):

> Mechanism in batten, agent mechanism in Tether, domain policy and content in Quoin. A concern
> goes to batten or Tether only if a named application outside Quoin's domain would use the same mechanism
> with its own declarations. It goes to Quoin if it names a domain concept (engagement, exclusion,
> persona kinds, organization corpus, review checklists, grant-model content) or supplies a policy value.

With five refinements:
1. **Three owners.** Loop, journal, approvals, guards and tool gates are Tether's; test: a
   agent harness for another domain would use it unchanged. batten binds it to host capabilities.
2. **batten owns vocabulary slots; Quoin registers values** (resource kind, denial reason, audit
   attribute, context-scope kind, event type).
3. **The materialized access table is mechanism; the rule that fills it is policy.**
4. **batten's examples and tests are domain-neutral.** batten proves mechanism with
   its existing approval desk (`examples/approval-desk`, batten SD-010); engagement-qa is Quoin.
5. **Operator and CI tooling is a fourth bucket** (preview branches, environment layers, bundle
   targets): scripts, not runtime.

### Owner per concern

Condensed from plan A.2. "batten" rows cite Proposed records unless marked "exists".

**Agent loop and model access**

| Concern | Owner |
|---|---|
| Turn loop, stop reasons, step budget | Tether via `batten.tether`; per-workflow ceiling is a Quoin value |
| Model with tools, tiers, effort, streaming | batten model aliases (CONTRACT-024 amendment) behind Tether's model port |
| OBO through AI Gateway, `traceparent`, request tags | batten (the CONTRACT-024 amendment, per-alias identity mode) |
| Plug-in model calls as the app with per-person budget | batten |
| Tool gate, validation, audit | batten operation-to-tool binding (CONTRACT-032) inside Tether's gate sequence |
| Pending confirmation, resume, narrowed arguments | Tether (CONTRACT-002, `ArgumentTransform`) |
| MCP client | batten binding once Tether has MCP (BFR-06, deferred) |
| Sandboxed tool servers, plug-in workers | batten (`batten.workers`, ROADMAP (worker transport)) |
| Workflow states (praxis ADR-063) | mechanism Tether (`prompt_section`, `hidden_tools`); states and facts Quoin |
| Skills | mechanism Tether provider; text Quoin |
| Injection scan | Tether `ResultGuard` (exists); rule list Quoin |
| Scope-context lock | pinning Tether (`tether.scope`, unbuilt); the held-scope check batten (CONTRACT-035, Proposed); kind `engagement` and its rules Quoin |
| Graders and eval runner | Tether testing; suites and fabricated engagements Quoin |
| Suggestions, session naming | Tether auxiliary profiles; prompts Quoin |
| Gateway inference-table join | Tether correlation ids; the UC read Quoin over governed data |

**Identity, authorization and audit**

| Concern | Owner |
|---|---|
| Proxy-header principal, token verification | batten (exists) |
| Group admission, default role, deny by default | batten (deny by default: CONTRACT-035 rule 7; admission: ROADMAP) |
| OBO held for the stream; OBO for interactive model calls and egress; per-person Postgres authority | batten (BFR-05, the CONTRACT-024 amendment) |
| Persona: id, organization kinds, picker, identity map, staff-directory identifier | Quoin (ADR-009) |
| Resource authorization port: fail closed, typed reasons, driven by application policy data | batten (CONTRACT-035, Proposed; owner direction 2026-12-14) |
| Engagement and exclusion semantics, combinability, reason values | Quoin (ADR-006) |
| per-module grant model | Quoin; possibly a second source of CONTRACT-035 rows later |
| Audit sink: OTLP, `traceparent`, app attributes, denial capture | batten (BFR-04) |
| Audit semantics: which events, which attributes | Quoin (ADR-010) |
| Ledger, secrets | batten (exists) |

**Plug-ins and registry**

| Concern | Owner |
|---|---|
| Agent workflow declaration | batten (CONTRACT-033 agent workflow declaration), consumed by Tether; values Quoin |
| Plug-in as an installable unit | batten composition (CONTRACT-003), staged (ADR-007) |
| Runtime digest admission | Dropped (BFR-09): plug-ins ship as reviewed releases |
| Jobs and schedules | batten (CONTRACT-020, CONTRACT-021) on the platform scheduler; lease, heartbeat and progress deferred (BFR-03) |
| Clock | open; see ADR-011 |

**Persistence and data**

| Concern | Owner |
|---|---|
| Lakebase credentials, embedded pgserver | batten (exists) |
| Sessions, artifacts, annotations, rate windows | Quoin content as UMF records (ADR-008) |
| Turn lease, turn journal, pending approvals | Tether's store, schema under batten ADR-021 |
| Access table plus `related` rule | batten mechanism; fill rule Quoin |
| UC Volumes files | batten (CONTRACT-006 adapter) |
| Chunks, keyword and semantic search, extractor port | batten (BFR-07) |
| Organization corpus pipeline, Delta plus Vector Search | Quoin (praxis ADR-064) |
| Dataset reads with required `:engagement` | batten feature request BFR-11 named statements; which parameter is required, Quoin |
| Governed tags and row-filter policies | platform infrastructure plus Quoin; batten adds a grants report |
| Migrations | batten provisioning identity for batten and UMF schemas; Quoin's own interim schema until it is UMF |
| Engagement close, retention, hold | Quoin |

**Frontend and HTTP API**

| Concern | Owner |
|---|---|
| HTTP handlers | Quoin handlers move to operations one at a time; batten gate in front |
| JSON commands and queries | batten transport (exists); Quoin operations |
| Uploads, single-use downloads, streamed non-agent outcomes | batten (BFR-08) |
| Streamed agent turn and follow | batten (CONTRACT-033 over Tether's journal) |
| Per-key logs for non-agent entities | batten (no batten record (not requested)), deferred |
| SPA, deep links, CSP | Quoin; batten route helper deferred (BFR-10) |
| Frame protocol | batten browser client, ported from praxis (BFR-10, deferred) |
| React, `@ux-builder/ui` | Quoin |
| Browser OTLP relay | batten (with BFR-04) |

**Hosting**

| Concern | Owner |
|---|---|
| ASGI process, SPA, bundle targets, settings layers, build badge | Quoin |
| Embedded capabilities | batten (ROADMAP (generic host profiles, `embedded`)) |
| `/health`, `/ready` routes; model and web-search probes; MCP probes with BFR-06 (deferred) | Quoin |
| Readiness probe registry | batten (ROADMAP (readiness, CONTRACT-001)) |
| `stores-migrate` | batten command; Quoin CI step |
| Preview branches, environment layers | operator and CI tooling |
| Job fairness, breaker, `acting_for` mechanism | batten (BFR-03, deferred) |
| Who may be acted for | Quoin |
| Graceful drain | Quoin process, batten `drain()` |

### What Quoin keeps (plan A.6)

- Engagement resolution and inference (praxis's engagement-resolution module).
- The engagement entitlement provider: team members minus exclusions from the UMF domain pack, the access-table
  fill rule, the entitlement rows (teams as allow rows, exclusions as deny rows), the engagement lock as a
  scope kind.
- Persona: tables, kinds, picker, identity map, staff-directory identifier, admin UI.
- Workflow content: the three general agent workflows (OR-7) as batten CONTRACT-033
  declarations (instructions, tools, tiers, state tables and the facts behind them, skills), eval
  suites with fabricated engagements, the injection-scan rule list.
- The organization corpus pipeline, engagement close and retention, the inference-table read.
- Governed-tag administration, together with platform infrastructure.
- Domain operations and UI: engagement-qa, company research, topic watch, grant console;
  the SPA and its CSP; the PDF viewer.
- Audit semantics, declared into BFR-04 slots.
- Deployment: bundle targets, preview branches, settings layers, readiness probes.

## Why We Chose This

### Over two owners (batten and Quoin)
Tether already implements the loop. Folding it into batten would duplicate it; folding it into
Quoin would keep praxis's copy.

### Over moving domain concept into batten
batten is a general SDK. An engagement-aware batten fails the neutral-app test and couples batten's
release to organization policy. Slots plus registered values carry typed denials and audit attributes
without naming an engagement.

## Consequences

**Good**: one owner per row; domain vocabulary stays in Quoin; batten's CI proves mechanism with a
neutral app.

**Trade-offs**: every batten row is a cross-repository dependency on a Proposed record. Quoin
keeps some interim code (ADR-007) until those records are built.

**Drift signals to watch**: a batten or Tether change that names an engagement, exclusion or persona kind;
a Quoin module implementing a row above marked batten or Tether.

## Open questions

- Is a generic resource-entitlement port the right altitude, rather than app code plus row rules
  only (plan C.3)? Tracked in ADR-006.

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.1, A.2, A.6.
- praxis-harness origin/main 9ac842eb, praxis's engagement-resolution module, `praxis/entitlements.py`,
  `praxis/scan.py`, `praxis/states.py`.
