---
ddx:
  id: TA-001
  type: technology-assessment
  activity: discover
  authoring:
    home: repo
---

# TA-001: Batten and Tether as Quoin's foundation

**Status**: Draft

Genesis research note for Quoin. It records what batten and Tether provide on their
pinned baselines, how three hosting options for a governed workflow application
compare on them, and the recommendation the source analysis makes. Quoin's decisions
on these findings are ADR-001, ADR-002 and ADR-005.

## Scope

Compared: three ways to carry praxis-harness capabilities onto batten:

- **Option A**: praxis hosted inside a batten host on Databricks in batten's
  CONTRACT-004 `embedded` host profile.
- **Option B**: a rebuild on batten over Cloudflare Workers with D1 or PostgreSQL.
- **Option C**: a rebuild on batten on the local self-hosted PostgreSQL host.

Also assessed: Tether as the agent loop for any of the three.

Baselines: batten `973de25` (0.1.0a3); Tether `8547d8b` (`novirhiza-tether` 0.3.2);
UMF 0.10.18; praxis-harness origin/main `9ac842eb`.

Excluded: hosting providers other than Databricks, Cloudflare and self-hosted
PostgreSQL; agent frameworks other than Tether; cost.

## Criteria

| Criterion | Definition | Concern |
|-----------|------------|---------|
| Qualified today | The capability has code and a test that runs it in batten CI | verification |
| Agent loop | Tool-calling, streaming turns with step budgets, approvals, a turn lock and replayable events | model-gateway |
| Identity and OBO | Verified person identity and calls made as that person to models, tools and data | authorization-model |
| Resource authorization | Person × resource-instance (engagement) decisions, deny by default, typed reasons | authorization-model |
| Audit record | Durable, queryable record joined across app, gateway and tools | o11y-otel |
| Data fit | Relational state with JSON values, row policy, locks, vector search | relational-data-modeling |
| Organization data locality | The organization's data, models and governance stay where they are governed | security-owasp |

## Technologies

- **batten**: application SDK and host contract (DocumentDrivenDX/batten). Source:
  gap analysis section 7 and subsystem matrix.
- **Tether**: agent-loop library on PyPI. Source: plan, "What changed since the gap
  analysis".
- **UMF**: modeling and table package batten builds on. Source: plan, "What changed".

### What batten qualifies today

From the gap analysis, section 7. "Native" is the CI job on real PostgreSQL 18.

| Tier | Capabilities |
|------|--------------|
| CI and native PostgreSQL | host runtime, operations, UMF tables with row policy, multi-row actions and outbox, ASGI transport and an authored UI (Playwright), permission ledger, messaging, realtime and notify stores, pgvector, Truss graph, Python hooks, Lintel reads |
| CI with fakes, plus a dev workspace by hand | Databricks identity, governed data, Databricks Jobs, Volumes (person token, outside an App), secrets, egress, Lakebase credentials, realtime relay |
| CI against wire fakes only | `batten.model` (never run live) |
| Ran once | Databricks host as an App, with a stand-in worker; no operation invoked |
| Designed only | workflows, Tether binding, MCP, workers, browser client, `embedded` profile, UMF validation, packaging, testing helpers, Workers/D1 host |

### What Tether provides

From the plan, "What changed since the gap analysis":

- a streaming, tool-calling model port with `caller` and `application` identity modes
  and a Databricks AI Gateway profile (Tether CONTRACT-001, ADR-011, ADR-013);
- a policy-gated engine with `max_steps`, approvals and edited approvals, resume and
  result guards (Tether CONTRACT-002);
- an append-only PostgreSQL 18 journal with a fenced per-session lease and
  follow/replay (Tether CONTRACT-003);
- deterministic model doubles (`ScriptedModel`, `ReplayModel`).

Tether lacks an MCP client, a scope-kinds package and cross-process streaming of
provisional text. batten's architecture already names `batten.tether` as the binding
and forbids a second agent loop in batten.

### What UMF provides

UMF 0.10.18 tables carry a `jsonb` type and row rules `memberOf`, `memberOfRole`, `via`
and `related`. batten exercises only `owner`, `any` and `deny`, so the others are
untested in batten. Row rules cannot negate; exclusions need a materialized access
table.

## Comparison

| Criterion | A: embedded on Databricks | B: Workers with D1 or PostgreSQL | C: local PostgreSQL |
|-----------|---------------------------|----------------------------------|---------------------|
| Qualified today | Partial: identity, governed data, jobs, secrets by hand; `embedded` profile designed only | Missing: no Workers host, no qualified run; D1 tested against sqlite3 only | Strongest tier: CI and native PostgreSQL |
| Agent loop | Tether bound by `batten.tether` (designed only) | Long SSE turns and processes ruled out by Workers | Tether bound by `batten.tether` (designed only) |
| Identity and OBO | Apps OBO token exists; held 30 s, reaches governed data only | Apps OBO token lost; needs new federation | Fabricated identity only; development host |
| Resource authorization | Missing in batten (no person × instance model); host allows when no grants declared | Same, and every engagement decision becomes app policy | Same as A |
| Audit record | JSONL on App disk; no OTLP export or propagation | Unknown | Local observations only |
| Data fit | Lakebase; UMF tables cannot install on Lakebase until an upstream UMF fix | SQLite: no pgvector, advisory locks, `SKIP LOCKED` or roles | PostgreSQL 18 with pgvector and row policy |
| Organization data locality | Data, models and Unity Catalog governance stay on Databricks | Data leaves the governed platform or is reached across it | Fabricated data only |

## Findings

- **No option is buildable without new batten and Tether-binding work.** The agent
  loop, model streaming with tools, operations as tools, resource entitlements, audit
  export and the `embedded` profile are all designed only (gap analysis, top blockers
  1-5 and 9; plan A.3, where every new record is Proposed and unwritten).
- **Tether removes the largest gap.** The gap analysis's minimal session and turn owner
  is withdrawn: batten binds Tether instead of building one (plan, "What changed" 1).
- **Option C is a development host only.** batten's local factory refuses non-loopback
  origins and is not a production host (gap analysis, Option C).
- **Option B lacks almost everything** and loses the Apps OBO token, Unity Catalog row
  enforcement and AI Gateway attribution (gap analysis, Option B).
- **praxis built a second application platform** (plugin SDK, UMF emitter, packaging,
  frames, jobs, schedules, sandboxed workers) that overlaps batten item for item (gap
  analysis, blocker 6). Each piece needs one owner.
- **Recommendation recorded by the source.** The gap analysis recommends: deploy on
  Option A, prototype on Option C, and keep Option B as a later portability target for
  the declarative parts. The plan follows it and proposes Tether as the loop. On
  2026-12-14 the owner answered plan section C questions 1 and 2: adopt Tether, and
  build Quoin in a new repository.

## Contradictions and Gaps

| Item | Sources or gap | Route |
|------|----------------|-------|
| Clock ownership on Databricks | batten ADR-018 (no in-app clock) versus praxis ADR-087 (in-app `host` driver) | Owner decision (plan A.5, C4) |
| Service-identity reads | batten CONTRACT-017 forbids them; praxis reads chunks and volumes as the app | Plan A.2.4 resolves by app-owned stores; owner to confirm |
| Person-acting jobs | batten jobs never act as a person; praxis ADR-083 uses `SET ROLE` | Plan proposes batten feature request BFR-03 `acting_for` |
| Host default | batten host allows every operation when no grants are declared; praxis requires deny by default | Plan proposes batten ROADMAP (deny by default, group admission) |
| `related` and `via` rules | Present in UMF 0.10.18, untested in batten | Prototype milestone M1 |
| Cross-process streaming | Tether streams provisional text only in the owning process | Sticky routing or relay before Databricks (plan B.4 risk 5) |
| Cloudflare qualification | batten docs say unqualified; a committed receipt says passed | Batten housekeeping; irrelevant until Option B |

## Evidence

| Reference | Kind | Revision | Used for |
|-----------|------|----------|----------|
| batten docs/helix/gap-analysis-praxis-on-batten.md (unpublished draft, 2026-12-14) | analysis | batten `973de25` | qualified today, options A/B/C, blockers |
| batten docs/helix/plan-praxis-on-batten.md (unpublished draft, 2026-12-14) | plan | batten `973de25`; Tether `8547d8b` | Tether, UMF rules, ownership, recommendation |
| batten docs/helix/02-design/architecture.md | architecture | `973de25` | `batten.tether` binding, no second loop |
| Tether CONTRACT-001, CONTRACT-002, CONTRACT-003 | contracts | `8547d8b` | agent loop |
| praxis-harness origin/main 9ac842eb, docs/helix/01-frame/prd.md | prd | `9ac842eb` | capabilities carried |
