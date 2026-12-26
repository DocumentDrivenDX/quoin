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

**Dependency state.** Quoin consumes only adopted batten records, batten ROADMAP items and
batten feature requests; the [Batten dependency register](#batten-dependency-register) lists
each. Tether 0.3.2 contracts CONTRACT-001..003 are built and released.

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
4. **Neutral proofs.** batten proves mechanism on its existing approval desk (`examples/approval-desk`, batten SD-010).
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
| MCP tool servers | External | Later tool sources (BFR-06 deferred) | MCP (hosted, remote) |
| OTel collector | External | Receives audit spans and events | OTLP/HTTP |

```mermaid
%% id: quoin-context
graph TB
  fe[Analyst] --> q[Quoin app]
  adm[Organization administrator] --> q
  op[Operator] -->|deploy, ledger grants| q
  idp[Identity provider / Apps proxy] -->|person, OBO token| q
  q -->|interactive model calls as the person| gw[Model gateway]
  q -->|interactive governed reads as the person| dp[Organization data platform]
  q -.->|later, BFR-06| mcp[MCP tool servers]
  q -->|OTLP spans and audit events| otel[OTel collector]
```

## Level 2: Container Diagram

| Container | Technology | Responsibilities | Communication |
|---|---|---|---|
| Quoin app process | Python 3, Starlette ASGI root, batten host (local, or ROADMAP (generic host profiles, `embedded`) embedded), Tether via `batten.tether` | Domain operations, entitlement provider, agent profiles, routes for SPA, health, readiness | HTTPS JSON (`POST /api/operations/{op}`), SSE turn route (CONTRACT-033) |
| Quoin SPA | TypeScript, React, `@ux-builder/ui` (prototype: authored TS page, no React) | Session UI, streamed answers, confirmations, artifacts, PDF viewer, admin | HTTPS, SSE |
| Application schema | PostgreSQL 18 (local pgserver; Lakebase in production) | Quoin UMF records: persons, engagements, grants, exclusions, access table, documents, sessions | SQL with UMF row rules (native RLS) |
| batten capability schema | PostgreSQL 18, schema `batten_store` (ADR-021) | Ledger, messaging | SQL, owned by batten |
| Tether store | PostgreSQL 18, schema `batten_agent` (CONTRACT-033) | Turn lease, turn journal, pending approvals | SQL, owned by Tether under batten ADR-021 rules |
| Worker pool (Stage 4) | `batten.workers` (ROADMAP (worker transport)) | Sandboxed tool servers and admitted plug-in code | JSON-RPC over a broker |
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
    bh[batten host: gate, ledger, model aliases, audit, jobs]
    bt[batten.tether -> Tether engine]
  end
  bh --> appdb[(Application schema)]
  bh --> bstore[(batten_store)]
  bt --> tstore[(batten_agent: Tether store)]
  bt --> bh
  bh -->|OBO when interactive, batch identity for jobs| gw[Model gateway]
  bh -->|OTLP| otel[OTel collector]
  bh -.Stage 4.-> wk[Worker pool]
  pipe[Corpus pipeline] --> appdb
```

## Level 3: Components of the Quoin app

| Component | Purpose | Batten or Tether surface it fills | FEAT | ADR |
|---|---|---|---|---|
| Domain records | `Person`, `Engagement`, `EngagementGrant`, `Exclusion`, `EngagementAccess`, `DocumentAccess`, `Document`, `Session`, artifacts, annotations | UMF model; row rules `owner`, `via`, `related`, `jsonb` (batten feature request BFR-02) | FEAT-002, FEAT-009 | ADR-008 |
| Domain operations | Engagement queries, document reads, artifact writes, admin; later company research and topic watch | batten operations (CONTRACT-001); as tools via CONTRACT-032 | FEAT-007, FEAT-012 | ADR-001 |
| Agent workflows | `engagement-qa`, `company-research`, `topic-watch`: instructions, model alias, operation tools, ordered states with `when` facts, a tool subset and a prompt section per state, eval file | batten CONTRACT-033 agent workflow declaration (`batten.agent/1`) | FEAT-006, FEAT-012, FEAT-013, FEAT-014, FEAT-016 | ADR-002, ADR-007 |
| Workflow facts | `engagement_held`, `subject_confirmed`, `sources_archived`, `draft_saved`, `watch_confirmed`: async booleans over Quoin records and the session's held scope | CONTRACT-033 registered facts | FEAT-012 | ADR-003 |
| Engagement entitlement data | `batten.entitlements` declaration (kinds `engagement`, `document` with parent `engagement` and a `resolve` operation; actions `read`, `write`, `manage`, each operation declaring the action it performs); allow rows for teams and deny rows for exclusions; fills `EngagementAccess` and `DocumentAccess` from effective `read` permission | batten CONTRACT-035 (Proposed, merged in batten PR 80) and the `related` row rule (BFR-02) | FEAT-002 | ADR-006 |
| Workflow tool rules | The withheld-term check for `company-research`: each web operation checks its validated query and URL before egress | Quoin operation code behind batten egress (CONTRACT-029), invoked as a CONTRACT-032 tool | FEAT-013 | ADR-003 |
| Persona service | Persona id, kinds, picker, identity map, staff-directory identifier | batten roles, `groupRoles`, ROADMAP (group admission) | FEAT-003 | ADR-009 |
| Audit attribute declarations | `engagement`, `workflow`, `workflow_version`, `persona_kind` and event kinds | BFR-04 `attributes` slots | FEAT-004 | ADR-010 |
| Policy values | Injection-scan rule list, step ceilings, skills text | Tether `ResultGuard` and provider hooks | FEAT-006 | ADR-003 |
| UI | SPA, CSP, deep links, PDF viewer, admin | First UI: authored pages on the approval-desk pattern with Tether's browser packages over the CONTRACT-033 routes; SPA and frames later (BFR-10 deferred) | FEAT-017 | ADR-005, ADR-007 |
| Deployment | Bundle targets, settings layers, `/health`, `/ready`, model probes; MCP probes once BFR-06 is reopened | ROADMAP (generic host profiles, `embedded`), ROADMAP (readiness, CONTRACT-001) | FEAT-018 | ADR-005 |
| Schedules | Topic-watch collection, run as the application's batch identity | batten CONTRACT-020, CONTRACT-021 on the platform scheduler (ADR-018) | FEAT-014, FEAT-015 | ADR-011 |

## Batten dependency register

Quoin cites only what batten has adopted. batten PR 78 merged four Proposed records and one
amendment into batten main: ADR-022 (the agent loop is Tether's, bound by `batten.tether`),
CONTRACT-032 (operations as model tools), CONTRACT-033 (agent sessions and agent workflows, with
workflow states), SD-010 (their build plan) and an amendment to CONTRACT-024 (agent tool and
stream calls through an alias with a per-alias identity mode). It also restated ADR-020 as
covering UMF record workflows only and added three ROADMAP follow-ups. The state columns below
describe batten main at `ec4f6b3` (2026-12-15). Every other Quoin need is one of: an existing batten record, a batten ROADMAP item, a
**batten feature request** (BFR, below) or Quoin code. Nothing is both. batten PR 80 later merged
CONTRACT-035 (resource entitlements).

### Adopted and existing records Quoin consumes

| Need | batten record | State |
|---|---|---|
| Host runtime, operations, identity gate | CONTRACT-001, CONTRACT-012 | Built |
| UMF tables with row rules `owner`, `any`, `deny` | `umf_postgres` | Built |
| Permission ledger, secrets, egress | CONTRACT-027, CONTRACT-028, CONTRACT-029 | Built |
| Governed data as the person | CONTRACT-017 | Built v1 |
| Scheduled jobs and background runs | CONTRACT-020, CONTRACT-021, ADR-018 | Built (local SQLite; Databricks Jobs) |
| Notifications, realtime, vector search, graph data | CONTRACT-022, CONTRACT-023, CONTRACT-026, CONTRACT-018 | Built (remaining work on ROADMAP) |
| Object storage | CONTRACT-006 | Built (Volumes adapter `read_range` only) |
| Agent loop binding | ADR-022 | Built (`batten.tether`) |
| Operations as model tools | CONTRACT-032 | Built |
| Agent sessions, agent workflows with states, the `authorize` hook, audit frames | CONTRACT-033 | Built, except a way to set the scope a session holds |
| Resource entitlements; deny by default when no grants are declared (rule 7) | CONTRACT-035 | Rule 7 and the row backstop of rule 6 built; the rest is not |
| Streamed tool-calling model calls; per-alias caller or application identity | CONTRACT-024 amendment | Built |
| UMF record workflows (not agent workflows) | ADR-020 | Proposed |
| Tether model port, engine, journal | Tether CONTRACT-001..003 | Built (0.3.2) |

### batten ROADMAP items Quoin waits on

| Need | ROADMAP item |
|---|---|
| Group admission with a default role (FR-19) | "Production identity"; batten SD-022, proposed. In the pin: with UMF tables a group admits only the people the operator has added. Quoin has not configured or rehearsed it |
| People added after the tables are installed | In the pin: `tables-migrate --add-person` (batten SD-022). Not rehearsed by Quoin |
| Readiness report and probes; an observations exporter | "Readiness and observations (CONTRACT-001)" follow-up |
| A person's token held for a whole streamed turn | "Credential hold (CONTRACT-017)" follow-up |
| `embedded` host profile | "Generic host profiles" (CONTRACT-004) |
| Sandboxed worker transport | "Worker transport" (`batten.workers`) |
| Wheel inspection and digests | "Packaging" (`batten.packaging`) |
| Portable doubles and conformance runners | "Testing helpers" (`batten.testing`) |
| Browser client for frames and downloads | "Browser client" |

### batten feature requests (BFR)

Owner decisions of 2026-12-14. *Adopted*: merged in batten as a Proposed record, not built. *Sent*:
with batten; the Quoin need is open until batten adopts it, and Quoin does not build the mechanism
itself. *Built*: in batten main as the state says. *Deferred*: not sent; Quoin designs without it. *Dropped*: Quoin no longer needs it.

| ID | Status | Request | Quoin need | Plan id it replaces |
|---|---|---|---|---|
| BFR-01 | Adopted: CONTRACT-035 (batten PR 80); the check is not built | **Resource entitlements.** Allow and deny rows with typed subjects, parents resolved from the record as the caller, fail-closed decisions, refusals mapped per surface (ADR-006). | FEAT-002, ADR-006 | CONTRACT-035 |
| BFR-02 | Built for `related` and `via`; a `json` field is refused at install | **Row-rule qualification.** `related`, `via` and `jsonb` proved on `umf_postgres`, as the backstop for CONTRACT-035. | Exclusion backstop (ADR-006) | ADR-028 test matrix |
| BFR-03 | Deferred | **Leased runs and host-driven schedules.** Quoin uses the platform scheduler through batten CONTRACT-020/021 and ADR-018; no job acts as a person. | FEAT-014, FEAT-015, ADR-011 | ADR-026, ADR-027 |
| BFR-04 | Partly built: export, `traceparent`, and attributes on operation and model-call frames. Agent tool and refusal frames carry none | **Audit export.** OTLP export, `traceparent` propagation, application attribute slots and denial capture on top of CONTRACT-033 audit frames. | FEAT-004, ADR-010 | CONTRACT-036 |
| BFR-05 | Egress as the person built for Databricks; per-person Lakebase roles are not | **Delegated person credentials beyond the hold.** On-behalf-of tokens for egress, and per-person Lakebase roles. The MCP half waits with BFR-06. | FEAT-003, FEAT-005 | CONTRACT-037 |
| BFR-06 | Deferred | **MCP client tool sources.** MCP waits for Tether. Until then every tool is a batten operation. | FEAT-008 | CONTRACT-034 |
| BFR-07 | Keyword search and the extractor port built; approximate search is not | **Document retrieval.** Keyword and approximate search and an extractor port over CONTRACT-026 vectors. | FEAT-011 | CONTRACT-042 |
| BFR-08 | Transfers built for the local and the Databricks hosts, not run on a workspace; per-operation time limits built for the local host; streamed outcomes are not | **File and stream transport.** Upload tokens, single-use downloads, streamed outcomes and per-operation time limits for non-agent operations. | FEAT-009, FEAT-011, FEAT-017 | CONTRACT-043 |
| BFR-09 | Dropped | **Runtime artifact admission.** Plug-ins ship as reviewed releases. | None | ADR-025, CONTRACT-038, ADR-030 |
| BFR-10 | Deferred | **Embedded UI delivery.** The first UI follows the approval-desk pattern and uses Tether's browser packages (`@tether/client`, `@tether/react`, `@tether/ui`); no SPA route helper or frames. | FEAT-017 | ADR-029 |
| BFR-11 | Built | **Governed-data named statements and a grants report** (CONTRACT-017 v2). | FEAT-010, FEAT-002 | CONTRACT-017 v2 |

### Quoin code

Domain records, policy data and their fill rules; workflow facts, prompts, state tables and
evaluation suites; personas; audit semantics declared into batten's slots; deployment settings
and probes. Conversational state Quoin lists is UMF records over batten tables (ADR-008); session
and turn state is Tether's journal. A durable per-key event log (plan CONTRACT-044) is not
requested: Tether's follow covers agent turns.

## Module boundaries

**Source Applicability**: source-free; no Quoin code exists yet; the first module plan lands with
the implementation plan (prototype task K13). Boundary to enforce then: Quoin imports batten and
Tether only through their public packages; Quoin never imports Tether directly where
`batten.tether` serves the need (ADR-002); no Quoin domain noun enters batten or Tether.

## Deployment

| Component | Infrastructure | Instances | Scaling | Backup / recovery |
|---|---|---|---|---|
| Prototype | batten local host, pgserver PostgreSQL 18, loopback origin only | 1 process | none | none; fabricated seed rebuilt on init |
| Production app | Databricks App; Quoin ASGI root opening a ROADMAP (generic host profiles, `embedded`) embedded host | Open: Apps instance count | Open | Stateless; drain via batten `drain()` |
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
    app -->|interactive: OBO| gw
    app -->|interactive: as the person| uc
    jobs -->|batch identity| gw
    jobs -->|batch identity, Quoin's own corpus| uc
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
  an interim under ROADMAP (generic host profiles, `embedded`)'s schema rules (ADR-008). Streaming across instances needs sticky
  routing or a relay (risk 5).

## Data Flow

One governed turn, end to end.

```mermaid
%% id: quoin-turn
sequenceDiagram
  participant U as Analyst (SPA)
  participant H as batten host gate
  participant T as Tether engine (batten.tether)
  participant M as batten model alias (CONTRACT-024)
  participant E as batten entitlements (CONTRACT-035) over Quoin rows
  participant D as Application schema
  U->>H: POST turn (SSE), session, message
  H->>H: identity, admission, deny by default (CONTRACT-035 rule 7)
  H->>T: run turn under lease (Tether store)
  T->>T: resolve state from facts; hide tools the state does not offer
  T->>M: stream with tools (alias, budget, audit)
  M-->>T: tool call read_document(document_id)
  T->>T: before_call: recompute state; refuse state_tool_not_offered
  T->>E: before_call: resolve document's engagement as the caller; compare with held scope
  alt resolved engagement differs from held
    E-->>T: Refusal x.batten.denied, audit outside_scope (nothing invoked)
  else held engagement, document refused
    E-->>T: Refusal x.batten.denied, audit not_entitled: document hidden (nothing invoked)
  else entitled
    T->>H: invoke operation as tool (CONTRACT-032)
    H->>E: decide(person, read, document, id) (CONTRACT-035)
    H->>D: read with related(DocumentAccess) row rule
    D-->>H: row
    H-->>T: tool result
  end
  T-->>U: deltas, tool rows, final (journal, follow)
```

Failure paths: provider error gives `entitlement_unavailable` with no table query; a concurrent
turn is refused by the lease; a killed turn recovers as `interrupted`; a reload follows the
journal without duplicate text (plan B.2, M3, M5, M6).

## Cross-cutting concerns

- **Security (OR-6).** Deny by default with typed denials. Two enforcement layers for engagements:
  batten CONTRACT-035 before invoke, and the `related` row rule as backstop (ADR-006). Tool
  results pass Tether's `ResultGuard` with Quoin's injection-scan rules. Plug-ins ship as
  reviewed releases; nothing is admitted at run time.
- **Audit (OR-6).** Every model and tool call yields a frame with Quoin attributes; the
  record is the batten host's append-only table, written in the same call, and a failed
  start row refuses the call; some of the agent's entries are written in the background
  and a loss shows only in the App's log (ADR-010). The gateway's records may be joined
  by session id if the gateway keeps the request tags (ADR-010, open question); an
  exported trace is a copy. Audit carries no document text.
- **Data (OR-5).** Fabricated fixtures only. Domain state is UMF records; turn coordination is
  Tether's store (ADR-008). Engagement close, retention and hold are Quoin's.
- **Whose identity a call uses.** In production, an interactive operation calls models, governed
  data and egress as the person (OBO) when its alias or binding is in caller mode (the CONTRACT-024
  amendment, CONTRACT-017, BFR-05), and never falls back to the application. Scheduled and
  background work never uses OBO: its egress, its model calls (application-mode aliases) and its
  data access run as the application's batch identity (ADR-011). Batch work reads public sources
  and Quoin's own records; it makes no CONTRACT-017 governed read, which is person-only.
- **Identity.** Persona is Quoin data over batten roles and groups (ADR-009).

## Quality attributes

| Attribute | Target | Strategy | Verification |
|---|---|---|---|
| Authorization | 0 rows of a non-entitled or excluded engagement reach a tool result or the page | Port plus row-rule backstop | Plan M3 and M8 native tests; Playwright "no sentinel text" check |
| Deny by default | 100% of operations without a declared grant are refused | batten CONTRACT-035 rule 7 | A test that fails if open behaviour returns (plan B.4, risk 6) |
| Audit completeness | 1 audit frame per model call and per tool call, including denials, with `engagement` and `workflow` attributes | BFR-04 | Native test counting frames per scripted turn |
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
| ADR-006 engagement entitlements | Proposed | Fail closed plus backstop | CONTRACT-035 built, UMF `related` proof (BFR-02) |
| ADR-007 retire praxis plug-in platform | Proposed | One platform per concern | Stage 4 |
| ADR-008 UMF records and Tether journal | Proposed | One migration path, row rules cover state | message ownership question |
| ADR-009 personas | Proposed | Kinds are organization content | role-narrowing request |
| ADR-010 audit semantics | Accepted as amended (owner, 2026-12-25) | The host's table is the record | retention and readers before real client records |
| ADR-011 scheduled work | Accepted | Platform scheduler; no job acts as a person | BFR-03 deferred |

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
- batten main after PR 78: ADR-018..022, CONTRACT-001..030, CONTRACT-032, CONTRACT-033, SD-010 and
  ROADMAP.md; CONTRACT-035 from PR 80.
- Tether 0.3.2 (`8547d8b`): CONTRACT-001..003, ADR-017, ADR-018.
- praxis-harness origin/main 9ac842eb: `praxis/harness.py`, `praxis/authz.py`,
  `praxis/entitlements.py`, `praxis/audit.py`, `praxis/tracing.py`, praxis's document-query plug-in.
