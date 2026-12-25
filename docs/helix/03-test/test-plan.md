---
ddx:
  id: quoin.test-plan
  type: test-plan
  activity: test
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.architecture
      kind: informed_by
---

# Test Plan

**Status**: Draft. Nothing is built. This plan states how Quoin will be verified. Every
command below is planned, not yet runnable. It changes as the
[implementation plan](../04-build/implementation-plan.md) lands milestones. "Plan" below means
batten docs/helix/plan-praxis-on-batten.md (draft); "praxis" sources are praxis-harness
origin/main 9ac842eb.

## Strategy

**Goal.** Quoin ships when three things hold, each proved in CI on fabricated data:
1. **Parity (OR-1).** Each praxis capability carried into Quoin passes the praxis eval suite
   that covered it, ported unchanged in meaning, on a deterministic Tether model double.
2. **Governance (OR-6).** Every governed read is denied by default. Every denial is typed. An
   exclusion holds even when the entitlement check is bypassed. No audit record or denial
   carries document text.
3. **Platform use (OR-2, OR-3, OR-4).** Quoin's behaviour runs through batten capabilities and
   Tether's loop. Quoin adds no loop, identity parser, job queue or audit sink of its own.

**Out of scope.**
- Testing batten or Tether mechanisms themselves. Batten proves each mechanism against its
  existing approval desk (`examples/approval-desk`, batten SD-010) in batten's CI. Tether proves its loop
  in Tether's CI. Quoin tests only its use of them and the policy and content it supplies.
- Live-model runs in CI (plan B.1, out of scope). `needs_model` eval cases run by hand.
- Databricks, Lakebase, OBO and AI Gateway until Stage 3
  (see [implementation plan](../04-build/implementation-plan.md#post-prototype-stages)).
- Load and performance testing. No target is set in the PRD yet.

## Framework Selection & Cost

| Layer | Framework | Justification | CI time impact | Maintenance burden |
|---|---|---|---|---|
| Unit | pytest, no services | Pure Quoin policy: engagement resolution, the exclusions fill rule, persona mapping, denial reason mapping, eval graders. Matches batten's `check` job. | Low (seconds) | Low |
| Contract (in unit) | pytest against batten and Tether public types | A Quoin operation's tool spec matches its declared schema; the entitlement provider returns only registered reason codes; agent profiles validate against batten CONTRACT-033 (Proposed, unwritten). | Low | Low; breaks only when a pinned wheel changes |
| Native integration | pytest `-m integration` on embedded pgserver (batten local host, `umf_postgres`) | Row rules, the materialized access table, Tether's PostgreSQL journal and the turn lease are PostgreSQL behaviour; a mock would not prove them. Same marker and host as batten's native job. | Medium (pgserver start per session) | Medium; seeds are shared fixtures |
| Parity acceptance | pytest runner over praxis-format JSONL suites, Tether `ScriptedModel` / `ReplayModel` | Ports praxis's eval files with their check kinds; deterministic doubles make them CI-safe. | Low to medium | Medium; cassettes re-recorded when a prompt or tool changes |
| E2E | Playwright with `@axe-core/playwright`, `bun run test:native` | Streamed turn rendering, reload and follow, denial display, accessibility. Same runner as batten's browser scenarios. | Medium to high (browser install, app build) | Medium |

**Cost/benefit.** Most proof sits in unit and native integration, where governance failures
are cheapest to find. Playwright covers only what needs a browser: streaming, reload, a
second tab, denial display and axe. Parity runs ride the native job because the runner needs
Tether's store.

**Baseline.** None measured. Do not record counts or timings by hand.

## Test levels

1. **Unit.** No database, network or browser. Quoin's pure policy and content: engagement
   inference (praxis's engagement-resolution module behaviour, FEAT-002), grants-minus-exclusions computation, persona kind
   rules (FEAT-003), denial-reason mapping, grader semantics (FEAT-016), injection-scan rule
   list (FEAT-006), agent profile and prompt loading.
2. **Native integration.** `pytest -m integration` on the batten local host over pgserver. UMF
   records with `related`, `via` and `jsonb`; the access table written by the batch role; the
   batten entitlement port with Quoin's provider; Tether turns through `batten.tether` with a
   model double; follow and replay; audit attributes and denial capture. Every test directory
   is listed in the native CI job (risk R3).
3. **E2E.** Playwright against the running local host and the authored TypeScript page (plan
   B.1: approval-desk pattern, no React in the prototype). Every page scenario runs an axe scan
   and fails on any violation.

## Parity acceptance approach

Source: praxis eval suites, praxis-harness origin/main 9ac842eb, `plugins/*/evals.jsonl` and
`plugins-hosted/*/evals.jsonl`; for example praxis's document-query evaluation file (5 cases).

- **Port as JSONL, keep the format.** Each praxis `evals.jsonl` is copied beside the Quoin
  workflow that carries it. Each ported file records the praxis commit it came from. Check kinds keep
  their praxis meaning: `tool_called`, `tool_denied`, `reply_excludes`, `cites`.
- **Keep grader semantics.** praxis graders treat a tool result starting `denied:` as a denial
  and find citations with the `\bdoc-[a-z0-9-]+\b` pattern (praxis-harness origin/main 9ac842eb, `praxis/graders.py:29,51-52`).
  Quoin's runner (Tether testing graders, plan K12) keeps both. A change to either is a
  parity break and needs a recorded decision.
- **Run on deterministic doubles.** Cases run on Tether `ScriptedModel` (rules ported from
  praxis-harness origin/main 9ac842eb, `praxis/demo_model.py`) or `ReplayModel` cassettes kept beside the eval file.
- **`needs_model` cases are manual.** The runner skips them in CI and records each skip in the
  run output. engagement-qa case 4 (a `cites` check) is one. The owner or a delegate runs
  them against a live alias before a release; the result is recorded with the release.
- **Rewrite to neutral fixtures.** Ported cases are rewritten onto fabricated, industry-neutral
  engagements and documents (OR-7). `company-research` and `topic-watch` have no direct praxis
  suite: their suites are new, built on recorded pages and fabricated companies and sources.
- **Every suite has a state case.** Each workflow's suite includes at least one case that
  expects a `state_tool_not_offered` refusal (FR-71).
- **Coverage rule.** A praxis capability marked "carried" in the parity matrix
  ([SD-001](../02-design/solution-designs/SD-001-praxis-feature-parity.md)) is not done until
  its praxis suite passes in Quoin CI, apart from recorded `needs_model` skips. Capabilities
  with no praxis suite get a new suite written before the FEAT closes.

## Governance tests

All run at native integration unless noted. Each one runs once for every governed operation,
not once per feature.

| Rule | Test | Source |
|---|---|---|
| Deny by default | An operation with no declared grant, under `grants: required`, is denied. A test fails if the host's open behaviour returns. | batten CONTRACT-035 rule 7; plan B.4 item 6 |
| `not_entitled` | Through `Host.invoke`, a person outside the engagement team reading an engagement document gets `not_entitled`, and so does a caller reading a document id that is invisible to them or does not exist (indistinguishable). | CONTRACT-035 (Proposed) with Quoin entitlement rows |
| `entitlement_unavailable` | A port whose policy source raises or times out gives `entitlement_unavailable`, and no table is queried. | CONTRACT-035 (Proposed), fail closed |
| `resource_required` | A document operation invoked without its declared `document_id` gives `resource_required`. | CONTRACT-035 (Proposed) |
| `outside_scope` from data | A person entitled to engagements A and B, in a session pinned to A, calls `read_document` on a B document with arguments that name A: dispatch resolves the document's engagement from the record and refuses `x.batten.denied` with audit `outside_scope`; nothing is invoked. | CONTRACT-035 conformance 6; ADR-006 |
| Child-only refusal | In a session pinned to A, a `read` deny row on one A document hides it, so that call is refused at dispatch with `x.batten.denied` and audit `not_entitled`; the session goes on and other A documents still read. | CONTRACT-035 conformance 6; ADR-006 |
| Held scope revoked | The held engagement loses its allow row: a new turn is refused Tether `policy_denied` at once, and a running turn at its first policy gate one second or more later; a revocation first seen at dispatch is refused `x.batten.denied` with nothing invoked. Both audit frames carry `not_entitled`. | CONTRACT-035 conformance 7 |
| Hidden by exclusion | A person with a `deny` row on an engagement reads one of its documents through `Host.invoke`: `DocumentAccess` hides it, caller-side resolution fails, and the outcome is `not_entitled` (as for an absent id). | CONTRACT-035 enforcement step 2; ADR-006 |
| `excluded` | A person with a `write`-only deny row on a document they can read: `read_document` (action `read`) succeeds and the document stays in `DocumentAccess`; `annotate_document` (action `write`) is refused through `Host.invoke` with `excluded`. | CONTRACT-035 conformance 3; ADR-006 |
| Declared actions | Each entitlement-bearing operation in ADR-006's table declares the action it performs: a check fails if any mutation (`annotate_document`, artifact writes, entitlement-row writes) declares `read` (`hold_engagement` is the one exception, ADR-006 decision 2), and a team member with `read` and `write` allow rows is refused `not_entitled` on an entitlement-row write (`manage`). | ADR-006 decision 2 |
| Exclusion backstop | With the entitlement check bypassed, a direct UMF read of `Document` as a person excluded from the whole engagement returns no rows. | CONTRACT-035 conformance 11; ADR-006 |
| Sibling backstop | Engagement A has documents D1 and D2; a person on A's team has a `deny` row on D1 only. A direct UMF read of A's documents as that person returns D2 and not D1. The `related` rule over `DocumentAccess` enforces this. | CONTRACT-035 rules 2 and 6; ADR-006 |
| Access changed while running | `change_access` and then both layers, as each person: a team added and removed, an exclusion from an engagement and from one document, an end that passes, a person whose database role came after the install, two changes at once, a call that stopped half-way and was made again. A deny wins in every case, and the operations and the direct reads agree. | ADR-006 decision 5; FEAT-002 MAT-08, MAT-09, MAT-10 |
| Typed tool denial | A denied tool call reaches the model as a typed denied tool result (`denied:` prefix kept), and the turn continues. | batten CONTRACT-032 (Proposed); praxis graders |
| No document text in audit or denials | Seed documents carry a sentinel string. No audit span, log record, denial frame or error body contains it. A Playwright test checks the page as well. | OR-6; plan M3, M6 |
| Session isolation | A person cannot read or follow another person's session. | plan M8 |
| Workflow state gate | For each catalog workflow, a scripted call to a tool the current state does not offer is refused `state_tool_not_offered`, nothing is invoked, and the refusal is audited; after the fact turns true the next step offers the tool and the prompt section changes; when the fact turns false the session returns to the earlier state. A model answer that names a tool its own request did not offer never reaches that check: Tether ends the turn `model_unavailable` (`invalid_response`), also with nothing invoked. The refusal is for a state that changes between the request and the call, and batten tests it. | batten CONTRACT-033 conformance 5 (Proposed); FR-68, FR-72, FR-79 |
| Fact fails closed | A fact that raises or times out ends the step with `state_unavailable` and offers no tool. | batten CONTRACT-033 conformance 6 |
| Audit completeness | Every model call and tool call in a turn emits one audit record with engagement, workflow version and persona kind attributes. | OR-6; batten feature request BFR-04; ADR-010 |

## Critical Paths (P0)

These must pass before any release. Each traces to an owner requirement in the
[PRD](../01-frame/prd.md).

1. An engagement-qa turn on a permitted engagement lists, reads and answers with citations, streamed
   to the page (OR-1, OR-4; FEAT-001, FEAT-012).
2. Every governance test in the table above passes (OR-6; FEAT-002, FEAT-003, FEAT-004).
3. An excluded person sees no excluded document by any path: tool, direct read, follow, page
   (OR-6; FEAT-002).
4. Ported praxis eval suites for carried capabilities pass on doubles (OR-1; FEAT-016).
5. No Quoin package imports a loop, identity parser or queue that batten or Tether provides.
   A boundary check enforces this (OR-3, OR-4).
6. Every Playwright page passes axe (FEAT-017).

## Acceptance Criteria Layer Allocation

Feature specs carry their own acceptance criteria. Story test plans own the per-criterion rows;
none exist yet. This table allocates each feature's criterion classes to one primary layer.

| FEAT | Test focus | Primary layer |
|---|---|---|
| FEAT-001 Governed sessions and streamed turns | Turn ends `final`; step limit stops a loop; concurrent turn refused; killed turn recovered `interrupted`; follow replays without duplicates; reload mid-turn completes | Native (turn); E2E (stream, reload, second tab) |
| FEAT-002 Engagements and resource entitlements | Engagement inference; grants minus exclusions fill rule; typed reasons; exclusion backstop; engagement lock as scope | Native |
| FEAT-003 Identity, personas and authorization | Persona distinct from login; kind rules; narrowing to a subset of roles; deny by default; actor change gives 409 | Unit (rules); Native (gate) |
| FEAT-004 Audit and observability | One record per model and tool call; Quoin attributes present; denials captured; no document text; `traceparent` carried | Native |
| FEAT-005 Model access through batten | Calls go through a batten alias; caller-mode alias with no credential refused before the backend; tier mapping | Unit (contract); Native |
| FEAT-006 Workflow plug-ins and registry | Profiles validate; routing; workflow states hide tools; skills load; injection-scan rules flag fixtures | Unit |
| FEAT-007 Tools as operations and confirmations | Tool spec equals operation schema; invalid arguments do not invoke; confirmation pends and resumes; narrowed arguments applied; idempotent replay | Native |
| FEAT-008 MCP tool sources and sandboxed workers | MCP tools pass the same gate and audit as operations; workers hold no credentials | Native (deferred with BFR-06; batten ROADMAP (worker transport) unwritten) |
| FEAT-009 Artifacts | Create, list, read scoped to session owner and engagement | Native |
| FEAT-010 Organization context on UMF | Domain pack records load; grant-model pack queries return seeded facts | Native |
| FEAT-011 Document corpus and retrieval | Chunks carry engagement; search returns only entitled chunks | Native (local); Stage 3 manual on Databricks |
| FEAT-012 Workflow catalog | Each workflow's suite passes on doubles, including a state-gated refusal case | Parity acceptance |
| FEAT-013 Company research workflow | Before `subject_confirmed`, no web call is invoked at any of the three gates of RES-01; withheld-term refusal on the validated query and URL with no egress request; drafting state offers no web tools; `verify_citations` fails a quotation that is not in its source or cuts a word or number; markup in a name, statement, excerpt, title or address is shown in the rendered brief and hides nothing; reopening the subject returns to `scope` | Unit (scripted model, recorded pages); Parity acceptance |
| FEAT-014 Topic watch workflow | Finding tools refused before `watch_confirmed`; a changed draft refused at confirmation; withheld-term refusal on source addresses with no egress request; one alert per recipient per item version, also across two watches and after an unclear delivery, with the number that may be lost on the page and in the audit log; failing source shown in coverage; scheduled run uses the batch identity and skips when the owner is inactive, with no egress or model call; a repeated run adds nothing; evidence not in the item is no finding | Parity acceptance; Native (schedule) |
| FEAT-015 Background jobs and schedules | A repeated run repeats no effect; a deactivated owner gives a recorded skip; no job runs as a person: egress, model and data calls carry the batch identity, and a caller-mode alias is refused in a job | Native (Stage 4; batten CONTRACT-020, CONTRACT-021) |
| FEAT-016 Evaluation and grading | Grader semantics match praxis; `needs_model` skips recorded; cassette replay deterministic | Unit (graders); Native (runner) |
| FEAT-017 Web application and frames | Streamed answer, tool row before text, denial display with no sentinel, pre-stream 403, axe | E2E |
| FEAT-018 Deployment on batten hosts | Local host starts; embedded host on Databricks (Stage 3). `scripts/smoke_workspace.py` checks a deployed Quoin from outside: sign-in, readiness, refusals, one agent turn and session isolation. CI runs it against the local host (`tests/deploy`), with the readiness and token-scope answers fabricated. `tests/unit/test_release.py` compares the deployment documents with the local application | Native (local); the same script on the workspace, not run yet |

## Secondary Paths (P1-P2)

- **P1.** Workflow catalog suites beyond engagement-qa (FEAT-012 to FEAT-014). Artifacts
  (FEAT-009). Organization context packs (FEAT-010).
- **P2.** Edge cases: a provider timeout during a streaming turn, an exclusion added mid-session,
  engagement close during a turn, cassette drift after a prompt change.

## Test Data Strategy

- **Fabricated data only (OR-5).** No client, organization or real-person data in fixtures, cassettes,
  screenshots or logs. Seeds derive from praxis's fabricated organization rows (praxis-harness
  origin/main 9ac842eb, praxis's fabricated organization-data plug-in). Reuse a praxis fabricated engagement or document
  id only where a ported eval case names it. Write new neutral names otherwise.
- **Sentinels.** Each seed document carries a unique sentinel string so that leak tests can
  search every output for it.
- **Seeds are versioned fixtures**, loaded by the same prepare script the local host uses.
- **Cassettes** sit beside the eval file. They are re-recorded only from fabricated seeds and
  checked for sentinels before commit.

## Known Gaps

| Gap | Accepted risk | Why |
|---|---|---|
| Deterministic doubles pass by construction (plan B.4 item 3) | A double can agree with a grader that a live model would fail | Mitigation: port `demo_model.py` rules rather than inventing them; keep cassettes beside the eval file; run `needs_model` cases by hand before release |
| Eval fidelity (plan B.4 item 4) | A ported grader drifts from praxis semantics | Keep the `denied:` prefix and the `doc-*` citation pattern; record the praxis commit in each ported suite; a unit test pins both |
| CI wiring (plan B.4 item 7) | An unlisted native test directory or TypeScript config silently does not run | A CI step fails if any `tests/**` directory holding `integration` tests, or any TS config, is not listed |
| Databricks behaviour (OBO, Lakebase, AI Gateway) | Untested until Stage 3 | Out of prototype scope (plan B.1) |
| batten and Tether records cited here are mostly Proposed and unwritten | Test targets may move | Re-check this plan when each record is accepted |

## Build Commands

Planned for this repository (package `novirhyza-quoin`, working name):

```bash
uv run pytest                              # unit and contract
uv run pytest -m integration               # native on pgserver, includes parity suites
bun run test:native                        # Playwright with axe
uv run python scripts/check_docs.py        # doc links, ids, frontmatter
```

**Blocking gate.** A pull request merges only when all four commands pass, the CI-wiring check
passes, and the boundary check passes. The boundary check covers imports: no Quoin module
imports pydantic-ai, Tether internals or batten private modules, and a forbidden-import
negative control must fail. The native job runs on every pull request. `needs_model` cases are
a release gate, not a merge gate.

## Diagnostic Test Strategy

The audit record is the batten host's table (ADR-010); the OTel trace is a copy (batten
feature request BFR-04). Locally, tests read spans from an in-memory exporter. Each test
asserts attributes, one record per call, a carried `traceparent`, and no document text
before the sink. A read of the AI Gateway inference tables, joined by session id if the
gateway keeps the request tags (ADR-010, open question), is a Stage 3 test on Databricks.
