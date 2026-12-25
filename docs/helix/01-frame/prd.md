---
ddx:
  id: quoin.prd
  type: prd
  activity: frame
  authoring:
    home: repo
  links:
    - id: quoin.product-vision
      kind: informed_by
    - id: TA-001
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
kind: product
---

# Quoin product requirements

**Status**: Draft

## Summary

Quoin is praxis 2.0: governed AI workflows for professional-services organizations, built as a batten
application with Tether as its agent loop. An analyst starts a session by describing
a task; Quoin resolves the engagement, checks the person's entitlement (team membership
minus exclusions), routes to a declared workflow and streams the answer. Every
model call, tool call, retrieval and authorization decision is audited in a record
the organization owns. Workflow authors add workflows as batten agent workflow declarations
(states, facts, tools, prompts) with evaluation suites.

Quoin replaces praxis-harness. Every praxis capability is carried into Quoin, retired
into batten or Tether, or dropped with a reason (OR-1; parity matrix SD-001). Quoin
keeps domain policy and content: engagements, exclusions, personas, workflows, prompts, eval
suites, organization corpus and audit semantics. batten supplies host mechanism and Tether
supplies agent mechanism (ADR-003). Development and the first prototype run on
batten's local PostgreSQL host; production runs in batten's `embedded` host profile
on Databricks (OR-2).

The catalog is three general business workflows, none specific to an industry:
`engagement-qa`, `company-research` and `topic-watch` (OR-7, FEAT-012). The first deliverable is
`engagement-qa` on the local host: two state-gated read tools, engagement entitlement with
exclusions, typed denials, a streamed turn, audit attributes and the ported evaluation cases
passing on a deterministic model double.

## Problem and Goals

### Problem

praxis-harness proves the governance model but owns too much mechanism. It runs its
own turn loop, model gateway client, identity parsing, job queue, scheduler, plugin
SDK, UMF-to-PostgreSQL emitter, packaging, frame protocol and sandboxed workers.
batten and Tether now provide or plan each of these (technology assessment, Findings).
Every praxis change to that mechanism is work no other application shares, and the
two platforms drift further apart each month. praxis is also unpublishable: its
documents carry client-specific text.

### Goals

1. An analyst does the same governed work in Quoin as in praxis, with the same or
   stronger guarantees on entitlement, ownership and audit.
2. Quoin contains no host or agent mechanism that batten or Tether provides.
3. A workflow author adds a workflow by declaration and proves it with an eval suite
   that runs in CI.
4. The repository can be published: fabricated fixtures, no client or organization data.

### Success Metrics

| Metric | Target | Measurement Method |
|--------|--------|--------------------|
| Parity disposition | Every praxis capability has an owner and a direction | SD-001 parity matrix rows with no blank owner |
| Sessions with a complete audit record | Hypothesis: 100% | Completeness check over the host's audit record (FR-26) |
| Quoin-owned mechanism duplicating batten or Tether | Hypothesis: zero by convergence | Review of Quoin modules against plan A.2 ownership |
| Catalog workflows with a passing eval suite | All in-scope workflows | CI eval job results |

### Non-Goals

- Quoin builds no agent loop, step engine, turn lock or event journal (OR-4).
- Quoin builds no identity provider, token vault, job queue, scheduler, packaging
  tool, worker sandbox or frame transport; it uses batten's (OR-3).
- No Cloudflare or other non-Databricks production host now (assessment, Option B).
- No plug-in SDK of Quoin's own; praxis's SDK retires into batten composition,
  packaging and workers (ADR-007).
- No client, organization or personal data in the repository, fixtures or docs (OR-5).
- No industry-specific workflows, vocabulary or examples in Quoin itself; a deployment adds
  its own (OR-7).
- No general-purpose chat product; batten examples serve that.
- No runtime plug-in admission; plug-ins ship as reviewed releases (owner, 2026-12-14).

## Users and Scope

Personas are defined in the [product vision](../00-discover/product-vision.md)
(Target Market, Personas): analyst, engagement lead, workflow author, platform
operator, risk reviewer and access administrator.

### Primary Persona: Analyst

**Role**: Consultant, analyst or other professional doing engagement work.
**Goals**: Ask in plain language and get cited answers from material on engagements they
are entitled to.
**Pain Points**: Today's tools cannot tell which engagement a request is on, so the
organization's risk review blocks them.

### Secondary Persona: Workflow author

**Role**: Engineer or technical specialist who builds workflows.
**Goals**: Declare a workflow, run its evals on their machine and publish it.
**Pain Points**: In praxis, workflows ride on a bespoke plug-in SDK whose mechanism
the author also has to maintain.

### Secondary Persona: Risk reviewer

**Role**: Risk, compliance or information-security reviewer.
**Goals**: Answer who did what, on which engagement, with what result, from one record.
**Pain Points**: Records split across vendor tools, app disk and gateway tables.

## Owner Requirements

Owner: Erik LaBianca, 2026-12-14. Every other document may cite these.

- **OR-1 Feature parity with praxis-harness.** Every praxis capability is carried,
  retired into batten or Tether, or explicitly dropped with a reason.
- **OR-2 Quoin deploys as a batten app.** Local PostgreSQL host for development and
  prototype; batten `embedded` host profile on Databricks for production.
- **OR-3 Use the batten stack instead of praxis's ad hoc functionality**: identity,
  ledger, secrets, operations, stores, jobs, model, audit, packaging, workers.
- **OR-4 Tether is the agent loop.** batten binds it (`batten.tether`); Quoin builds
  no loop.
- **OR-5 Open-source-ready.** No client or organization data, fabricated fixtures only,
  MIT OR Apache-2.0.
- **OR-6 Governance is non-negotiable.** Per-user authorization (deny by default,
  typed denials), engagement scoping with exclusions, and a complete audit record for
  every model and tool call.
- **OR-7 General business workflows.** Quoin ships a small catalog (two or three) of
  industry-neutral workflows, such as researching a company, declared against batten
  CONTRACT-033 workflow states (`when` facts, a tool subset and a prompt section per state);
  at least one exercises state-gated tools. Industry-specific workflows, vocabulary and
  examples from praxis are not carried. (Owner decision, 2026-12-14.)

## Requirements

### Must Have (P0)

1. Owner-scoped, durable sessions with one turn at a time and streamed answers
   (FR-1–8).
2. Engagement entitlement as team grants minus exclusions, fail closed, typed denials, with a
   storage backstop, over organization context held as UMF records (FR-9–14, FR-55–58,
   FR-60).
3. Deny-by-default authorization of every workflow run, tool call, retrieval and model
   call (FR-15–19).
4. A complete, text-free audit record per session (FR-21–26).
5. Workflows as validated declarations whose tools are gated operations (FR-27–28,
   FR-30–45).
6. Each workflow's eval suite runs in CI on a deterministic double (FR-89–92).
7. Runs on batten's local PostgreSQL host with fabricated data (FR-100).

### Should Have (P1)

1. Production on Databricks in the `embedded` profile with OBO for interactive model calls (FR-29,
   FR-101–106).
2. MCP tool sources and sandboxed workers (FR-46–50).
3. Artifacts, document retrieval, the workflow catalog,
   company research, topic watch, background jobs and schedules
   (FR-51–54, FR-61–64, FR-66–88).
4. The web application with frames and admin screens (FR-93–99).

### Nice to Have (P2)

1. Persona narrowing and engagement close, retention and hold (FR-20, FR-65). The grant-model
   pack (FR-59) is P2 within FEAT-010.

## Functional Requirements

Each subsystem maps to one feature specification (FEAT-001–018); the FR blocks are
contiguous per feature.

### Subsystem: Governed sessions and streamed turns

- **FR-1** — A person can start a session by describing a task, with no workflow or
  engagement chosen first; a request that needs no engagement is answered.
- **FR-2** — Sessions and transcripts survive process restart and redeploy; a closed
  session keeps its record and accepts no turns.
- **FR-3** — Only the owner can read or act on a session; another principal's request
  behaves as for a nonexistent session and is recorded.
- **FR-4** — A session runs one turn at a time across all instances; a second turn is
  refused, not queued.
- **FR-5** — A turn streams incrementally: tool activity is visible before answer text.
- **FR-6** — Any window of the owner can follow a running turn and replay a finished
  one without duplicated text; a turn lost with its process is recorded as interrupted.
- **FR-7** — Each turn stops at the workflow's declared step ceiling with a recorded
  stop reason.
- **FR-8** — A person can name, tag and list sessions by recency, engagement, tag and
  workflow.

### Subsystem: Engagements and resource entitlements

- **FR-9** — Quoin infers the engagement when a request names one the person is entitled
  to, and asks only when engagement work needs an engagement and none is set.
- **FR-10** — Engagement work (an engagement-scoped tool, retrieval or context source) requires
  an entitled engagement; conversation does not.
- **FR-11** — Entitlement is engagement-team grants minus exclusions, evaluated per
  call, and fails closed when the entitlement source cannot answer.
- **FR-12** — Refusals carry a typed reason distinguishing at least: not entitled,
  exclusion, entitlement unavailable, engagement required and outside the session's
  engagement.
- **FR-13** — Once a model has seen a session's transcript under an engagement, the session
  stays on that engagement; moving requires a new session.
- **FR-14** — A direct data read returns only rows the person is entitled to, exclusions
  included, independent of the first check.

### Subsystem: Identity, personas and authorization

- **FR-15** — The principal is the host's verified identity; Quoin parses no identity
  headers itself.
- **FR-16** — A persona (distinct from login) carries an organization-defined kind and
  staff-directory identifier; a person can see who Quoin takes them to be.
- **FR-17** — An operator maintains the identity map (login to persona, kind,
  staff-directory identifier) at run time; each change is audited.
- **FR-18** — One decision point authorizes every workflow run, tool call, retrieval
  and model call; anything not granted is denied.
- **FR-19** — The host admits people by group with a default role, per the operator's
  settings. **Waits** for Quoin to configure and rehearse it. Batten has it at the pin (SD-022,
  proposed): with UMF tables a group admits only the people the operator has added, one at a time.
  The shared database role was resumed (owner, 2026-12-21) and is built in UMF 0.10.24, but it refuses
  the group rules and `currentPrincipal` of Quoin's model, so the first deployment goes ahead on the
  per-person roles, without admission by group, on two named people with invented data. Those people are fixed at install, in two files that must match: the host's roster and the list of people installed
  with the tables. Admission by group stays a requirement (owner, 2026-12-17).
- **FR-20** — A person may act under a declared subset of their roles (persona
  narrowing).

### Subsystem: Audit and observability

- **FR-21** — Each session's audit record holds principal, persona kind, session,
  engagement when present, workflow and version, model alias, every tool call, every
  retrieval and every authorization decision including denials.
- **FR-22** — The audit record holds no prompt, document or answer text.
- **FR-23** — Reviewers can query the record by session, person, engagement, workflow and
  refusal.
- **FR-24** — Trace context and the session's ids propagate to the model gateway, and
  trace context to tool servers when they exist, so their records can be joined to the
  session's record.
- **FR-25** — A call whose host audit row cannot be written is refused; readiness
  reports the record unavailable when the App cannot insert into it or reach it; no
  agent entry is lost silently (not yet met: ADR-010, open question).
- **FR-26** — A completeness check identifies any session whose record has a gap.

### Subsystem: Model access through batten

- **FR-27** — Every model call goes through a batten model alias mapped to a tier;
  a person chooses tier and effort within the workflow's limits.
- **FR-28** — Model calls stream and carry tool calls and results.
- **FR-29** — A caller-mode alias, used only by interactive operations, calls as the person and never falls back to the app
  credential.
- **FR-30** — Plug-in model calls made as the app are charged to a per-person budget.
- **FR-31** — Tests use deterministic scripted and replayed models; no live model in
  CI.

### Subsystem: Workflow plug-ins and registry

- **FR-32** — A workflow is a declaration (prompt, tools, tier, context keys, roles,
  states, skills, evals) validated before publishing; an invalid version is refused
  and the previous version stays published.
- **FR-33** — An open session keeps the workflow version it started with.
- **FR-34** — A router selects a published workflow from the request; the catalog menu
  is an optional shortcut; with no fit, the model answers with no tools.
- **FR-35** — A workflow may declare states over session facts that change its prompt
  section and visible tools at each step.
- **FR-36** — A workflow may bind skills (text) that the model loads on demand through
  a gated tool; each load is recorded.
- **FR-37** — Tool results pass an injection scan before the model sees them; hits are
  recorded.
- **FR-38** — An author can validate a workflow and run its evals locally with the
  production loader.
- **FR-39** — A workflow declares the scope context it works under (the `engagement` kind,
  fixed or growing).

### Subsystem: Tools as operations and confirmations

- **FR-40** — Every tool is a declared operation: arguments are validated, authorized
  and audited; invalid arguments never invoke.
- **FR-41** — A denied call returns a typed denial to the model and the record.
- **FR-42** — A tool that requires approval pauses the turn; the person approves,
  narrows or rejects; the record shows what ran.
- **FR-43** — A person can switch tools off for a session; an operator sets tool policy
  for everyone.
- **FR-44** — A retried tool call with the same idempotency key does not repeat its
  effect.
- **FR-45** — Web search and URL load are gated tools; URL load fetches only addresses
  the person or a search supplied.

### Subsystem: MCP tool sources and sandboxed workers

Deferred: MCP waits for Tether (BFR-06). Until then every tool is a batten operation.

- **FR-46** — An operator lists tool servers in reviewed configuration; their tools
  take the same gates as built-in tools.
- **FR-47** — A workspace-hosted tool server is called as the person.
- **FR-48** — A plug-in's tool server runs in a sandboxed worker with no host
  credentials and only declared network access.
- **FR-49** — Admitted third-party code never runs in the host process.
- **FR-50** — A failing tool server yields a typed tool error; the turn continues.

### Subsystem: Artifacts

- **FR-51** — The model can write a document to a pane beside the transcript; asking
  for a revision creates a new version.
- **FR-52** — Artifacts are scoped to the session and its engagement; their text stays out
  of the audit record.
- **FR-53** — Nothing the model writes makes the browser request an address the model
  chose; links show their address and ask before opening.
- **FR-54** — Every window on the session shows the same artifact and versions.

### Subsystem: Organization context on UMF

- **FR-55** — Clients, engagements, teams, exclusions, documents, personas and grants are
  defined once as UMF records.
- **FR-56** — The same definitions generate the local and deployed stores; a check
  fails when they drift.
- **FR-57** — Interactive operations read organization context as the signed-in person; no job
  reads it through governed data. Quoin keeps no copy in its
  own state.
- **FR-58** — Named, engagement-bound read statements are offered as tools bound to the
  session's engagement.
- **FR-59** — The per-module grant model is a second pack pinned to a release.
- **FR-60** — A fabricated seed covers several engagements, an exclusion that removes a team
  member from one engagement, and every persona kind.

### Subsystem: Document corpus and retrieval

- **FR-61** — A person can attach files to a message; content binds to the session's
  engagement at first model use; unreadable files are reported.
- **FR-62** — Attached and corpus text is extracted, chunked and searchable by keyword
  and meaning through tools held to the session, owner and engagement.
- **FR-63** — Organization corpus documents are retrievable only within an entitled engagement.
- **FR-64** — Search over the organization's corpus returns documents with citations.
- **FR-65** — Engagement close, retention and hold apply to Quoin-held content.

### Subsystem: Workflow catalog

- **FR-66** — The catalog contains `engagement-qa`, `company-research` and `topic-watch`, each
  a batten agent workflow (CONTRACT-033) with a version, at most 8 states and an evaluation
  file.
- **FR-67** — `engagement-qa` lists and reads only documents of the held engagement and cites
  document ids.
- **FR-68** — `engagement-qa` offers its document tools only once the engagement is held; an
  earlier call is refused `state_tool_not_offered`.
- **FR-69** — Every workflow fact is registered by Quoin and computed from application records
  or the session's held scope, never from model output.
- **FR-70** — Workflow instructions, prompts and fixtures are industry-neutral.
- **FR-71** — Every workflow ships an evaluation suite on fabricated data, including a case
  that proves a state-gated tool is refused.

### Subsystem: Company research

- **FR-72** — Web tools are offered only after the person confirms the research subject.
- **FR-73** — No outgoing query or fetched URL contains a withheld term; each web operation
  checks its validated query and URL before any egress call.
- **FR-74** — Every statement in the brief cites an archived source with a verbatim excerpt
  that a deterministic check finds in that source.
- **FR-75** — Drafting happens in a state with no web tools, so the draft quotes only archived
  sources.
- **FR-76** — The brief renders in an internal and a shareable version, with per-track
  evidence status.

### Subsystem: Topic watch

- **FR-77** — A person defines a watch (terms, public sources, recipients, cadence); it runs
  only after its owner confirms it.
- **FR-78** — Each run collects new items once, records findings with source, date and
  verbatim evidence, and records a run that found nothing.
- **FR-79** — A person browses findings and asks the agent about them; finding tools are
  offered only once the watch is confirmed.
- **FR-80** — Each recipient gets at most one alert per item version.
- **FR-81** — Coverage per source and time window is visible, including failures.
- **FR-82** — A scheduled run uses the application's batch identity, first checks that the watch
  is confirmed and its owner still active, and otherwise ends with no collection or alert.

### Subsystem: Background jobs and schedules

- **FR-83** — Background work runs through the platform scheduler; each run's outcome is recorded
  and repeating a run repeats no effect.
- **FR-84** — A schedule names its owner and needs the owner's confirmation; it runs as the
  application's batch identity.
- **FR-85** — No job acts as a person or returns engagement content to one; a person-owned job
  checks its owner is still active before any effect.
- **FR-86** — Operator ceilings limit concurrency and spend per workflow.
- **FR-87** — Job and schedule history is visible to the owner and operators.
- **FR-88** — Jobs are audited like interactive calls.

### Subsystem: Evaluation and grading

- **FR-89** — Each workflow's eval suite runs in CI against a deterministic double.
- **FR-90** — Graders check at least: tool called, tool denied and citation present.
- **FR-91** — Cases that need a live model are skipped in CI and recorded; they run
  manually.
- **FR-92** — Eval results record the workflow version and source commit.

### Subsystem: Web application and frames

- **FR-93** — A single-page application gives deep links to sessions and keeps the
  session list one action away.
- **FR-94** — The turn view shows streamed text, tool rows and approval prompts.
- **FR-95** — (Deferred, BFR-10) Plug-in screens run in frames whose calls take the gated path and whose
  confirmations the host draws.
- **FR-96** — Cited PDFs open at the cited page.
- **FR-97** — Admin screens cover identities and tool policy.
- **FR-98** — Core flows meet WCAG 2.1 AA.
- **FR-99** — A content security policy blocks inline script and model-chosen
  requests.

### Subsystem: Deployment on batten hosts

- **FR-100** — Quoin runs on batten's local PostgreSQL host with fabricated identity
  and data.
- **FR-101** — Quoin runs in production in batten's `embedded` profile on Databricks.
- **FR-102** — Health and readiness report model and database probes, and tool-server probes once MCP
  is enabled (BFR-06).
- **FR-103** — Settings are typed and layered per environment; secrets come from the
  vault, never files.
- **FR-104** — Schema migrations run before deploy under a provisioning identity.
- **FR-105** — Preview environments exist per branch.
- **FR-106** — The process drains gracefully on shutdown.

## Non-Functional Requirements

- **Security**: deny by default at every gate; no credential in plug-in declarations,
  settings files or logs; tool servers run without host credentials (FR-48).
- **Audit**: no session without a record (FR-26); records hold no engagement content
  (FR-22).
- **Portability**: Quoin code depends on batten and Tether public surfaces only;
  Databricks specifics stay behind batten providers.
- **Hygiene**: no client, organization or personal data; fabricated fixtures; public-quality
  docs (OR-5).
- **Determinism**: CI runs no live model; doubles and cassettes are versioned beside
  the suites.

## Acceptance Test Sketches

| Requirement | Scenario | Input | Expected Output |
|-------------|----------|-------|-----------------|
| P0-1 | Reload mid-turn | A scripted turn streaming on a session; the page reloads | Turn completes from follow; no duplicated text |
| P0-1 | Concurrent turn | Two turns posted to one session | One proceeds; the other is refused |
| P0-2 | Excluded engagement | A team member excluded from one engagement reads a document on it | `not_entitled` on `Host.invoke` (hidden, as if absent); direct read returns no rows |
| P0-2 | Source down | Entitlement provider raises | `entitlement_unavailable`; no table query runs |
| P0-3 | Ungranted operation | Operation with no grant under required grants | Denied with a typed reason |
| P0-4 | Audit content | A turn that reads a document | Record has tool, engagement, decision; no document text |
| P0-5 | Invalid arguments | Model calls `read_document` with a bad id type | No invoke; typed tool error to the model |
| P0-6 | Eval suite | engagement-qa JSONL suite on a replay double | Cases pass; `needs_model` cases skipped and recorded |
| P0-7 | Local run | Fresh checkout, local host, seed | Session answers from fabricated documents |

## Technical Context

- **Language/Runtime**: Python with uv, at batten's consumer floor (Python 3.11) or later (concern python-uv).
- **Key Libraries**: batten wheels (DocumentDrivenDX/batten, from `973de25`
  0.1.0a3 onward); `novirhiza-tether` 0.3.2 or later; UMF 0.10.18.
- **Data/Storage**: PostgreSQL 18 locally; Lakebase on Databricks.
- **APIs**: batten operations transport and the batten agent-session route (batten
  CONTRACT-033, Proposed).
- **Platform Targets**: batten local host; batten `embedded` profile on Databricks
  Apps (batten ROADMAP (generic host profiles, `embedded`)).

These record the plan; ADR-001, ADR-002 and ADR-005 carry the rationale.

## Constraints, Assumptions, Dependencies

### Constraints

- **Technical**: Quoin may not implement a mechanism batten or Tether owns (ADR-003).
- **Business**: Public repository; MIT OR Apache-2.0; copyright Synaptiq.
- **Compliance**: Exclusions and an organization-owned audit record (OR-6).

### Assumptions

- batten accepts the records merged in batten PR 78 (ADR-022, CONTRACT-032, CONTRACT-033, the
  CONTRACT-024 amendment) substantially as proposed, and CONTRACT-035 (batten PR 80),
  and adopts the feature requests sent to it: BFR-02, BFR-04, BFR-05, BFR-07, BFR-08 and BFR-11
  (architecture, Batten dependency register).
- UMF's `related` row rule works on batten's PostgreSQL binding (prototype M1).
- Tether 0.3.2 integrates through `batten.tether` with small or no Tether changes.

### Dependencies

- **batten**: host contract, identity, ledger, secrets, operations, stores, jobs,
  model, audit export, packaging, workers, browser client.
- **Tether**: agent loop, journal, approvals, guards, testing graders.
- **UMF**: record definitions, domain pack, row rules.
- **praxis-harness** origin/main `9ac842eb`: source of parity behavior, prompts and
  eval suites (read-only).

## Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| batten records stay unwritten or change shape | Med | High | Prototype milestones force each record; Quoin tracks them in the implementation plan |
| `related` rule fails on batten | Med | Med | Fall back to `via`, then an app-side guard (plan B.4) |
| Deterministic double passes by construction | Med | Med | Port praxis demo-model rules; keep cassettes beside suites; run `needs_model` cases manually |
| Cross-process streaming on Databricks | High | Med | Sticky routing or relay decided before production (FEAT-018) |
| Parity scope creep | Med | Med | SD-001 records a disposition per capability; dropped items need a reason |

## Open Questions

Owner decisions from the plan, section C, items 3–13, plus two more. The owner,
Erik LaBianca, answers each.

- [x] Entitlement altitude: a batten concept (owner, 2026-12-14). Quoin consumes batten's
  resource authorization port (CONTRACT-035, Proposed) and supplies policy data. — FEAT-002
  enforcement waits until batten builds it.
- [x] Clock ownership on Databricks: the platform scheduler; BFR-03 is deferred (ADR-011).
- [ ] Should the host admit any verified workspace person with a default role, and
  should required grants become the default now? — blocks FEAT-003.
- [ ] Is the batch-written access table acceptable for exclusions, or should UMF gain a
  negating row rule? — blocks FEAT-002 storage design.
- [ ] Does Quoin migrate its own schema at startup during the Databricks stage while
  batten schemas use the provisioning identity? — blocks FEAT-018.
- [x] Agent workflow declaration: batten CONTRACT-033 (Proposed, merged in batten PR 78)
  declares agents with workflow states, separate from UMF record workflows (ADR-020).
- [x] Runtime code admission: dropped (BFR-09). Plug-ins ship as reviewed releases.
- [ ] Does the UMF emitter move upstream, and who owns the lift? — blocks FEAT-010
  convergence.
- [ ] Frame envelope: rename and keep praxis's version 1, or start a new version? — waits with
  BFR-10 (deferred).
- [ ] Is no batten record (not requested; Tether follow covers turns) a realtime sibling or a log mode of messaging channels?
  — blocks non-agent follow in FEAT-017.
- [ ] Does document parsing (and later Delta plus Vector Search) become a batten
  Databricks provider or stay Quoin corpus code? — blocks FEAT-011.
- [ ] Final distribution name (working name `novirhyza-quoin`). — blocks packaging.
- [x] Workflow scope: three general workflows; praxis's industry-specific workflows are not
  carried (OR-7).

## Success Criteria

- The prototype milestone M8 passes in Quoin's CI on batten wheels: the ported
  `engagement-qa` eval cases pass on the double (one `needs_model` case manual),
  a document of another engagement is refused `x.batten.denied` (audit `outside_scope`) in a
  pinned session, a direct read hides only an individually denied document,
  an excluded person gets `not_entitled` on `Host.invoke` while the direct read returns nothing,
  `annotate_document` (action `write`) under a `write`-only deny on a readable document returns
  `excluded`, a person
  cannot read another person's session, and the Playwright flow streams an answer.
- SD-001 assigns every praxis capability an owner and direction.
- No Quoin module implements a mechanism listed as batten's or Tether's in ADR-003.
