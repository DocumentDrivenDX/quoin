---
ddx:
  id: quoin.implementation-plan
  type: implementation-plan
  activity: build
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.architecture
      kind: informed_by
    - id: quoin.test-plan
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-002
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-005
      kind: informed_by
---

# Implementation Plan

**Status**: The prototype (M8, task K13) is in progress; see [Progress](#progress). This plan sequences the prototype (engagement-qa on the
local PostgreSQL host) and then the stages toward full praxis parity. Readiness of this plan
does not authorize implementation.

Source: batten docs/helix/plan-praxis-on-batten.md (draft), section B ("the plan"), re-homed to
this repository. The plan's working package `praxis2` is `novirhyza-quoin` here (working name,
ADR-004). Praxis sources are praxis-harness origin/main 9ac842eb. Batten baseline `973de25`;
Tether `novirhiza-tether` 0.3.2; UMF 0.10.18.

**Owner answers already given (2026-12-14).**
- Plan C Q1: Quoin adopts Tether as its agent loop, bound by `batten.tether` (ADR-002).
- Plan C Q2: Quoin lives in a new repository, DocumentDrivenDX/quoin (ADR-004).

## Scope

**Governing artifacts.**
- [PRD](../01-frame/prd.md) (OR-1 to OR-7) and the feature specs FEAT-001 to FEAT-018.
- [Architecture](../02-design/architecture.md); ADR-001 (batten app), ADR-002 (Tether),
  ADR-003 (ownership boundary), ADR-005 (local prototype, embedded production), ADR-006
  (engagement entitlements), ADR-010 (audit).
- [Praxis parity matrix](../02-design/solution-designs/SD-001-praxis-feature-parity.md).
- [Test plan](../03-test/test-plan.md).
- Batten and Tether records named below are cited as plain text. Most are **Proposed and
  unwritten** (plan A.3). This plan depends on them being written in batten first.

## Shared Constraints

- Mechanism goes to batten, agent mechanism to Tether, and domain policy and content to Quoin
  (ADR-003). Quoin builds no loop, identity parser, queue or audit sink (OR-3, OR-4).
- Batten's tree and CI carry no domain nouns. Batten proves each mechanism on its existing
  approval desk (`examples/approval-desk`), as batten SD-010 does; engagement-qa lives only in
  this repository (plan A.1 refinement 4). No new batten example app is built.
- Fabricated data only; no client or organization names anywhere (OR-5).
- Deny by default and typed denials on every governed operation (OR-6).
- Every slice ends with a check CI can run (unit, native or Playwright; see
  [test plan](../03-test/test-plan.md#build-commands)).

## Prototype shape (plan B.1)

Two apps run on the same mechanism. Departure from plan B.1: the plan's new `doc-desk` example
is replaced by batten's existing approval desk, which batten SD-010 already uses for M2-M7.

- **batten `examples/approval-desk`** (exists). The acceptance app for every batten mechanism the
  prototype adds, as batten SD-010 and CONTRACT-035 conformance already use it: kind `request`,
  action `decide`, allow rows for a reviewer group, a deny row for one reviewer on one request, and
  one agent workflow whose `decide` tool is state-gated (CONTRACT-033 conformance 5). Scope
  resolved from data is proved on CONTRACT-035's test kind with a parent (conformance 6).
- **Quoin `engagement-qa`** (this repository, package `novirhyza-quoin`). The same structure with
  engagements, engagement teams, exclusions and personas. It carries praxis's `prompt.md` and
  praxis's document-query evaluation file (5 cases). It runs on released batten wheels on the
  local host.

**In scope.**
- UMF records using `related`, `via` and `jsonb`, with fabricated seed data.
- The entitlement port as the first check, with the row-rule backstop behind it.
- Deny-by-default grants and typed denials.
- a batten model alias (CONTRACT-024 amendment) with a scripted double.
- Operations as tools, and Tether through `batten.tether`.
- The turn SSE route and follow.
- Audit attributes and denial capture.
- The eval runner in CI.
- An authored TypeScript page with a streamed answer (the approval-desk pattern, no React).

**Out of scope.** Databricks, Lakebase (blocked on an upstream UMF issue), OBO, AI Gateway, MCP, workers, uploads,
vector search, persona switching, plug-in admission, schedules, Cloudflare, and live-model
runs in CI.

**Data model.**
- approval desk (batten, exists): its request records plus CONTRACT-035 entitlement rows and
  the access record used as the backstop. Session, turn and message state lives in Tether's
  journal. App records hold only what the UI lists.
- engagement-qa (Quoin), as built in `src/novirhyza_quoin/model.py`:
  - `Engagement` and `Document`.
  - `Entitlement`: allow and deny rows in the shape batten CONTRACT-035 reads. They replace separate
    grant and exclusion records (ADR-006 decision 3). Nobody reads them through the host.
  - `EngagementAccess` and `DocumentAccess`: one row per resource and person who may read it,
    computed from the entitlement rows (`policy.py`), seeded at install and recomputed when the
    entitlement rows change (`access.py`). `Engagement` and `Document` are read through a `related` rule on them.
  - `Session`: the agent session id, its owner and its engagement. The row rules let the owner
    add it once, only for an engagement they may read, and let nobody change it.
  - People are the local host's fixtures. A `Person` record waits for personas (FEAT-003).
- Seeds come from praxis's fabricated organization rows (praxis's fabricated organization-data plug-in), plus one excluded
  engagement and a fabricated person excluded from that engagement.

**Two-layer enforcement.**
1. batten CONTRACT-035 (Proposed, merged in batten PR 80) checks the operation's declared resource,
   the document id, resolving its engagement from the record as the caller, before invoke. Refusals
   follow ADR-006: `not_entitled`, `excluded`, `resource_required`, `entitlement_unavailable` on
   `Host.invoke`; `x.batten.denied` at agent dispatch, with `outside_scope`, `excluded` or
   `not_entitled` in audit;
   Tether `policy_denied` when the held engagement is revoked.
2. The UMF `related` rule over `DocumentAccess` is the backstop. A direct read returns only
   permitted documents: an engagement exclusion hides them all, a document deny row hides only
   that document.

## Implementation Slices

### Milestones M0-M8 (plan B.2)

Checks: **unit** is the `check` job. **Native** is `pytest -m integration` on pgserver, and its
directory must be listed in the native CI job. **Playwright** is `bun run test:native`. M0 to M7
land in batten (and Tether). M8 lands here.

| # | Milestone | Acceptance | Batten gap forced |
|---|---|---|---|
| M0 | Decisions and records | Owner answers C Q1-Q3 (Q1, Q2 answered). Batten ADR-022, CONTRACT-032, CONTRACT-033 (agent sessions and agent workflows, with workflow states), SD-010 and the CONTRACT-024 amendment are merged as Proposed (batten PR 78). The plan's other batten ids were not adopted; CONTRACT-035 (resource entitlements) is merged as Proposed (batten PR 80), and the status of every other need is in the architecture's dependency register; BFR-02 (row-rule qualification) is sent. | — |
| M1 | UMF rule matrix | native: a neutral fixture in batten `tests/umf_postgres` proves `related`, `via` and `jsonb` on local `umf_postgres` (a person sees only related rows; a `jsonb` round trip). On failure, file upstream and use an app-side guard as the interim. | BFR-02 test matrix |
| M2 | Approval-desk entitlement data and seed | native: init on pgserver; entitlement rows and access record seeded; a reviewer with an allow row lists requests and one with none sees nothing | approval-desk entitlement declaration and seed (no new example wiring) |
| M3 | Entitlements, deny by default, typed denials, audit | native: allowed read; `not_entitled`; a `decide` deny on a readable request gives `excluded` (the desk's `decide` declares action `decide`, its reads `read`); a record hidden by a deny row gives `not_entitled`; provider failure gives `entitlement_unavailable` with no table query; missing input gives `resource_required`; an ungranted operation under `grants: required` is denied; denial frames carry the code and app attributes and no document text | CONTRACT-035 resource entitlements with Quoin policy data; deny by default (CONTRACT-035 rule 7, local); audit attributes and denial frames |
| M4 | Model v2 and tools | unit: the stream yields deltas then one completion; tool calls round-trip; a caller-mode alias with no credential is refused before the backend; audit has no text; v1 unchanged; tool spec matches the operation schema; invalid arguments mean no invoke; a denied invoke gives a typed denied tool result; idempotent replay | the CONTRACT-024 amendment, CONTRACT-032 |
| M5 | Tether turn in the approval desk | native: a scripted turn lists, reads, answers (`final`); a tool the current state does not offer is refused `state_tool_not_offered` with no invoke, and the next step offers it once the fact holds; the step limit stops a looping double; a policy denial is recorded and shown to the model; a concurrent turn is refused; a killed turn is recovered as `interrupted`; follow replays a finished turn | ADR-022, CONTRACT-033 (binding, store under ADR-021, workflow states: CONTRACT-033 conformance 5) |
| M6 | Turn transport and UI | Playwright: the answer grows in at least 3 steps; the tool row appears before the text; a `decide` on a request the reviewer is excluded from ends `denied` with no sentinel text on the page; pre-stream 403; reload mid-turn completes from follow without duplicate text; a second tab follows; actor change gives 409; axe passes | CONTRACT-033 HTTP |
| M7 | Eval runner | native: approval-desk JSONL cases pass on a `ReplayModel` cassette; `needs_model` cases are skipped and recorded | Tether testing graders |
| M8 | Quoin engagement-qa | in this repository's CI on batten wheels: the ported evaluation cases pass on the double (the `needs_model` case is manual); in state `choose` a scripted `read_document` is refused `state_tool_not_offered` and nothing is invoked, and after `engagement_held` the same call succeeds; a `read_document` on a document of another engagement the person is also entitled to is refused `x.batten.denied` (audit `outside_scope`) in a session pinned to the first; a document with its own `read` deny row is refused `x.batten.denied` (audit `not_entitled`) while the session goes on; an excluded person gets `not_entitled` on `Host.invoke` while the direct read returns nothing (backstop); a `write`-only deny on a readable document leaves `read_document` working and refuses `annotate_document` (action `write`) with `excluded`; a direct read hides only the individually denied sibling document; a person cannot read another person's session; Playwright mirrors M6 | none new; proves the boundary |

**Dependencies.** M1, M4 and the M3 port start at once. M2 needs M1. M3 needs M2. M5 needs M3
and M4. M6 and M7 need M5. M8 needs M6 and M7.

```mermaid
flowchart LR
  M0 --> M1 --> M2 --> M3 --> M5
  M4 --> M5
  M5 --> M6 --> M8
  M5 --> M7 --> M8
```

### Tasks K1-K13 (plan B.3)

Repos: **B** = DocumentDrivenDX/batten, **T** = Tether, **Q** = DocumentDrivenDX/quoin. Branches
follow the `easel/<name>` convention. Each task is a reviewable change with its milestone's
check as the validation gate.

| Task | Repo, branch | Depends on | Output | Estimate |
|---|---|---|---|---|
| K1 Draft the prototype design records | B `easel/praxis-records` | owner answers | M0 | 4d |
| K2 UMF rule matrix (`related`, `via`, `jsonb`) | B `easel/umf-rule-matrix` | — | M1 | 4d |
| K3 Approval-desk entitlement declaration, rows, access record and seed | B `easel/desk-entitlements` | K2 (rules) | M2 | 2d |
| K4 CONTRACT-035 resource entitlements, policy-data binding, `Host.invoke` enforcement, typed reasons | B `easel/entitlements` | — (K3 for native tests) | M3 | 7d |
| K5 Deny by default (CONTRACT-035 rule 7): local `grants: required` | B `easel/grants-required` | — | M3 | 2d |
| K6 Audit attributes and denial capture | B `easel/audit-attributes` | K4 | M3 | 3d |
| K7 CONTRACT-024 amendment: streamed tool calls through an alias, and a scripted backend | B `easel/model-v2` | — | M4 | 5d |
| K8 Operation-to-tool binding | B `easel/operation-tools` | K7 types | M4 | 4d |
| K9 `packages/batten-tether`: model port, policy, audit sink, tool provider, PostgreSQL store binding; boundary model | B `easel/batten-tether` | K7, K8 | M5 | 10d |
| K10 Tether changes K9 needs (extension points, pin) | T `easel/batten-binding` | K9 findings | M5 | 0-3d |
| K11 Turn SSE route, follow route, shared frame writer; approval-desk UI and Playwright | B `easel/agent-turn-ui` | K9 | M6 | 7d |
| K12 Eval runner over praxis's JSONL format (Tether testing) | T or B `easel/eval-runner` | K9 | M7 | 3d |
| K13 Quoin engagement-qa: model, seed, access hook, provider, agent workflow with its state table and the `engagement_held` fact, prompts, evals, UI | Q `easel/engagement-qa` | K3-K12 released as wheels | M8 | 6d |

**Day one.** K2, K4, K5 and K7 start. K1 drafts are ready for review on day one.

**Before K13 in this repository.** K13 first adds the boundary check named in the
[test plan](../03-test/test-plan.md#build-commands): the import rules, a forbidden-import
negative control, and the CI-wiring check. No feature code lands before that check runs in CI.

### Effort and calendar (plan B.5)

| Area | Engineer-days |
|---|---|
| Records (K1) | 4 |
| Data and entitlement (K2-K6) | 18 |
| Model, tools, Tether binding (K7-K10) | 19-22 |
| Transport, UI, evals (K11-K12) | 10 |
| Quoin engagement-qa (K13) | 6 |
| **Total** | **57-60**, plus 20 % contingency for Tether integration: about **68** |

The critical path is K7, K8, K9, K11, then K13. With four engineers in parallel, M8 is about
5 weeks out. With two engineers it is about 8 weeks.

## Post-prototype stages

Each stage ends with a check CI can run. A capability counts toward parity when its row in
[SD-001](../02-design/solution-designs/SD-001-praxis-feature-parity.md) is carried with its
ported eval suite passing, retired into batten or Tether, or dropped with a recorded reason
(OR-1).

| Stage | Content | FEATs advanced | Batten / Tether records needed (Proposed) | Size |
|---|---|---|---|---|
| Prototype (M0-M8) | engagement-qa on the local host | FEAT-001, FEAT-002, FEAT-003 (no persona switching), FEAT-004 (attributes, denials), FEAT-005 (double only), FEAT-007 (read tools), FEAT-012 (engagement-qa only), FEAT-016, FEAT-017 (authored page), FEAT-018 (local host) | batten ADR-022, CONTRACT-032, CONTRACT-033 and SD-010 (merged); the rest of the plan's ids are not batten records | ~68 engineer-days |
| Stage 3: embedded on Databricks | Quoin's FastAPI app runs with batten's gate, ledger, governed reads, stores and jobs embedded (batten CONTRACT-004 `embedded`). Batten identity replaces praxis identity. Group admission, in batten at the pin and not yet configured by Quoin (FR-19); the first deployment has two named people, fixed at install, and invented data. OBO for interactive model calls, with a hold that outlives a streamed turn. Readiness probes. Lakebase credentials. Tether's Databricks adapter replaces praxis gateway code. Sticky routing or a relay for provisional text. | FEAT-018 (embedded), FEAT-003 (batten identity, admission), FEAT-005 (OBO, AI Gateway, tiers), FEAT-004 (OTLP export, `traceparent`), FEAT-011 (corpus pipeline stays Quoin), FEAT-017 (authored pages with Tether's browser packages, CSP, PDF viewer) | ROADMAP: generic host profiles (`embedded`), readiness, group admission, credential hold; CONTRACT-035 rule 7 (deny by default); the CONTRACT-024 amendment (caller identity); BFR-04 (OTLP export), BFR-05 with BFR-11 (one CONTRACT-017 pass) | about 4-5 weeks hosting, plus 25-30 days identity and audit |
| Stage 4: convergence | One concern at a time: jobs and schedules on batten (first); workflow profiles; plug-in registry retired into composition and packaging; workers; the UMF emitter moved upstream; remaining workflows carried | FEAT-015 (jobs and schedules on the platform scheduler), FEAT-006 (profiles, registry, states, skills), FEAT-008 (workers), FEAT-010 (UMF packs), FEAT-009 (artifacts as UMF records), FEAT-012 to FEAT-014 (catalog, company research, topic watch), FEAT-001 (praxis loop fully retired) | BFR-07, BFR-08; CONTRACT-020, CONTRACT-021; ROADMAP worker transport; `batten.packaging`; the upstream UMF Lakebase issue | several L items; the UMF emitter lift is external |
| Stage 5: governance as batten concepts | Only if the owner chooses this over Quoin code: an entitlement provider backed by Truss, an OTLP audit sink with governance reporting (grants and policy report), and per-person Lakebase roles | FEAT-002 (grant-model provider), FEAT-004 (governance reporting), FEAT-003 (per-person Postgres authority), FEAT-010 (grant-model pack) | CONTRACT-035 (a second source of rows), BFR-11, BFR-05 (per-person Lakebase roles) | not sized |

The prototype already moves several gap-analysis Stage 5 items forward: deny by default, the
entitlement port and audit attributes. Stage 5 keeps only what still needs an owner choice.
Stage 6 (portability to a Workers/Postgres host) is out of this plan. Unscheduled, waiting on a
deferred request: person-acting jobs and leases (BFR-03), MCP (BFR-06), the SPA shell and frames
(BFR-10).

## Owner decisions gating each stage (plan C)

| Gate | Decision | State |
|---|---|---|
| Prototype | Q1 Tether as agent loop | Answered: yes (ADR-002) |
| Prototype | Q2 Where Quoin lives | Answered: new repository DocumentDrivenDX/quoin (ADR-004) |
| Prototype | Q3 Is a generic resource-entitlement port the right altitude? | Answered: a batten concept, CONTRACT-035 |
| Prototype (not blocking) | Final package name (`novirhyza-quoin` is a working name) | Open |
| Stage 3 | Q4 Clock ownership: may a batten host run a leased `host` schedule driver on Databricks (superseding batten ADR-018 decision 2)? | Answered: no; platform scheduler (ADR-011) |
| Stage 3 | Q5 Admission and defaults: admit any verified workspace person with a default role? `grants: required` as default now or on a new profile version? | Open |
| Stage 3 | Q6 Exclusions in storage: batch-written access table, or a negating UMF row rule upstream? | Open |
| Stage 3 | Q7 Migrations: Quoin migrates its own schema at startup while batten schemas use the provisioning identity? | Answered: never at startup. The provisioning identity installs every schema before a deploy |
| Stage 4 | Q8 Agent profile as a batten contract (CONTRACT-033); ADR-063 states inside it? | Answered: yes (batten PR 78) |
| Stage 4 | Q9 Runtime code admission; personal wheel tier; ledger as approval record? | Answered: dropped (BFR-09); reviewed releases |
| Stage 4 | Q10 UMF emitter moves to UMF/Weft; who owns the lift? | Open |
| Later | Q11 Frame envelope: rename and keep version 1, or a new version? | Waits with BFR-10 |
| Stage 4 | Q12 no batten record (not requested): realtime sibling or a log mode of `batten.messaging.channels/1`? | Open |
| Stage 4 | Q13 Document parsing, then Delta plus Vector Search: batten Databricks provider or Quoin corpus code? | Open |
| Stage 4 | Which praxis workflows are in scope for parity and which are dropped | Open |
| Stage 5 | Engagement authorization and audit as batten concepts, or Quoin code | Open |

## Execution Contract

- Authorization to implement is given separately by the owner, per stage. This plan does not
  grant it.
- Execute slices in dependency order through their milestone checks. Stop on an unanswered
  gating decision, a batten or Tether record not yet accepted, or an authority conflict.
- Estimates are engineer-days from the plan. There is no token estimate or spending ceiling
  yet; set one when execution is authorized.

## Progress

State on 2026-12-15. `pyproject.toml` names the batten commit this runs on.

| Slice of K13 | State |
|---|---|
| Import and CI-wiring gate | Built (`scripts/check_build.py`) |
| Package on the pinned batten commit | Built |
| Engagement records, seed and row rules | Built (`tests/engagements`) |
| The deployed model without rows, an operation that loads the fabricated ones, and a release without document search | Built (`fabricated.py`, `release.py`, `tests/engagements/test_loaded.py`). See the [deployment checklist](../05-deploy/deployment-checklist.md#what-the-rehearsal-found) |
| Agent workflow with its states, audit attributes on model calls, evals, restart recovery | Built (`tests/agent`), on an offline demo model |
| Audit export | Checked (`tests/agent/test_export.py`): batten's OTLP copy carries the engagement, workflow and version of each model call, and no document text. Tool and refusal frames wait for batten gap 4 |
| Delegated credentials | Checked: a model alias that calls as the person is refused before the provider when the session holds no credential. A local session never holds one |
| Page and browser checks | Built (`web/`, `tests/web`): streaming, refusals, reload, a second tab, a change of person, continuing after a killed host, axe |
| Document search | Built (`search.py`, `tests/engagements/test_search.py`): keywords only, on batten's search collection. The index proposes every match and the row rules decide before the ten-result limit applies, so a stale index displaces nothing; it holds at most 100 documents, which is batten's most results for one search. It is filled at install and says nothing about readers, so a change of access does not touch it |
| Access that changes while Quoin runs | Built (`access.py`, `tests/engagements/test_change_access.py`): an administrator adds or removes a team or an exclusion, with an optional end, and the access records are recomputed before the answer. A person's own are recomputed when they open the page. Not built: a page for the administrator, and any use of a team in a deployment, because the host cannot list a group's members yet |
| Typed entitlement refusals and the engagement lock | Built (`operations.py`, `sessions.py`, `tests/agent`) |

Company research (FEAT-013), on the same local host with fabricated public pages. It reads public
sources and the person's own research records, so it waits for neither gap 1 nor gap 2.

| Slice | State |
|---|---|
| Confirm the subject, then search and archive (`scope`, `collect`) | Built (`research.py`, `research_agent.py`, `tests/research`): facts from the records, withheld terms checked before any call out, calls out through batten's network egress with no person's credential |
| Draft, check and render the brief (`synthesize`, `review`) | Built (`brief.py`, `tests/research`): no web tool while drafting, every excerpt matched word for word against its archived page, nothing rendered while one fails |
| The page: confirm a subject, read the brief | Built (`web/research.ts`, `tests/web/research.spec.ts`): the confirmation form, the sources, both versions of the brief with a download |
| `read_attachment` | Not started; it needs uploads on the page |

Topic watch (FEAT-014), on the same host and the same fabricated public web.

| Slice | State |
|---|---|
| Define, confirm, change and pause a watch (`define`, `watch`) | Built (`watch.py`, `watch_agent.py`, `tests/watch`): the owner confirms the revision they read, any change is a draft again, withheld terms checked on every source address |
| The collection job: items, findings, coverage, skips (`list_findings`, `read_finding`) | Built (`collect.py`, `tests/watch/test_runs.py`): batten schedules and jobs, run as an identity of its own that nobody can use by signing in; `python -m novirhyza_quoin daily` (or `weekly`) runs one firing |
| Alerts, once per recipient and item version | Built (`alerts.py`, `tests/watch/test_alerts.py`) on batten notifications; the local host keeps the messages in memory and the `daily` command prints them |
| The page: start, confirm, pause and resume a watch; findings, coverage and alert counts | Built (`web/watch.ts`, `tests/web/watch.spec.ts`), with a browser check that stops the server, runs the schedule by its command and shows what it found |

**Batten gaps.** Reported to batten on 2026-12-15. Quoin does not build around them.

1. **Resource entitlements.** Closed by batten PRs 111 and 132. Quoin declares the engagement or document each operation is about
   (`operations.py`), and its tests pass: a hidden, absent or malformed document
   id gives `not_entitled`, an exclusion added later gives `excluded` at the next call, and rows that
   cannot be read give `entitlement_unavailable`.
2. **The engagement a session holds.** Closed by batten PRs 110 and 113. Quoin's own route
   starts each session about one engagement (`sessions.py`), and batten refuses a call about another
   one (MAT-07, `tests/agent`). A session that a client starts on batten's own route holds nothing
   and is offered no document tool.
3. **Access records written at run time.** Closed by batten PRs 114 and 128, which let a hook run
   listed table commands as the application's batch role. Scheduled runs use that (`collect.py`), and
   their identity has no database role and no row rule of its own. So do `change_access` and
   `refresh_access` (`access.py`, ADR-006 decision 5), which recompute the access records when an
   entitlement row changes and when a person opens the page. What is still open is who is on a team:
   the local host has a list, and a deployment has none until batten's directory can say. There
   `change_access` refuses a team (`team_not_known`), and exclusions work.
4. **Attributes on agent tool and refusal frames.** An operation's own frames carry the inputs it
   declares, and an agent's model-call frames carry what the host's `attributes` hook returns. Since
   batten PR 112 the frames for its tool calls, refusals and state changes carry that too.
5. **Evaluation cases that need an engagement.** `run_cases` gave a case no way to choose an
   engagement, and had no check for a refused tool or for text a reply must not contain. Since batten
   PR 120 it has all three (`held`, `refused`, `reply_not_contains`). It has no check for a
   citation. Those cases are still ordinary tests in `tests/agent`, and can move later.
6. **An agent store on the local host.** The deployed host provisions Tether's store and recovers
   interrupted turns. The local host did neither, so `host.py` calls batten's public
   `provision_agent_store`, `agent_store` and Tether's `recover_owner` on a database of its own in
   the local server. Since batten PRs 121 and 176 the local host does it when the application names
   an `agent_schema`, with `agent_client_limits` for long turns. `host.py` can drop its own code for
   that later; nothing needs it now.
7. **Stopping the local host with a page open.** On shutdown the local host ends its own event
   streams but not those of a mounted agent API, and it sets no limit on the wait. With one page open
   Ctrl-C never ends the process, not even a second one. A `timeout_graceful_shutdown` on its
   server would end it.
8. **Reading a public page from its own host.** Batten's network egress (CONTRACT-029) reaches only
   hosts an operator approved by exact name, which is right for a service and impossible for pages
   found by a search. So Quoin reads pages through one research provider's host, and no provider is
   chosen yet. Nothing stops on this while the provider is fabricated. A direct reader would need a
   batten rule for any public host, with a method and size limit.
9. **Reading records in a hook.** A hook holds the capability clients (egress, search) and the
   operation holds the table port, and neither gets the other. The withheld terms are a record that
   must be read before a call out, so `app.py` hands its own table port to the web hooks when the
   host opens it. A table client on the hook's context would replace that.
10. **Asking whether a person is still active.** A scheduled run must check its owner first (ADR-011),
   and batten gives an operation no way to ask about anyone but its caller. The local host's
   identities answer it (`identities.can`), so `host.py` hands that to the runs. The Databricks
   host offers nothing equivalent. Until a host answers, every owner counts as inactive and every
   run is skipped.
11. **The time a job may take.** A job's operation gets the host's ordinary limit for one call (30
   seconds), even when the operation declares a longer one, because its scope is opened without
   naming it. A first run over full sources with a real model may not finish. It loses nothing: the
   sources left show as not attempted and the next run continues. Closed: batten PR 124 gives a job
   the time it declares, up to the operator's ceiling.
12. **A job whose operation has a hook, on Databricks.** The three scheduled operations do their work
   in hooks, because only a hook gets the egress, model, jobs and notification clients. The
   coordinator reports that `batten-databricks job` takes no operator bindings and therefore
   refuses a release that declares hooks. Closed: batten PR 126 lets the application start its jobs
   from an entry point with its own bindings. Quoin's entry point for them, `jobs.py`, is written and tested on the local host; it
   still needs the research provider (D3) and the mail channel (D4) to run on a workspace. Quoin has not tried either command.
13. **An application's own operations on Databricks.** Closed. Both Databricks hosts took their operations
   from the release alone, so none of Quoin's 33 operations could be deployed: preparing Quoin's
   model refused a hook, a grant or a job that names an operation of Quoin. With batten PR 130 (SD-012)
   the release names the operations and their roles, and the application supplies the execution, as on
   the local host. PR 131 lets `authorize` and `attributes` read as the
   session's person. PR 133 runs jobs on such a release, and its preparation script accepts
   Quoin's documents for all three workflows.
   `databricks.py` is the App's entry point for engagement-qa and company-research.
14. **The size of a turn on Databricks.** Tether reads a turn's entries at once. The local host
   allows 5,000, because a company research turn of fifteen steps made about 1,000. Batten's
   Databricks host opens the agent store itself. It allowed 1,000 when `limits.py` was written, so that
   is what Quoin asks for. That is enough
   for engagement-qa, which takes at most eight steps. Company research needs more. Since batten PR 142
   the host allows 2,000 and the operator can set it; `databricks.py` asks for 2,000 for a release with company-research (`limits.RESEARCH_TURN_ENTRIES`).

**Found while building.** A table command that changes no row is committed and reported as applied;
`records.py` reads the receipt's count and refuses it as `not_found`.

Tether journals every permission check, and a check is made for each message it reads back, so the
entries of a turn grow faster than its steps: 15 steps made about 1,000. That is its default limit
for reading a turn, and past it the turn runs but its result cannot be read (`lookup_limit`).
`host.py` raises both limits involved, and a test reads back a turn of the most steps allowed.

A model that names a tool its state does not offer ends the turn
(`model_unavailable`, `invalid_response`) and invokes nothing. `state_tool_not_offered` is the
refusal for a state that changes after the tools were offered. M8's wording expects the second for
both.

## Continuation Evidence

On interruption, record beside this plan: plan revision, completed K and M ids with their CI run
evidence, remaining tasks, decisions taken, blockers, and the next action. On resume, reconcile
that record with the diffs and test results before continuing.

## Optional Tracking

Use work items only when the owner asks for them. If used, one item per K task, with the
milestone check as its acceptance.

## Validation Plan

- [ ] Each milestone's check passes in the owning repository's CI.
- [ ] Batten records the slice depends on are accepted before Quoin code relies on them.
- [ ] Ported eval suites record their praxis commit; `needs_model` skips are listed.
- [ ] Behaviour changes update the FEAT specs, SD-001 and the test plan.
- [ ] Code review is complete before each stage closes.

## Risks and Rollbacks

| Risk | Impact | Response | Rollback |
|---|---|---|---|
| Tether integration untested: pydantic-ai must stay inside the `batten-tether` wheel; the attempt recorder must thread through batten's budget and ledger wrapper; the `novirhiza` and `novirhyza` names differ (plan B.4.1) | H | K9 adds the boundary model first; K10 absorbs Tether changes | A batten-native session (turn lease and event store under ADR-021, plus a file and stream transport and a durable event log): about 15-20 more days; it contradicts batten's architecture and ADR-002 |
| `related` row rule unproven in batten (B.4.2) | M | M1 runs first | Fall back to `via`, then an app-side guard; negation needs upstream UMF (Q6) |
| Deterministic double passes by construction (B.4.3) | M | Port praxis `demo_model.py` rules; cassettes beside the eval file; `needs_model` cases run by hand | — |
| Eval fidelity (B.4.4) | M | Keep the `denied:` prefix and `doc-*` citation pattern (praxis `praxis/graders.py`); record the source commit | Re-port from the recorded commit |
| Turn timeout and cross-process streaming (B.4.5) | M (Stage 3) | The turn runs as a host task with its own deadline (CONTRACT-033) | Sticky routing or a relay on Databricks |
| Allow-by-default host returns (B.4.6) | H | K5 adds a test that fails if open behaviour returns | Revert the offending change |
| CI wiring: unlisted native directories or TS config silently do not run (B.4.7) | H | A CI step fails on any unlisted directory or config | — |
| The upstream UMF Lakebase issue blocks the same model on Lakebase (B.4.8) | M (Stage 3) | Not on the prototype path; track upstream | Stay on the local host |
| Batten records slip (most are Proposed and unwritten) | H | K1 first; M0 gates the rest | Hold the dependent slice |

## Exit Criteria

The prototype is complete when:
- [ ] M8 passes in this repository's CI on released batten wheels: the ported engagement-qa
      evals on the double, the state-gated refusal, `not_entitled` for a hidden document with an empty direct read, `excluded` for `annotate_document` (action `write`) under a `write`-only deny on a readable document, `x.batten.denied` from record-resolved scope, the sibling backstop, session isolation, and the
      Playwright scenarios with axe.
- [ ] Every K task's milestone check passes in its repository.
- [ ] The `needs_model` case has been run by hand once and its result recorded.
- [ ] SD-001 rows touched by the prototype are updated, and the docs check passes.

Full parity is complete when every SD-001 row is carried with its suite passing, retired, or
dropped with a recorded reason, and FEAT-018's embedded deployment passes its Stage 3 check.
