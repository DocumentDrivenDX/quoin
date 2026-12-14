---
ddx:
  id: quoin.architecture
  type: architecture
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: TA-001
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-002
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-004
      kind: informed_by
    - id: ADR-005
      kind: informed_by
    - id: ADR-006
      kind: informed_by
    - id: ADR-007
      kind: informed_by
    - id: ADR-008
      kind: informed_by
    - id: ADR-009
      kind: informed_by
    - id: ADR-010
      kind: informed_by
    - id: ADR-011
      kind: informed_by
---

# Quoin architecture

**Status**: Draft. Design only; nothing is built.

## Scope

Quoin is a batten application. It carries the domain policy and content of praxis-harness:
engagements, exclusions, personas, agent workflows, the organization corpus, audit semantics and the
user interface. It builds no host, no agent loop and no plug-in platform. Host mechanism comes
from batten; agent mechanism comes from Tether, bound by `batten.tether` (ADR-001, ADR-002,
ADR-003).

Drivers: owner requirements OR-1 to OR-7 in the PRD; FEAT-001 to FEAT-018.

Outside this architecture:
- batten and Tether internals. They are cited by record id; their own repositories own them.
- Operator and CI tooling: preview databases, environment layers, bundle targets (plan A.1,
  refinement 5).
- Cloudflare or any non-Databricks production host (ADR-005).

**Dependency state.** batten PR 78 merged a slim set of Proposed records into batten main:
ADR-022 (the agent loop is Tether's), CONTRACT-032 (operations as model tools), CONTRACT-033
(agent sessions and agent workflows, with workflow states) and an amendment to CONTRACT-024.
Nothing in them is built. The other batten ids this tree cites (ADR-023..030, CONTRACT-031 and
CONTRACT-034..045) come from the praxis-on-batten plan and are **not batten records**: PR 78
dropped them, and domain authorization, persona rules, facts, prompts and evaluation cases stay
in the application through CONTRACT-033's `authorize` hook, registered facts and row policies.
Each Quoin record that leans on a dropped id treats the need as open. Tether 0.3.2 contracts
CONTRACT-001..003 are built and released.

**Workflows.** Quoin's catalog is three general business workflows (OR-7, FEAT-012): each is a
CONTRACT-033 agent workflow whose current state, resolved from Quoin-registered facts at every
step, decides which tools the model is offered and which prompt section applies; batten refuses
a call to any other tool with `state_tool_not_offered`.

## Ownership boundary

Rule (plan A.1): mechanism in batten, agent mechanism in Tether, domain policy and content in
Quoin. A concern goes to batten or Tether only if a named application outside Quoin's domain would use the
same mechanism with its own declarations. It goes to Quoin if it names a domain concept (engagement,
exclusion, persona kinds, organization corpus, review checklists, grant-model content) or supplies a policy value.

Refinements:
1. **Three owners.** The loop, journal, approvals, guards and tool gates are Tether's. Test: a
   agent harness for another domain would use it unchanged. batten binds Tether to host capabilities.
2. **Vocabulary slots.** batten owns slots (resource kind, denial reason, audit attribute,
   context-scope kind, event type); Quoin registers values. batten never names an engagement.
3. **Access table.** The materialized access table, its batch write and the `related` row rule
   are batten mechanism. The rule that fills it ("engagement team minus exclusions") is Quoin's.
4. **Neutral proofs.** batten proves mechanism with a neutral example (`examples/doc-desk`).
   The domain app, engagement-qa, is Quoin.
5. **Tooling bucket.** Preview branches, environment layering and bundle targets are operator and
   CI tooling, not runtime.

The per-concern owner tables are in ADR-003. The praxis platform pieces that retire are in
ADR-007.

## Level 1: System context

| Element | Type | Purpose | Protocol |
|---|---|---|---|
| Analyst | Person | Runs governed workflows on engagements | HTTPS, SSE |
| Organization administrator | Person | Maintains personas, the identity map, workflow enablement | HTTPS |
| Operator | Person | Deploys, approves ledger grants, sets ceilings | batten CLI, Databricks bundle |
| Identity provider | External | SSO; Databricks Apps forwards the person and an OBO token | Apps proxy headers |
| Model gateway | External | Model calls with tools and streaming; attribution per person | OpenAI-compatible HTTPS (Databricks AI Gateway in production) |
| Organization data platform | External | UC tables, volumes, Vector Search over the organization corpus | Databricks SQL, Volumes, Vector Search |
| MCP tool servers | External | Party research, public research tools | MCP (hosted, remote) |
| OTel collector | External | Receives audit spans and events | OTLP/HTTP |

```mermaid
%% id: quoin-context
graph TB
  fe[Analyst] --> q[Quoin app]
  adm[Organization administrator] --> q
  op[Operator] -->|deploy, ledger grants| q
  idp[Identity provider / Apps proxy] -->|person, OBO token| q
  q -->|model calls as the person| gw[Model gateway]
  q -->|governed reads as the person| dp[Organization data platform]
  q -->|tool calls| mcp[MCP tool servers]
  q -->|OTLP spans and audit events| otel[OTel collector]
```

## Level 2: Container Diagram

| Container | Technology | Responsibilities | Communication |
|---|---|---|---|
| Quoin app process | Python 3, Starlette ASGI root, batten host (local, or CONTRACT-040 embedded), Tether via `batten.tether` | Domain operations, entitlement provider, agent profiles, routes for SPA, health, readiness | HTTPS JSON (`POST /api/operations/{op}`), SSE turn route (CONTRACT-033) |
| Quoin SPA | TypeScript, React, `@ux-builder/ui` (prototype: authored TS page, no React) | Session UI, streamed answers, confirmations, artifacts, PDF viewer, admin | HTTPS, SSE |
| Application schema | PostgreSQL 18 (local pgserver; Lakebase in production) | Quoin UMF records: persons, engagements, grants, exclusions, access table, documents, sessions | SQL with UMF row rules (native RLS) |
| batten capability schema | PostgreSQL 18, schema `batten_store` (ADR-021) | Ledger, messaging, jobs store (ADR-026) | SQL, owned by batten |
| Tether store | PostgreSQL 18, schema `batten_agent` (CONTRACT-033) | Turn lease, turn journal, pending approvals | SQL, owned by Tether under batten ADR-021 rules |
| Worker pool (Stage 4) | `batten.workers` (CONTRACT-045) | Sandboxed tool servers and admitted plug-in code | JSON-RPC over a broker |
| Corpus pipeline | Databricks jobs, Delta, Vector Search (production); pgvector (local) | Document parse, chunk, embed, index | Databricks Jobs; SQL |

```mermaid
%% id: quoin-containers
graph TB
  spa[Quoin SPA] -->|operations, SSE turns| app[Quoin app process]
  subgraph app[Quoin app process]
    dom[Domain operations and records]
    ent[Engagement entitlement provider]
    prof[Agent profiles and evals]
    aud[Audit attribute declarations]
    bh[batten host: gate, ledger, model/2, observe, jobs]
    bt[batten.tether -> Tether engine]
  end
  bh --> appdb[(Application schema)]
  bh --> bstore[(batten_store)]
  bt --> tstore[(batten_agent: Tether store)]
  bt --> bh
  bh -->|OBO| gw[Model gateway]
  bh -->|OTLP| otel[OTel collector]
  bh -.Stage 4.-> wk[Worker pool]
  pipe[Corpus pipeline] --> appdb
```

## Level 3: Components of the Quoin app

| Component | Purpose | Batten or Tether surface it fills | FEAT | ADR |
|---|---|---|---|---|
| Domain records | `Person`, `Engagement`, `EngagementGrant`, `Exclusion`, `EngagementAccess`, `Document`, `Session`, artifacts, annotations | UMF model; row rules `owner`, `via`, `related`, `jsonb` (batten ADR-028) | FEAT-002, FEAT-009 | ADR-008 |
| Domain operations | Engagement queries, document reads, artifact writes, admin; later company research and topic watch | batten operations (CONTRACT-001); as tools via CONTRACT-032 | FEAT-007, FEAT-012 | ADR-001 |
| Agent workflows | `engagement-qa`, `company-research`, `topic-watch`: instructions, model alias, operation tools, ordered states with `when` facts, a tool subset and a prompt section per state, eval file | batten CONTRACT-033 agent workflow declaration (`batten.agent/1`) | FEAT-006, FEAT-012, FEAT-013, FEAT-014, FEAT-016 | ADR-002, ADR-007 |
| Workflow facts | `engagement_held`, `subject_confirmed`, `sources_archived`, `draft_saved`, `watch_confirmed`: async booleans over Quoin records and the session's held scope | CONTRACT-033 registered facts | FEAT-012 | ADR-003 |
| Engagement entitlement provider | Team members minus exclusions; fills `EngagementAccess`; reasons `exclusion` and others; also the withheld-term rule for `company-research` | CONTRACT-033 `authorize(request)` hook and row policies (CONTRACT-035 was not adopted by batten) | FEAT-002, FEAT-013 | ADR-006 |
| Persona service | Persona id, kinds, picker, identity map, staff-directory identifier | batten roles, `groupRoles`, ADR-024 admission | FEAT-003 | ADR-009 |
| Audit attribute declarations | `engagement`, `workflow`, `workflow_version`, `persona_kind` and event kinds | CONTRACT-036 `attributes` slots | FEAT-004 | ADR-010 |
| Policy values | Injection-scan rule list, step ceilings, skills text | Tether `ResultGuard` and provider hooks | FEAT-006 | ADR-003 |
| UI | SPA, CSP, deep links, PDF viewer, admin | CONTRACT-033 turn route; ADR-029 `spa_route`, frames | FEAT-017 | ADR-005, ADR-007 |
| Deployment | Bundle targets, settings layers, `/health`, `/ready`, model and MCP probes | CONTRACT-040, CONTRACT-041 | FEAT-018 | ADR-005 |
| Schedules | Topic watch, person-acting jobs | batten jobs, ADR-026, ADR-027 | FEAT-014, FEAT-015 | ADR-011 |

## Consumed capabilities

| Capability | Record | State | Prototype (plan B.1) |
|---|---|---|---|
| Host runtime, operations, identity gate | batten CONTRACT-001, CONTRACT-012 | Built | yes |
| UMF tables with row rules | batten `umf_postgres`; batten ADR-028 test matrix | Built for `owner`/`any`/`deny`; `related`, `via`, `jsonb` untested | yes |
| Permission ledger, secrets | batten CONTRACT-027, CONTRACT-028 | Built | yes (ledger) |
| Governed data as the person | batten CONTRACT-017 (v2 named statements proposed) | Built v1 | no |
| Agent loop binding, agent workflows with states | batten ADR-022, CONTRACT-033 (`batten.agent/1`) | Proposed; merged in batten PR 78 | yes |
| Model v2: stream, tools, identity mode | batten CONTRACT-031, ADR-023 | Proposed | yes (scripted double) |
| Operations as tools | batten CONTRACT-032 | Proposed; merged in batten PR 78 | yes |
| MCP tool sources | batten CONTRACT-034 | Proposed | no |
| Deny by default, group admission | batten ADR-024 | Proposed | local half |
| Resource entitlements | Quoin code behind the CONTRACT-033 `authorize` hook, plus UMF row policies | batten PR 78 did not adopt CONTRACT-035 | yes |
| Audit export and trace context | batten CONTRACT-036 (`batten.observe/1`) | Proposed | attributes and denials; no OTLP |
| Delegated person credentials | batten CONTRACT-037 | Proposed | no |
| Runtime artifact admission | batten ADR-025, CONTRACT-038 | Proposed | no |
| Leased runs, schedules | batten ADR-026, ADR-027 | Proposed; ADR-027 awaits owner | no |
| Embedded host, readiness | batten CONTRACT-040, CONTRACT-041 | Proposed | no |
| Document retrieval | batten CONTRACT-042 | Proposed | no |
| HTTP transport 2 (uploads, downloads, streamed outcomes) | batten CONTRACT-043 | Proposed | no |
| Durable event logs | batten CONTRACT-044 | Proposed, deferred | no |
| UI delivery, frames | batten ADR-029 | Proposed | no |
| Workers | batten CONTRACT-045, ADR-030 | Proposed | no |
| Model port and doubles | Tether CONTRACT-001 | Built (0.3.2) | yes |
| Engine, policy, approvals, guards | Tether CONTRACT-002 | Built (0.3.2) | yes |
| Session journal, lease, follow | Tether CONTRACT-003 | Built (0.3.2), PostgreSQL 18 | yes |
| Scope kinds (`tether.scope`) | Tether ADR-017 optional package | Unbuilt | no (engagement set once on `Session`) |

## Module boundaries

**Source Applicability**: source-free; no Quoin code exists yet; the first module plan lands with
the implementation plan (prototype task K13). Boundary to enforce then: Quoin imports batten and
Tether only through their public packages; Quoin never imports Tether directly where
`batten.tether` serves the need (ADR-002); no Quoin domain noun enters batten or Tether.

## Deployment

| Component | Infrastructure | Instances | Scaling | Backup / recovery |
|---|---|---|---|---|
| Prototype | batten local host, pgserver PostgreSQL 18, loopback origin only | 1 process | none | none; fabricated seed rebuilt on init |
| Production app | Databricks App; Quoin ASGI root opening a CONTRACT-040 embedded host | Open: Apps instance count | Open | Stateless; drain via batten `drain()` |
| Production database | Lakebase PostgreSQL: application schema, `batten_store`, `batten_agent` | 1 database per environment | Platform-managed | Platform-managed; RPO/RTO not set (open) |
| Corpus | Databricks jobs, Delta, Vector Search | Platform jobs | Job compute | Delta history |
| Audit | OTLP to the operator's collector | — | — | Collector-owned |

```mermaid
%% id: quoin-deployment
graph TB
  subgraph local[Prototype: developer machine]
    lp[Quoin app on batten local host] --> pg[(pgserver PostgreSQL 18)]
  end
  subgraph dbx[Production: Databricks workspace]
    app[Databricks App: Quoin ASGI root + embedded batten host + batten.tether]
    lb[(Lakebase: app schema, batten_store, batten_agent)]
    gw[AI Gateway]
    uc[UC tables, volumes, Vector Search]
    jobs[Databricks Jobs]
    app --> lb
    app -->|OBO| gw
    app -->|as the person| uc
    jobs --> uc
  end
  app -->|OTLP| otel[OTel collector]
```

Runtime views:
- **Local PostgreSQL prototype (OR-2).** The batten local host admits Quoin's records, operations,
  one agent profile and the entitlement provider. Tether's store sits in the same pgserver.
  The model is a scripted or replay double. Audit goes to local JSONL with Quoin attributes.
  No Databricks, OBO, MCP, workers, uploads, vector search, persona switching or schedules
  (plan B.1).
- **Databricks embedded (OR-2, Stage 3).** Quoin is the ASGI root and serves its SPA, `/health`
  and `/ready`. It opens one embedded host in its lifespan and receives the gate, ledger,
  governed data, stores, jobs and model capabilities as objects. Raw praxis tables may coexist as
  an interim under CONTRACT-040's schema rules (ADR-008). Streaming across instances needs sticky
  routing or a relay (risk 5).

## Data Flow

One governed turn, end to end.

```mermaid
%% id: quoin-turn
sequenceDiagram
  participant U as Analyst (SPA)
  participant H as batten host gate
  participant T as Tether engine (batten.tether)
  participant M as batten.model/2
  participant E as Quoin entitlement provider
  participant D as Application schema
  U->>H: POST turn (SSE), session, message
  H->>H: identity, admission, deny by default (ADR-024)
  H->>T: run turn under lease (Tether store)
  T->>T: resolve state from facts; hide tools the state does not offer
  T->>M: stream with tools (alias, budget, audit)
  M-->>T: tool call read_document(engagement, doc)
  T->>T: before_call: recompute state; refuse state_tool_not_offered
  T->>H: invoke operation as tool (CONTRACT-032)
  H->>E: authorize(person, engagement, read) (CONTRACT-033 hook)
  alt entitled
    H->>D: read with related(EngagementAccess) row rule
    D-->>H: row
    H-->>T: tool result
  else exclusion or not entitled
    E-->>H: denied: exclusion | not_entitled
    H-->>T: typed denied tool result; audit frame with code
  end
  T-->>U: deltas, tool rows, final (journal, follow)
```

Failure paths: provider error gives `entitlement_unavailable` with no table query; a concurrent
turn is refused by the lease; a killed turn recovers as `interrupted`; a reload follows the
journal without duplicate text (plan B.2, M3, M5, M6).

## Cross-cutting concerns

- **Security (OR-6).** Deny by default with typed denials. Two enforcement layers for engagements:
  the CONTRACT-035 port before invoke, and the `related` row rule as backstop (ADR-006). Model,
  MCP and data calls run as the person (OBO) in production (batten CONTRACT-037, ADR-023). Tool
  results pass Tether's `ResultGuard` with Quoin's injection-scan rules. Admitted plug-in code
  runs only in workers (batten ADR-030).
- **Audit (OR-6).** Every model and tool call yields a frame or span with Quoin attributes
  declared into CONTRACT-036 slots; the OTel trace joined by `traceparent` is the record
  (ADR-010). Audit carries no document text.
- **Data (OR-5).** Fabricated fixtures only. Domain state is UMF records; turn coordination is
  Tether's store (ADR-008). Engagement close, retention and hold are Quoin's.
- **Identity.** Persona is Quoin data over batten roles and groups (ADR-009).

## Quality attributes

| Attribute | Target | Strategy | Verification |
|---|---|---|---|
| Authorization | 0 rows of a non-entitled or excluded engagement reach a tool result or the page | Port plus row-rule backstop | Plan M3 and M8 native tests; Playwright "no sentinel text" check |
| Deny by default | 100% of operations without a declared grant are refused | batten ADR-024 `grants: required` | A test that fails if open behaviour returns (plan B.4, risk 6) |
| Audit completeness | 1 audit frame per model call and per tool call, including denials, with `engagement` and `workflow` attributes | CONTRACT-036 | Native test counting frames per scripted turn |
| Streaming | Answer visible in ≥ 3 increments; tool row before text | CONTRACT-033 SSE | Plan M6 Playwright |
| Turn durability | Reload mid-turn completes with 0 duplicated text; killed turn ends `interrupted` | Tether journal and lease | Plan M5, M6 |
| Eval regression | 4 of 5 engagement-qa evals pass on the double; `needs_model` cases recorded | Tether testing graders | Plan M7, M8 in CI |
| Availability, DR | Not set | Platform-managed Lakebase and Apps | Open: owner to set RTO/RPO before Stage 3 |
| Turn latency | Not set; turn deadline is `turn_seconds` with no default | CONTRACT-033 host task deadline | Open: owner to set |

## Decisions and tradeoffs

| Decision | Status | Rationale | Follow-up |
|---|---|---|---|
| ADR-001 batten app | Accepted | Use the batten stack, not a framework of Quoin's own (OR-3) | batten records accepted |
| ADR-002 Tether loop | Accepted | Loop exists and descends from praxis (OR-4) | K9, K10 |
| ADR-003 three owners | Accepted | Keeps domain nouns out of batten and Tether | per-row records |
| ADR-004 own repository | Accepted (name Proposed) | Public, domain vocabulary isolated | final package name |
| ADR-005 embedded on Databricks, prototype local | Proposed | Keeps Databricks identity and governance | Stage 3 |
| ADR-006 engagement entitlements | Proposed | Fail closed plus backstop | CONTRACT-035, UMF `related` proof |
| ADR-007 retire praxis plug-in platform | Proposed | One platform per concern | Stage 4 |
| ADR-008 UMF records and Tether journal | Proposed | One migration path, row rules cover state | message ownership question |
| ADR-009 personas | Proposed | Kinds are organization content | role-narrowing request |
| ADR-010 audit semantics | Proposed | Joined trace is the record | OTLP sink |
| ADR-011 scheduled work | Proposed | Person-acting schedules need a host driver | owner decision on batten ADR-027 |

## Risks

From plan B.4:
1. **Tether integration untested.** pydantic-ai dependencies must stay inside the
   `batten-tether` wheel; the attempt recorder must thread through batten's budget and ledger;
   distribution names differ (`novirhiza-tether` versus `novirhyza-*`). Fallback, a batten-native
   session, costs about 15-20 more days and contradicts batten's architecture.
2. **`related` rule unproven in batten.** Fallback `via`, then an app-side guard. Negation needs
   an upstream UMF change.
3. **Deterministic double passes by construction.** Port praxis's demo model rules, keep
   cassettes beside the eval file, run `needs_model` cases by hand.
4. **Eval fidelity.** praxis graders depend on the `denied:` prefix and the `doc-*` citation
   pattern. Keep both and record the praxis commit copied.
5. **Turn timeout and cross-process streaming.** The turn runs as a host task with its own
   deadline. Provisional text is visible only in the owning process; Databricks needs sticky
   routing or a relay.
6. **Allow-by-default host.** batten admits every operation when no grants are declared today
   (`packages/batten-local/src/batten/hosting/databricks/identity.py:431-436`).
7. **CI wiring.** Unlisted native test directories or TS configs silently do not run.
8. **UMF on Lakebase.** An open UMF issue refuses `HostedTables` install on Lakebase. It does not
   block the prototype; it blocks the same model in Stage 3.
9. **Dependency on Proposed records.** Every batten record above is unaccepted. A rejection moves
   the concern back to Quoin or to an ADR here.

## Sources

- Plan: batten docs/helix/plan-praxis-on-batten.md (draft), sections A.1-A.6, B.1-B.4.
- Gap analysis: batten docs/helix/gap-analysis-praxis-on-batten.md (draft).
- batten records ADR-021..030, CONTRACT-001..045 at batten `973de25` plus the proposed records.
- Tether 0.3.2 (`8547d8b`): CONTRACT-001..003, ADR-017, ADR-018.
- praxis-harness origin/main 9ac842eb: `praxis/harness.py`, `praxis/authz.py`,
  `praxis/entitlements.py`, `praxis/audit.py`, `praxis/tracing.py`, praxis's document-query plug-in.
