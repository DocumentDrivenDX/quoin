---
ddx:
  id: SD-001
  type: solution-design
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-007
      kind: informed_by
---

# SD-001: praxis feature parity

**Status**: Proposed. This is a design only; nothing is built.

**Feature**: cross-cutting. It covers FEAT-001 to FEAT-018 against owner requirement OR-1.
**Artifact**: `docs/helix/02-design/solution-designs/SD-001-praxis-feature-parity.md`

## Scope

- This is the parity matrix from praxis-harness to Quoin. It has one row for each capability in
  [[quoin.inventory.praxis]] (156 CAPs, praxis-harness origin/main 9ac842eb). Each row gives:
  - the Quoin feature that carries the capability;
  - its owner;
  - the batten or Tether record it depends on;
  - the migration direction;
  - the stage at which parity is due.
- It proves OR-1. Every praxis capability is carried, retired into batten or Tether, or
  dropped with a reason that the owner confirms.
- It is not a technical design. Exact surfaces belong to batten and Tether contracts. Per-feature
  behaviour belongs to the FEAT specifications.
- Governing artifacts:
  - [[quoin.prd]] (OR-1 to OR-7);
  - [[ADR-003]] (ownership boundary);
  - [[ADR-007]] (retire the praxis plug-in platform into batten);
  - the plan, batten `docs/helix/plan-praxis-on-batten.md` (draft): sections A.1 to A.6 and B.
- **Record status.** batten and Tether records are cited in plain text. "(Proposed)" marks the
  records batten PR 78 and PR 80 merged (ADR-022, CONTRACT-032, CONTRACT-033, CONTRACT-035, the
  CONTRACT-024 amendment);
  none is built. "ROADMAP" marks a batten ROADMAP item. "BFR-nn" marks a batten feature request,
  with its status in the architecture's Batten dependency register. "(exists)" means working batten code. Tether records are cited at Tether `8547d8b` (0.3.2).

## Requirements Mapping

### Functional Requirements

| Requirement | Technical Capability | Component | Priority |
|------------|---------------------|-----------|----------|
| OR-1 Feature parity | One matrix row for every CAP, each with a FEAT, an owner and a stage. Drops are listed and need the owner's decision. | Parity matrix | P0 |
| OR-2 Deploys as a batten app | Hosting CAPs are carried by FEAT-018: local PostgreSQL host for the prototype, `embedded` profile at Stage 3. | Matrix, hosting area | P0 |
| OR-3 batten stack, not ad hoc | Each duplicated praxis mechanism has the direction →B or B←: identity, ledger, jobs, model, audit export, packaging, workers. | Matrix, direction column | P0 |
| OR-4 Tether is the loop | Loop, turn lock, events, approvals, graders and the gateway wire have the direction →T. | Matrix, direction column | P0 |
| OR-5 Open-source-ready | Organization-specific content is dropped (theme tokens). Seed rows stay fabricated. | Drop list | P0 |
| OR-6 Governance | Authorization, engagement entitlement, engagement lock and audit CAPs are due at prototype M3 or M8. | Matrix, stage column | P0 |
| OR-7 General business workflows | praxis's industry-specific workflow CAPs are dropped; the confirm-then-research and monitoring CAPs carry into `company-research` and `topic-watch`, declared as batten CONTRACT-033 agent workflows. | Matrix, workflow areas; drop list | P0 |

### NFR Impact on Architecture

| NFR | Requirement | Architectural Impact | Design Decision |
|-----|------------|---------------------|-----------------|
| Security | Deny by default, typed denials, exclusions fail closed (OR-6) | Entitlement and decision-point CAPs depend on batten's resource authorization port (CONTRACT-035, Proposed) and its rule 7 (deny by default). Quoin supplies policy data and reason values. | BR-3 |
| Auditability | A complete record of every model and tool call (OR-6) | Audit CAPs depend on batten feature request BFR-04 slots. Quoin declares the events and attributes (Quoin ADR-010). | Quoin keeps audit semantics |
| Maintainability | No second copy of a platform (OR-3) | A capability that batten or Tether will own has no Quoin implementation beyond an interim. | BR-2 |
| Portability | Public repository (OR-5) | No CAP keeps organization-specific content. | BR-4 |

## Solution Approaches

### Approach 1: Port praxis wholesale into the Quoin repository

**Description**: Copy praxis-harness, rename it, then replace parts over time.
**Pros**: Every capability is present on day one, and it is the shortest path to parity on paper.
**Cons**: The plug-in platform that duplicates batten comes along with it (ADR-089/090,
CONTRACT-033/034, the SDK), and so does a second agent loop. That breaks OR-3 and OR-4 from the
start. It also carries the raw-SQL core state, the organization-specific theme and organization text, which
breaks OR-5.
**Evaluation**: Rejected.

### Approach 2: Keep praxis as is, with batten embedded only for identity and the ledger

**Description**: Gap-analysis Option A with no convergence: praxis stays the product, and batten
is a library inside it.
**Pros**: Lowest risk to praxis's own releases.
**Cons**: Quoin would not exist as a batten app (OR-2). Tether would never become the loop
(OR-4). Both platforms would live on indefinitely.
**Evaluation**: Rejected. It remains the Stage 3 interim for capabilities not yet moved.

### Approach 3: One owner per capability under the three-owner boundary (selected)

**Description**: Apply plan A.1 and Quoin ADR-003 to each CAP:
- mechanism goes to batten;
- agent mechanism goes to Tether;
- domain policy and content stay in Quoin;
- operator scripts go to tooling.

Each CAP gets a direction from plan A.4 and a stage from plan B and the staged path.
**Pros**: Each capability has exactly one home, and the parity check is mechanical (BR-1).
Prototype scope is explicit.
**Cons**: Many batten records the matrix depends on are Proposed and unwritten. Parity for those
rows depends on batten and Tether work.
**Evaluation**: Selected.

**Selected Approach**: Approach 3.

**Architecture/ADR impact**: None beyond [[ADR-003]] and [[ADR-007]]. Open owner decisions are
listed under Gaps.

## Domain Model

```mermaid
erDiagram
    CAPABILITY ||--|| FEATURE : "carried by"
    CAPABILITY }o--|| OWNER : "owned by"
    CAPABILITY }o--o{ RECORD : "depends on"
    CAPABILITY }o--|| STAGE : "reaches parity at"
    FEATURE }o--|{ OWNER_REQUIREMENT : "serves"
    CAPABILITY {
        string id "CAP-nnn"
        string grade "inventory evidence grade"
        string direction "keep | →B | B← | →T | ↑U | drop"
    }
    OWNER {
        string name "batten | Tether | Quoin | tooling | dropped"
    }
    RECORD {
        string id "batten or Tether record"
        string status "exists | Proposed | unbuilt"
    }
    STAGE {
        string name "prototype M3-M8 | Stage 3 | Stage 4 | later | dropped"
    }
```

### Business Rules

- **BR-1** — Every CAP has one row, one FEAT and one owner. A CAP whose owner is `dropped` also
  appears in the drop list with a reason, and it stays proposed until the owner confirms it.
- **BR-2** — A CAP owned by batten or Tether has no permanent Quoin implementation. If praxis code
  must run first, it is an interim with an exit stage, as in plan A.4's "interim rule".
- **BR-3** — A CAP that enforces OR-6 (authorization, entitlement, engagement lock, audit) cannot be
  staged later than the stage where the first workflow that relies on it ships.
- **BR-4** — No CAP is carried with organization-specific names, text or data. Such content is replaced
  with neutral or fabricated content, or the CAP is dropped.
- **BR-5** — Direction codes follow plan A.4:
  - **→B**: the praxis piece retires into batten's.
  - **B←**: batten adopts praxis's design, generalised.
  - **↑U**: it moves upstream to UMF/Weft.
  - **→T**: it retires into Tether.
  - **keep**: Quoin keeps it as domain policy or content.
  - **drop**: it is not carried.

## System Decomposition

### Component: Parity matrix
- **Purpose**: Gives each CAP its FEAT, owner, dependency, direction and stage.
- **Responsibilities**: OR-1 traceability; the input for FEAT acceptance and implementation-plan
  sequencing.
- **Requirements Addressed**: OR-1, OR-3, OR-4.
- **Interfaces**: It cites batten and Tether records by id. It defines no surface.
- **Owned by TDs**: none. Each FEAT's technical designs cite the CAP ids they close.

### Component: Per-FEAT summary
- **Purpose**: Shows that every FEAT-001 to FEAT-018 has at least one CAP and an owner
  requirement.
- **Requirements Addressed**: OR-1.

### Component: Drop list and scope decisions
- **Purpose**: Gives the reasons for proposed drops and lists the CAPs whose scope the owner
  must decide.
- **Requirements Addressed**: OR-1, OR-5.

### Component Interactions

```mermaid
graph TD
    INV[quoin.inventory.praxis CAP rows] --> M[Parity matrix]
    PRD[quoin.prd OR-1..OR-7] --> M
    ADR3[ADR-003 boundary] --> M
    ADR7[ADR-007 platform retirement] --> M
    M --> S[Per-FEAT summary]
    M --> D[Drop list]
    S --> FEAT[FEAT-001..018 specs]
    M --> IP[quoin.implementation-plan stages]
```

## Parity Matrix

"Depends on" names the batten or Tether record whose behaviour the CAP needs. "none" means Quoin
needs nothing new from batten or Tether. A parity stage of "prototype M-n" is a milestone in plan
B.2. "Stage 3" means embedded on Databricks, and "Stage 4" means platform convergence. "later"
means after Stage 4, or when the workflow is scheduled.

### Sessions and turns

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-001 | Start a session from a request with no engagement; conversation needs no engagement, engagement work does | FEAT-001 | Quoin | batten CONTRACT-033 (Proposed) | keep | prototype M5 | The engagement-optional rule is Quoin policy; the session itself is a Tether session. |
| CAP-002 | Turn loop: model steps, tool calls, stop reasons | FEAT-001 | Tether | Tether CONTRACT-002; batten CONTRACT-033 (Proposed); batten ADR-022 (Proposed) | →T | prototype M5 | Quoin builds no loop (OR-4). praxis keeps its loop only inside embedded mode until engagement-qa runs on Tether. |
| CAP-003 | Per-workflow step budget | FEAT-001 | Tether | Tether CONTRACT-002 (`max_steps`) | →T | prototype M5 | The ceiling per workflow is a Quoin value in the agent profile. |
| CAP-004 | At most one turn per session across app instances (turn lock) | FEAT-001 | Tether | Tether CONTRACT-003 (fenced per-session lease) | →T | prototype M5 |  |
| CAP-005 | Streamed turn over server-sent events | FEAT-001 | batten | batten CONTRACT-033 (Proposed) turn route | →T | prototype M6 | Cross-process streaming of provisional text is a Stage 3 gap (sticky routing or a relay). |
| CAP-006 | Turn events kept in the store and followed from any window of the owner | FEAT-001 | Tether | Tether CONTRACT-003 (follow/replay); batten CONTRACT-033 (Proposed) | →T | prototype M6 |  |
| CAP-007 | Session state derived by the harness and reported to the UI | FEAT-001 | Quoin | Tether CONTRACT-003 (turn status) | keep | Stage 3 | State names and the derivation are Quoin's; turn status comes from Tether's journal. |
| CAP-008 | A session is invisible to other principals | FEAT-001 | Quoin | batten feature request BFR-02 UMF row rules | keep | prototype M8 | M8 acceptance: a person cannot read another person's session. |
| CAP-009 | Close a session, keep its record, resume after a redeploy | FEAT-001 | Quoin | batten feature request BFR-02; Tether CONTRACT-003 | keep | Stage 3 | Session record is a UMF record (Quoin ADR-008); recovery of an interrupted turn is Tether's. |
| CAP-010 | Session list: find by engagement or tag, labels, hide | FEAT-001 | Quoin | batten feature request BFR-02 | keep | Stage 3 |  |
| CAP-011 | Session facts and composer choices kept beyond a turn and correctable by the person | FEAT-001 | Quoin | batten feature request BFR-02 | keep | Stage 3 |  |
| CAP-012 | Suggested next message from one gated quick-tier call | FEAT-001 | Tether | Tether auxiliary profiles (designed, no record cited in the plan) | →T | later | Mechanism Tether; prompt text Quoin (plan A.2 table 1). |
| CAP-013 | Session naming from the first request | FEAT-001 | Tether | Tether auxiliary profiles (designed, no record cited in the plan) | →T | later | Mechanism Tether; prompt text Quoin. |
| CAP-014 | Fold turns and copy the transcript as text | FEAT-017 | Quoin | none | keep | later |  |
| CAP-015 | Dictate a message instead of typing | FEAT-017 | dropped | none | drop | dropped | Proposed drop: never built. |
| CAP-016 | Switch off a tool for one session | FEAT-007 | Tether | Tether CONTRACT-002 (`hidden_tools` hook) | →T | later | The per-session choice is Quoin state; hiding is a Tether hook. |
| CAP-017 | Per-person rate and message limits | FEAT-005 | batten | the batten CONTRACT-024 amendment alias budgets | →B | Stage 3 | Per-person budgets are a batten model capability; limit values are Quoin's. |
| CAP-018 | Model-written content renders as sanitized markdown and never fetches an address the model chose | FEAT-017 | Quoin | none | keep | prototype M6 | M6 authored page renders the streamed answer; carry the no-fetch rule as a test. |

### Model access

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-019 | Model tiers are gateway services; a tier must accept function tools | FEAT-005 | batten | the batten CONTRACT-024 amendment; batten CONTRACT-024 (exists, v1) | →B | prototype M4 | Tiers become batten model aliases; tier names are Quoin values. |
| CAP-020 | Reasoning effort chosen per session | FEAT-005 | batten | the batten CONTRACT-024 amendment | →B | prototype M4 |  |
| CAP-021 | Gateway client: wire format, streaming, transport, error mapping | FEAT-005 | Tether | Tether CONTRACT-001, Tether ADR-013 (Databricks AI Gateway profile); the batten CONTRACT-024 amendment | →T | Stage 3 | No third copy. Check request tags and policy-block mapping against Tether ADR-013. |
| CAP-022 | Model calls run on behalf of the person, with `traceparent` and request tags | FEAT-005 | batten | the batten CONTRACT-024 amendment; batten feature request BFR-05 | →B | Stage 3 | Interactive calls only; jobs use application-mode aliases (Quoin ADR-011). Out of prototype scope (no OBO locally). |
| CAP-023 | Model gate: authorize a tier call, record it, lock the engagement once sent to a model | FEAT-002 | Quoin | batten CONTRACT-035 (Proposed); Tether scope package (unbuilt) | keep | prototype M5 | The lock rule is Quoin's engagement policy; the gate runs inside Tether's policy sequence. |
| CAP-024 | Plugin model port: calls as the app with a per-person budget | FEAT-005 | batten | the batten CONTRACT-024 amendment; the batten CONTRACT-024 amendment | →B | Stage 4 |  |
| CAP-025 | Deterministic demo model for offline runs | FEAT-016 | Tether | Tether `ScriptedModel`, `ReplayModel` | →T | prototype M7 | Port the demo model's rules into scripted doubles and cassettes (plan B.4 risk 3). |
| CAP-026 | Gateway inference-table reads joined to the session record | FEAT-004 | Quoin | batten CONTRACT-017 (exists, v2 amendment Proposed); Tether correlation ids | keep | Stage 3 | The UC read is Quoin's over batten governed data. |

### Tools and confirmation

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-027 | Tool execution with typed results through the harness gate pipeline | FEAT-007 | batten | batten CONTRACT-032 (Proposed); Tether CONTRACT-002 gate sequence | →B | prototype M4 | Tools are batten operations; validation, permission and audit come from `Host.invoke`. |
| CAP-028 | Typed denials returned to the model, with a denial threshold | FEAT-007 | batten | batten CONTRACT-035 (Proposed); batten CONTRACT-032 (Proposed) | →B | prototype M4 | Reason vocabulary is batten's (CONTRACT-035: `not_entitled`, `excluded`, `outside_scope`, mapped per surface in Quoin ADR-006); Quoin adds none. Keep praxis's `denied:` prefix for graders (plan B.4 risk 4). |
| CAP-029 | A person approves a tool call before it runs, seeing what will be held; narrowed arguments | FEAT-007 | Tether | Tether CONTRACT-002 §9 (`ArgumentTransform`) | →T | Stage 4 | Confirmation wording is Quoin's. Plan gap Q8: per-call approval versus operator ledger. |
| CAP-030 | Administrator tool policy for everyone | FEAT-007 | batten | batten CONTRACT-027 (exists, ledger) | →B | Stage 3 |  |
| CAP-031 | Tool results scanned for prompt injection before the model sees them | FEAT-006 | Tether | Tether `ResultGuard` port (exists) | →T | Stage 3 | Rule list is Quoin content. |
| CAP-032 | Harness floor on a connected tool's result | FEAT-008 | Tether | Tether `ResultGuard` port (exists) | →T | Stage 4 |  |
| CAP-033 | Web search as a gated tool behind a provider port | FEAT-007 | Quoin | batten CONTRACT-032 (Proposed); batten CONTRACT-029 (exists, egress) | keep | later | Provider choice is a deployment value. |
| CAP-034 | Load a web page only at an address the person or a search supplied | FEAT-007 | Quoin | batten CONTRACT-029 (exists, egress) | keep | later | The provenance rule is Quoin policy over batten egress. |
| CAP-035 | Tool views render in an opaque-origin sandbox and take the harness gates | FEAT-017 | batten | batten feature request BFR-10 (deferred) | B← | later | Frames are not in the first UI (FEAT-017). |

### MCP and sandboxed tool servers

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-036 | MCP client for connected servers; the operator names the tools a server offers | FEAT-008 | batten | batten feature request BFR-06 (deferred) | →B | later | MCP waits for Tether. |
| CAP-037 | Workspace-hosted MCP servers, read as the app and called as the person | FEAT-008 | batten | batten feature request BFR-06 (deferred; carries the MCP half of the delegated-credential request) | →B | later | MCP waits for Tether. |
| CAP-038 | Remote MCP servers with retry and secret handling | FEAT-008 | batten | batten feature request BFR-06 (deferred); batten CONTRACT-028 (exists, secrets) | →B | later | MCP waits for Tether. |
| CAP-039 | A plugin brings its own tool server, run only when approved | FEAT-008 | batten | batten ROADMAP (worker transport); batten CONTRACT-027 (exists, ledger) | B← | Stage 4 |  |
| CAP-040 | Namespace sandbox for tool servers inside a Databricks Apps container | FEAT-008 | batten | batten ROADMAP (worker transport) | B← | Stage 4 |  |
| CAP-041 | Stdio MCP servers exist only in the local dev host; deployed praxis stays a client | FEAT-008 | batten | batten ROADMAP (worker transport) | →B | Stage 4 | The dev-only rule becomes a batten workers rule; no Quoin code. |
| CAP-042 | An operator lists a plugin tool as organization-wide so it runs without an engagement | FEAT-002 | Quoin | batten CONTRACT-035 (Proposed; `resource_required` exemption) | keep | later |  |

### Workflows and registry

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-043 | Workflow declared as a manifest in a registry source, with a schema version | FEAT-006 | batten | batten CONTRACT-033 (Proposed) agent profile | →B | prototype M5 | Profile shape is batten's; every value (prompt, tools, tier, states) is Quoin content. |
| CAP-044 | An open session keeps its pinned workflow version | FEAT-006 | Quoin | batten CONTRACT-033 (Proposed) | keep | Stage 3 |  |
| CAP-045 | Default workflow as the front door; a person can request a workflow that does not exist | FEAT-006 | Quoin | batten CONTRACT-033 (Proposed) | keep | later |  |
| CAP-046 | Routing picks the workflow from the request and offers a switch | FEAT-006 | Quoin | the batten CONTRACT-024 amendment | keep | later |  |
| CAP-047 | Workflow menu and catalog | FEAT-006 | Quoin | none | keep | later |  |
| CAP-048 | Workflow states over what the session holds, resolved each model step | FEAT-006 | Tether | Tether `prompt_section`, `hidden_tools` hooks; batten CONTRACT-033 (Proposed) | →T | later | Mechanism Tether; facts and states Quoin. Plan C8 asks whether states stay in the profile. |
| CAP-049 | Workflow inputs and getting-started opens | FEAT-006 | Quoin | batten CONTRACT-033 (Proposed) | keep | later |  |
| CAP-050 | Skills: digest-pinned text a workflow binds and the model loads through a gated tool | FEAT-006 | Tether | Tether skills provider (designed, no record cited in the plan) | →T | later | Skill text is Quoin content. |
| CAP-051 | Plugin author checks: validate, eval, scaffold, schema | FEAT-016 | tooling | batten `batten.packaging` (ROADMAP) | B← | Stage 4 |  |

### Identity, personas and authorization

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-052 | Identity from the Databricks Apps proxy headers only | FEAT-003 | batten | batten `RequestGate` (exists); batten ROADMAP (generic host profiles, `embedded`) | →B | Stage 3 | batten also verifies the token; praxis parsing is deleted. |
| CAP-053 | Per-request person token and token-scope diagnostics | FEAT-003 | batten | batten feature request BFR-05; batten `TokenVault` (exists) | →B | Stage 3 |  |
| CAP-054 | Workspace directory lookup for details the proxy headers lack | FEAT-003 | batten | batten Databricks identity provider (exists, SCIM) | →B | Stage 3 |  |
| CAP-055 | Persona separate from the login, with kinds and a picker | FEAT-003 | Quoin | batten roles and groups (exist) | keep | Stage 3 | Quoin ADR-009. Persona switching is out of prototype scope. |
| CAP-056 | Groups mapped to persona kinds | FEAT-003 | Quoin | batten ROADMAP (group admission) | keep | Stage 3 | Admission by group is in batten at the pin and waits for Quoin to configure it (FR-19). |
| CAP-057 | Administrator-editable identity map with staff-directory identifier | FEAT-003 | Quoin | batten feature request BFR-02 | keep | Stage 3 |  |
| CAP-058 | A person sees who praxis thinks they are | FEAT-003 | Quoin | batten `RequestGate` (exists) | keep | Stage 3 |  |
| CAP-059 | One deny-by-default decision point with typed reasons | FEAT-003 | batten | batten CONTRACT-035 (Proposed; rule 7 for the default) | →B | prototype M3 | batten host allows every operation when no grants are declared today; K5 test must fail if that returns. |
| CAP-060 | Per-module grant model in its own database, reached as the person | FEAT-010 | Quoin | batten CONTRACT-018 (exists, graph data); batten CONTRACT-035 (Proposed) | keep | later | Possibly a second source of CONTRACT-035 rows (plan A.2 table 2). |

### Engagements and entitlements

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-061 | Engagement taken from the request when it names an entitled engagement | FEAT-002 | Quoin | none | keep | prototype M8 |  |
| CAP-062 | Engagement entitlement: team minus exclusions, fail closed | FEAT-002 | batten | batten CONTRACT-035 (Proposed; resource entitlements); BFR-02 `related` rule | →B | prototype M8 | The port is batten mechanism (owner direction 2026-12-14); Quoin supplies policy data (teams, exclusions) and fills the access table backstop (Quoin ADR-006). |
| CAP-063 | Engagement lock: a session keeps its engagement once a model has worked under it | FEAT-002 | Quoin | Tether scope package (unbuilt) to pin the engagement; batten CONTRACT-035 (Proposed; held-scope check) | keep | prototype M8 | Pinning is Tether mechanism; the check that a call stays inside the held engagement is CONTRACT-035 (`x.batten.denied` with audit `outside_scope`, `policy_denied`). Kind `engagement` and its rules are Quoin data. |
| CAP-064 | Dataset rows governed by Unity Catalog policies on governed tags through one identity table | FEAT-002 | Quoin | batten CONTRACT-017 (exists; grants and policy report Proposed) | keep | Stage 3 | Administration is Quoin plus infrastructure; batten adds only a report. |
| CAP-065 | Engagement close, retention and hold | FEAT-002 | Quoin | none | keep | later |  |

### Audit and tracing

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-066 | Audit record: one entry per step and per gate decision, as OpenTelemetry spans | FEAT-004 | Quoin | batten feature request BFR-04 app attributes and denial capture | keep | prototype M3 | Which events and attributes are Quoin's (Quoin ADR-010); the slots are batten's. |
| CAP-067 | Trace export joined with the model gateway collector by `traceparent` | FEAT-004 | batten | batten feature request BFR-04 OTLP and propagation | →B | Stage 3 | A copy for analysis; the record is the host's table (Quoin ADR-010). |
| CAP-068 | Browser spans reach the collector through the app | FEAT-004 | batten | batten feature request BFR-04 browser relay | →B | Stage 3 |  |
| CAP-069 | Audit spans name the client through the engagement | FEAT-004 | Quoin | batten feature request BFR-04 | keep | prototype M3 |  |
| CAP-070 | Session record the owner reads: model and tool calls with time, tokens, cost and the gateway row | FEAT-004 | Quoin | Tether CONTRACT-003 (journal); batten feature request BFR-04 | keep | Stage 3 |  |
| CAP-071 | Plugin audit and telemetry registry | FEAT-004 | batten | batten feature request BFR-04 | →B | Stage 4 |  |
| CAP-072 | Report of what Unity Catalog enforces on the attachment chunk table | FEAT-011 | Quoin | batten CONTRACT-017 grants and policy report (Proposed) | keep | later |  |

### Artifacts

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-073 | A harness-held, versioned artifact the model writes and revises through tools, read beside the transcript | FEAT-009 | Quoin | batten feature request BFR-02; batten CONTRACT-032 (Proposed) | keep | later |  |
| CAP-074 | An artifact saved as a PDF | FEAT-009 | Quoin | batten feature request BFR-08 single-use downloads | keep | later |  |
| CAP-075 | PDF viewer with stored highlights and annotations | FEAT-017 | Quoin | batten feature request BFR-02 | keep | later |  |

### Organization context on UMF

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-076 | Organization context as UMF's domain pack, unchanged, in a fabricated data plugin providing praxis's organization-context contract | FEAT-010 | Quoin | batten feature request BFR-02; UMF domain pack | keep | prototype M8 | Seed for M8 comes from these fabricated rows. |
| CAP-077 | Dataset component: a plugin provides governed tables and engagement-bound statements | FEAT-010 | batten | batten feature request BFR-11 named statements | →B | Stage 3 | Which parameter is required (`:engagement`) is Quoin's. |
| CAP-078 | Example tables generated and loaded by a workspace job | FEAT-010 | tooling | none | keep | later |  |
| CAP-079 | Use-case inventory and catalog page read from the grant model | FEAT-010 | Quoin | batten CONTRACT-018 (exists, graph data) | keep | later |  |
| CAP-080 | Grant console for engineer and administrator personas | FEAT-010 | Quoin | batten CONTRACT-018 (exists) | keep | later |  |
| CAP-081 | Ontology port an app's code reads and writes through | FEAT-010 | batten | batten CONTRACT-019 (exists, ontology) | →B | Stage 4 |  |

### Corpus, attachments and retrieval

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-082 | Attach files to a message; bytes are volume files referenced from the session | FEAT-011 | batten | batten CONTRACT-006 (exists, Volumes); batten feature request BFR-08 uploads | →B | Stage 3 | Out of prototype scope. |
| CAP-083 | Attachment text from the platform parser behind a port | FEAT-011 | batten | batten feature request BFR-07 extractor port | →B | Stage 4 | Plan C13: whether the Databricks parser becomes a batten provider. |
| CAP-084 | Attachments chunked, embedded and searched through session tools | FEAT-011 | batten | batten feature request BFR-07; batten CONTRACT-026 (exists, vector) | →B | Stage 4 |  |
| CAP-085 | Attachment processing as background jobs, with a wait for readiness | FEAT-011 | batten | batten CONTRACT-021 (exists) | →B | Stage 4 | On the platform scheduler (ADR-011). |
| CAP-086 | Chunk stores: pgvector, Delta plus Vector Search, hybrid keyword search | FEAT-011 | batten | batten feature request BFR-07; batten CONTRACT-026 (exists) | →B | Stage 4 |  |
| CAP-087 | Corpus spec: a recipe-versioned pipeline that reads, embeds and enriches documents | FEAT-011 | Quoin | none (no second user, plan A.2 table 4) | keep | later |  |
| CAP-088 | Organization corpus readable only by the engagement team, enforced by the platform | FEAT-011 | Quoin | batten CONTRACT-017 (exists); batten feature request BFR-07 | keep | later |  |
| CAP-089 | Document pipeline plugin: administrator sources, download queue, originals volume, retries | FEAT-011 | Quoin | batten CONTRACT-021 (exists); batten CONTRACT-006 (exists) | keep | later |  |
| CAP-090 | Engagement documents listed and read for a session | FEAT-011 | Quoin | batten CONTRACT-032 (Proposed); batten feature request BFR-02 | keep | prototype M8 | The two engagement-qa tools. |
| CAP-091 | Plugin search port over vectors | FEAT-011 | batten | batten feature request BFR-07 | →B | Stage 4 |  |

### Workflow plug-ins

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-092 | `assistant`: default workflow that answers, looks up public information and finds or requests a workflow | FEAT-001 | Quoin | batten CONTRACT-033 (Proposed) | keep | later | Conversation without a workflow is session behaviour. |
| CAP-093 | Document-query workflow: answer a question from one engagement's documents | FEAT-012 | Quoin | batten CONTRACT-032, CONTRACT-033 (Proposed); batten CONTRACT-035 (Proposed) | keep | prototype M8 | Carried as `engagement-qa` with state-gated document tools. Acceptance: the ported cases pass on the double; the `needs_model` case is run by hand. |
| CAP-094 | Prior-work search workflow: find earlier documents like a described passage | FEAT-012 | dropped | none | drop | dropped | Industry-specific (OR-7). Corpus search (FEAT-011) keeps the mechanism. |
| CAP-095 | Document-review workflow: compare a document with a checklist of approved positions, with a risk-rating skill | FEAT-012 | dropped | none | drop | dropped | Industry-specific (OR-7). |
| CAP-096 | Time-entry review workflow: work a review queue of time entries before invoicing | FEAT-012 | dropped | none | drop | dropped | Industry-specific (OR-7). |
| CAP-097 | `public-research`: look up public information and read pages | FEAT-013 | Quoin | batten CONTRACT-029 (exists, egress) | keep | later | Becomes the `company-research` web tools. |
| CAP-098 | Time-entry query workflow: time recorded on one engagement | FEAT-012 | dropped | none | drop | dropped | Industry-specific (OR-7). |
| CAP-099 | `example`: SDK showcase task board | FEAT-006 | dropped | none | drop | dropped | Proposed drop: an SDK showcase. batten's approval desk proves the mechanism. |
| CAP-100 | `genie-ask`: ask a business question of a workspace Genie space through MCP | FEAT-012 | Quoin | batten feature request BFR-06 (deferred) | keep | later | Owner decision: in scope for parity or dropped (open question). |
| CAP-101 | `trace-search`: read-only SQL over gateway traces and inference tables | FEAT-004 | Quoin | batten feature request BFR-06 (deferred); batten feature request BFR-04 | keep | later | An operator workflow over the audit record. |
| CAP-102 | Party-research workflow: confirm the parties found in documents, then research each on the public web into a sourced profile | FEAT-013 | Quoin | batten CONTRACT-033 (Proposed) states; Tether CONTRACT-002 approvals | keep | later | Generalized as `company-research`: confirm the subject, then state-gated web research. |
| CAP-103 | Research document written by the harness and saved as a PDF by printing the pane | FEAT-013 | Quoin | none | keep | later | The internal and shareable brief. |

### Public-source monitoring

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-104 | Findings chat workflow over the monitor's findings | FEAT-014 | Quoin | batten CONTRACT-033 (Proposed) | keep | later | Carried as the `topic-watch` agent. |
| CAP-105 | Collection of newly posted public documents, tiered by what each source permits | FEAT-014 | Quoin | batten CONTRACT-020, CONTRACT-021 (exist) | keep | later | Scheduled as the batch identity (ADR-011). |
| CAP-106 | A finding is screened by a model and verified by code; evidence is verbatim with its location | FEAT-014 | Quoin | the batten CONTRACT-024 amendment | keep | later |  |
| CAP-107 | Parties named in a collected document, optionally from a public records service | FEAT-014 | dropped | none | drop | dropped | Specific to one document type (OR-7). |
| CAP-108 | Findings browse routes and screens over a pinned snapshot on an app-owned volume | FEAT-014 | Quoin | batten CONTRACT-006 (exists) | keep | later |  |
| CAP-109 | Subscriptions as structured filters, with email alerts that send each item once | FEAT-014 | Quoin | batten CONTRACT-022 (exists, notifications); batten CONTRACT-020 (exists) | keep | later |  |
| CAP-110 | Coverage: which sources and windows were and were not collected | FEAT-014 | Quoin | none | keep | later |  |
| CAP-111 | Review records, assignments, inter-reviewer agreement and a labeled set | FEAT-014 | Quoin | batten feature request BFR-02 | keep | later |  |
| CAP-112 | Monitor shell app and its control screens | FEAT-014 | Quoin | batten feature request BFR-10 (deferred) | keep | later | Authored pages first (FEAT-017). |

### Jobs and schedules

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-113 | Durable job queue on Lakebase: lease, heartbeat, retry, progress | FEAT-015 | batten | batten CONTRACT-021 (exists) | →B | Stage 4 | The queue retires into batten jobs on the platform scheduler. Lease, heartbeat and progress are not carried while BFR-03 is deferred. |
| CAP-114 | Job fairness and job kinds | FEAT-015 | batten | batten feature request BFR-03 (deferred) | B← | later |  |
| CAP-115 | One scheduler with two drivers: Databricks jobs and an in-app tick | FEAT-015 | batten | batten CONTRACT-020 (exists); batten ADR-018 | →B | Stage 4 | Platform driver only; the in-app tick is not carried (Quoin ADR-011). |
| CAP-116 | Person-acting schedules with owner confirmation and per-app limits | FEAT-015 | batten | batten feature request BFR-03 (deferred) | B← | later | No job acts as a person (Quoin ADR-011). |
| CAP-117 | Plugin jobs and requests run as a person through a Postgres `SET ROLE` ladder | FEAT-015 | batten | batten feature request BFR-05 (per-person Lakebase roles; spike first) | →B | Stage 3 | Requests only. Person-acting jobs wait with BFR-03. |
| CAP-118 | Databricks job runs: trigger, watch, and a lineage drift check | FEAT-015 | batten | batten CONTRACT-020 (exists, Databricks Jobs) | →B | Stage 4 |  |
| CAP-119 | Plugin events and event workers | FEAT-015 | batten | batten CONTRACT-007 (exists, messaging) | →B | Stage 4 |  |

### Evaluation

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-120 | Graders: tool called, tool denied, cites a document | FEAT-016 | Tether | Tether testing (eval runner, plan task K12; no record) | →T | prototype M7 | Keep the `denied:` prefix and `doc-*` citation semantics; record the praxis commit copied. |
| CAP-121 | Workflow eval runner over each manifest's `evals.jsonl` suite | FEAT-016 | Tether | Tether testing (plan task K12; no record) | →T | prototype M7 | Suites with fabricated engagements stay Quoin content. |
| CAP-122 | Monitor evaluation bench over a labeled set | FEAT-016 | Quoin | none | keep | later |  |

### Web application and HTTP API

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-123 | HTTP API of FastAPI handlers with a generated schema behind the actor | FEAT-017 | Quoin | batten CONTRACT-001 (exists) operations; batten feature request BFR-08 | keep | Stage 3 | Handlers move to batten operations one at a time. |
| CAP-124 | React single-page app with deep links, its own CSP and legacy redirects | FEAT-017 | Quoin | batten feature request BFR-10 (deferred) | keep | later | First UI: authored pages on the approval-desk pattern with Tether browser packages (FEAT-017). |
| CAP-125 | Component library and theme tokens from an organization design system | FEAT-017 | dropped | batten ADR-015 (UI delivery) | drop | dropped | Proposed drop: organization-specific tokens conflict with OR-5. A neutral theme replaces them. |
| CAP-126 | In-shell app frames: call/result protocol, host-drawn confirms, downloads | FEAT-017 | batten | batten feature request BFR-10 (deferred) | B← | later | Frames are not in the first UI. Plan C11 frame envelope waits with BFR-10. |
| CAP-127 | A frontend-only app is a declared script bundle rendered full page in the sandbox | FEAT-017 | batten | batten feature request BFR-10 (deferred) | B← | later |  |
| CAP-128 | Administration screens: plugin wheels, schedules, identities, dashboards | FEAT-017 | Quoin | batten CONTRACT-027 (exists, ledger) | keep | Stage 4 |  |
| CAP-129 | Uploads and single-use downloads | FEAT-017 | batten | batten feature request BFR-08 file bodies | →B | Stage 4 |  |
| CAP-130 | Per-person SQL warehouse choice for plugin statements | FEAT-017 | batten | batten CONTRACT-017 (exists) | →B | Stage 4 |  |

### Hosting and deployment

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-131 | Databricks bundle with four targets: `ci-dev`, `ci-preview`, `stable`, `prod` | FEAT-018 | Quoin | batten ROADMAP (generic host profiles, `embedded`) embedded profile | keep | Stage 3 |  |
| CAP-132 | Administrative state on Lakebase; embedded PostgreSQL locally; 17 Alembic revisions | FEAT-018 | batten | batten `batten.lakebase` (exists); batten feature request BFR-02 | →B | Stage 3 | Core state becomes UMF records (Quoin ADR-008); raw SQL only as the Stage 3 interim. Plan C7 migrations open. |
| CAP-133 | Lakebase password handling and read grants | FEAT-018 | batten | batten `batten.lakebase`, `stores-migrate --grant-read` (exist) | →B | Stage 3 |  |
| CAP-134 | A release tag deploys the stable app on the Lakebase root; dev and previews on branches | FEAT-018 | tooling | none | keep | Stage 3 | Operator and CI tooling (plan A.1 refinement 5). |
| CAP-135 | One typed settings model over layered files; the bundle declares command and settings | FEAT-018 | Quoin | batten ADR-006 (typed files) | keep | Stage 3 |  |
| CAP-136 | Health and readiness routes with model, MCP and database probes | FEAT-018 | Quoin | batten ROADMAP (readiness, CONTRACT-001) probe registry | keep | Stage 3 | Routes and probes Quoin; registry batten. MCP probes only once BFR-06 is reopened. |
| CAP-137 | Build information badge | FEAT-018 | Quoin | none | keep | Stage 3 |  |
| CAP-138 | uv runs from the committed lock; CI builds the SPA and the platform runs no npm | FEAT-018 | tooling | none | keep | Stage 3 |  |
| CAP-139 | Infrastructure grants on what exists before a deploy; the deploy grants on what it creates | FEAT-018 | tooling | batten CONTRACT-017 grants report (Proposed) | keep | Stage 3 |  |
| CAP-140 | An administrator operation may run its own declared warehouse writes as the app | FEAT-018 | batten | batten CONTRACT-017 (exists; no service-identity reads) | →B | Stage 4 | Conflicts with batten CONTRACT-017's service-identity rule unless kept to writes. |
| CAP-141 | Architecture views and the guide generated by the HELIX documentor | FEAT-018 | tooling | none | keep | later |  |

### Plugin SDK and platform

| CAP | Capability | Quoin FEAT | Owner | Depends on | Direction | Parity stage | Notes |
|---|---|---|---|---|---|---|---|
| CAP-142 | A plugin is one spec in one wheel with a manifest of components | FEAT-006 | batten | batten CONTRACT-003 (exists, composition) via an emitter | →B | Stage 4 | Quoin ADR-007. PluginSpec stays the only source until the emitter lands. |
| CAP-143 | Plugin routes sit behind a gate the plugin cannot bypass | FEAT-006 | batten | batten CONTRACT-001 (exists) `Host.invoke` | →B | Stage 4 |  |
| CAP-144 | A plugin holds no connection, token or credential; it reaches files, search and models only through ports | FEAT-006 | batten | batten ROADMAP (worker transport) | B← | Stage 4 |  |
| CAP-145 | Plugin tables declared in UMF in a schema of their own, with NOLOGIN roles | FEAT-018 | batten | batten `umf_postgres` (exists) plus Weft upstream (gated on an open UMF issue: tables cannot install on Lakebase) | ↑U | Stage 4 | Disjoint schemas: no table migrated by both. Plan C10 owner of the lift open. |
| CAP-146 | Plugin operations: one operation serves a route, a chat tool and a bundle step | FEAT-007 | batten | batten CONTRACT-032 (Proposed); batten CONTRACT-001 (exists) | →B | Stage 4 | No operation gets two handlers. |
| CAP-147 | Plugin typed settings and secret references the operator sets | FEAT-018 | batten | batten CONTRACT-028 (exists, secrets); batten CONTRACT-027 (exists) | →B | Stage 4 |  |
| CAP-148 | Plugin packaging: build, check, digest | FEAT-018 | batten | batten `batten.packaging` (ROADMAP) | B← | Stage 4 | batten's checker must accept praxis wheels unchanged. |
| CAP-149 | Plugin wheels load from a Unity Catalog volume, approved by digest, imported only in a sandboxed worker | FEAT-006 | dropped | none | drop | dropped | Runtime admission is dropped (BFR-09). Plug-ins ship as reviewed releases. |
| CAP-150 | Sandboxed per-owner workers, a JSON-RPC broker and warm pools | FEAT-008 | batten | batten ROADMAP (worker transport) | B← | Stage 4 |  |
| CAP-151 | Plugin direct SQL only by declared permission | FEAT-006 | batten | batten CONTRACT-027 (exists, ledger) | →B | Stage 4 |  |
| CAP-152 | Plugin ontology types and the Unity Catalog grants a plugin needs, with a grants report | FEAT-018 | batten | batten CONTRACT-019 (exists); batten CONTRACT-017 grants report (Proposed) | →B | Stage 4 |  |
| CAP-153 | Plugin removal | FEAT-018 | dropped | none | drop | dropped | No runtime removal: a plug-in is removed by releasing without it (BFR-09 dropped). |
| CAP-154 | First-party plugin ships as a wheel the deploy builds and pins | FEAT-018 | tooling | batten `batten.packaging` (ROADMAP) | →B | Stage 4 |  |
| CAP-155 | Local dev host that runs one plugin on the real host with embedded PostgreSQL | FEAT-018 | batten | batten local PostgreSQL host (exists) | →B | Stage 4 | Retires into the batten local host. |
| CAP-156 | SDK command line: scaffold, check, build, test, generated documentation | FEAT-018 | batten | batten `batten.packaging` (ROADMAP) | B← | Stage 4 |  |

### Matrix totals

| Owner | CAPs |
|---|---|
| Quoin | 64 |
| batten | 59 |
| Tether | 16 |
| tooling | 7 |
| dropped | 10 |

| Direction | CAPs |
|---|---|
| keep | 69 |
| →B | 47 |
| B← | 12 |
| →T | 17 |
| ↑U | 1 |
| drop | 10 |

| Parity stage | CAPs |
|---|---|
| prototype M3 | 3 |
| prototype M4 | 4 |
| prototype M5 | 6 |
| prototype M6 | 3 |
| prototype M7 | 3 |
| prototype M8 | 7 |
| Stage 3 | 35 |
| Stage 4 | 35 |
| later | 50 |
| dropped | 10 |

**Batten dependency kind, by owner.** Counted from each row's Depends-on cell; a row can carry
several kinds, so the kind totals exceed 156. Every id is qualified by its repository: an id
counts for the repository named before it in the same `;`-separated clause ("batten" or
"Tether"), and an unqualified id counts as batten. Counting rules:
- *none*: the cell starts with "none" (23 rows, matching the explicit "none" cells);
- *adopted*: a batten ADR-022, CONTRACT-032, CONTRACT-033, CONTRACT-035, SD-010 or the
  CONTRACT-024 amendment;
- *existing*: a batten record on batten main (ADR-001..021, CONTRACT-001..030), a batten
  package, or "(exists)" in a batten clause;
- *ROADMAP* and *feature request*: a batten ROADMAP item or a BFR id, with the status in the
  architecture's register;
- *Tether*: any Tether-qualified record, package or "(exists)"; Tether CONTRACT-001..003 are not
  batten records.

| Dependency | CAPs | Quoin | batten | Tether | tooling | dropped |
|---|---|---|---|---|---|---|
| adopted in batten PR 78 or PR 80 | 33 | 17 | 12 | 4 | 0 | 0 |
| existing batten record or code | 54 | 20 | 30 | 0 | 3 | 1 |
| batten ROADMAP item | 13 | 3 | 8 | 0 | 2 | 0 |
| batten feature request, sent | 32 | 17 | 15 | 0 | 0 | 0 |
| batten feature request, deferred | 12 | 4 | 8 | 0 | 0 | 0 |
| Tether | 24 | 7 | 1 | 16 | 0 | 0 |
| none | 23 | 10 | 0 | 0 | 4 | 9 |

Exceptions, documented rather than forced into a kind:
- 13 rows depend only on Tether (CAP-003, CAP-004, CAP-007, CAP-012, CAP-013, CAP-016, CAP-025, CAP-029, CAP-031, CAP-032, CAP-050, CAP-120, CAP-121); some name Tether work with no record yet.
- CAP-145 also depends on an upstream UMF fix outside batten; it counts as *existing*
  (`umf_postgres`).
- CAP-063 counts both Tether (pinning) and batten CONTRACT-035 (the held-scope check).

CAPs waiting on each batten feature request:

| Request | Status | CAPs |
|---|---|---|
| BFR-02 | Sent | 12 |
| BFR-03 | Deferred | 2 |
| BFR-04 | Sent | 7 |
| BFR-05 | Sent | 3 |
| BFR-06 | Deferred | 5 |
| BFR-07 | Sent | 5 |
| BFR-08 | Sent | 4 |
| BFR-10 | Deferred | 5 |
| BFR-11 | Sent | 1 |

BFR-01 is adopted as batten CONTRACT-035. BFR-09 is dropped.

## Per-FEAT Summary

Every FEAT-001 to FEAT-018 has at least one CAP. The extension SDK (praxis FEAT-011) is not a
Quoin feature. Its CAPs map to FEAT-006 (declaration) and FEAT-018 (packaging and provisioning),
and batten owns them (Quoin ADR-007).

| FEAT | Name | CAP ids | Count | Owners of those CAPs | Owner requirements |
|---|---|---|---|---|---|
| FEAT-001 | Governed sessions and streamed turns | CAP-001..013, CAP-092 | 14 | Quoin 7, Tether 6, batten 1 | OR-1, OR-4 |
| FEAT-002 | Engagements and resource entitlements | CAP-023, CAP-042, CAP-061..065 | 7 | Quoin 6, batten 1 | OR-1, OR-6 |
| FEAT-003 | Identity, personas and authorization | CAP-052..059 | 8 | Quoin 4, batten 4 | OR-1, OR-3, OR-6 |
| FEAT-004 | Audit and observability | CAP-026, CAP-066..071, CAP-101 | 8 | Quoin 5, batten 3 | OR-1, OR-3, OR-6 |
| FEAT-005 | Model access through batten | CAP-017, CAP-019..022, CAP-024 | 6 | Tether 1, batten 5 | OR-1, OR-3 |
| FEAT-006 | Workflow plug-ins and registry | CAP-031, CAP-043..050, CAP-099, CAP-142..144, CAP-149, CAP-151 | 15 | Quoin 5, Tether 3, batten 5, dropped 2 | OR-1, OR-4 |
| FEAT-007 | Tools as operations and confirmations | CAP-016, CAP-027..030, CAP-033, CAP-034, CAP-146 | 8 | Quoin 2, Tether 2, batten 4 | OR-1, OR-3 |
| FEAT-008 | MCP tool sources and sandboxed workers | CAP-032, CAP-036..041, CAP-150 | 8 | Tether 1, batten 7 | OR-1, OR-3 |
| FEAT-009 | Artifacts | CAP-073, CAP-074 | 2 | Quoin 2 | OR-1 |
| FEAT-010 | Organization context on UMF | CAP-060, CAP-076..081 | 7 | Quoin 4, batten 2, tooling 1 | OR-1, OR-3 |
| FEAT-011 | Document corpus and retrieval | CAP-072, CAP-082..091 | 11 | Quoin 5, batten 6 | OR-1, OR-3 |
| FEAT-012 | Workflow catalog | CAP-093..096, CAP-098, CAP-100 | 6 | Quoin 2, dropped 4 | OR-1, OR-7 |
| FEAT-013 | Company research workflow | CAP-097, CAP-102, CAP-103 | 3 | Quoin 3 | OR-1, OR-7 |
| FEAT-014 | Topic watch workflow | CAP-104..112 | 9 | Quoin 8, dropped 1 | OR-1, OR-7 |
| FEAT-015 | Background jobs and schedules | CAP-113..119 | 7 | batten 7 | OR-1, OR-3 |
| FEAT-016 | Evaluation and grading | CAP-025, CAP-051, CAP-120..122 | 5 | Quoin 1, Tether 3, tooling 1 | OR-1, OR-4 |
| FEAT-017 | Web application and frames | CAP-014, CAP-015, CAP-018, CAP-035, CAP-075, CAP-123..130 | 13 | Quoin 6, batten 5, dropped 2 | OR-1, OR-3 |
| FEAT-018 | Deployment on batten hosts | CAP-131..141, CAP-145, CAP-147, CAP-148, CAP-152..156 | 19 | Quoin 4, batten 9, tooling 5, dropped 1 | OR-2, OR-3 |

## Drops

**Decided by the owner (OR-7, 2026-12-14).** praxis's industry-specific workflows are not carried.
The governance mechanisms they exercised (entitlements, confirmations, state-gated tools,
schedules, alerts) are carried through the general workflows in FEAT-012 to FEAT-014.

| CAP | Capability | Reason |
|---|---|---|
| CAP-094 | Prior-work search workflow | Industry-specific; corpus search (FEAT-011) keeps the mechanism. |
| CAP-095 | Document-review workflow against a position checklist | Industry-specific. |
| CAP-096 | Time-entry review workflow | Industry-specific. |
| CAP-098 | Time-entry query workflow | Industry-specific. |
| CAP-107 | Parties named in a collected document | Specific to one document type. |

**Decided by the owner (BFR-09, 2026-12-14).** Plug-ins ship as reviewed releases.

| CAP | Capability | Reason |
|---|---|---|
| CAP-149 | Plugin wheels load at run time after digest approval | No runtime admission. |
| CAP-153 | Plugin removal at run time | A plug-in is removed by releasing without it. |

**Proposed, awaiting the owner.**

| CAP | Capability | Reason |
|---|---|---|
| CAP-015 | Dictate a message instead of typing | Proposed drop: never built. |
| CAP-099 | `example`: SDK showcase task board | Proposed drop: an SDK showcase. batten's approval desk proves the mechanism. |
| CAP-125 | Component library and theme tokens from an organization design system | Proposed drop: organization-specific tokens conflict with OR-5. A neutral theme replaces them. |

### Scope decisions still open

| CAP | Capability | Why it needs the owner |
|---|---|---|
| CAP-100 | `genie-ask`: ask a business question of a workspace Genie space through MCP | Owner decision: in scope for parity or dropped. |
| CAP-101 | `trace-search`: read-only SQL over gateway traces and inference tables | Owner decision: carried as an operator workflow or dropped. |

The monitoring pipeline (CAP-104..112, except CAP-107) is carried at "later" as the
`topic-watch` workflow. In praxis it was built offline on fabricated data, and its live paths
were deferred.

## Traceability

| Requirement ID | Component | Design Element | Test Strategy |
|---------------|-----------|----------------|---------------|
| OR-1 | Parity matrix, per-FEAT summary | One row per CAP; each FEAT covered | A docs check that every CAP id in the inventory appears in the matrix exactly once. Each FEAT's acceptance cites its CAP ids. |
| OR-2 | Hosting rows | FEAT-018 CAPs staged at Stage 3 | Stage 3 acceptance in quoin.test-plan |
| OR-3 | Direction column | →B, B← and ↑U rows | Each such row closes when the batten record is accepted and the praxis mechanism is removed |
| OR-4 | Direction column | →T rows | Prototype M5 and M7 acceptance (plan B.2) |
| OR-5 | Drop list | Organization-specific CAPs dropped | Repository hygiene check: no organization names, fabricated fixtures only |
| OR-6 | Stage column | Governance CAPs at M3 and M8 | M3 and M8 acceptance: typed denials, `not_entitled` for a hidden document with an empty direct read, `excluded` for a `write` operation under a `write`-only deny on a readable document, `x.batten.denied` (audit `outside_scope`) for a document of another engagement in a pinned session, the sibling backstop, session isolation |

### Gaps

- [ ] **Unadopted batten needs**: 32 rows wait on a sent batten feature request, 12 on a
  deferred one and 13 on a ROADMAP item (Matrix totals). Mitigation: a row closes only when its batten record is accepted and
  built. Until then praxis keeps the capability in embedded mode
  (Approach 2 as the interim).
- [ ] **Tether records not named in the plan**: the auxiliary profiles, the skills provider and
  the scope package are designed or unbuilt, with no record id. Mitigation: ask Tether for record
  ids before Stage 4.
- [ ] **Open owner decisions** that change rows in this matrix:
  - plan C5: admission and defaults;
  - plan C6: exclusions in storage;
  - plan C7: migrations;
  - plan C10: UMF emitter (the ↑U row);
  - plan C11: frame envelope (waits with BFR-10);
  - plan C13: document parsing provider (corpus rows);
  - the final package name;
  - whether `genie-ask` and `trace-search` are carried.
- [ ] **Unverified inventory**: the praxis tests were not run (inventory open question 2).
  Mitigation: a parity claim for a CAP must cite a Quoin test, never the praxis grade.

## Concern Alignment

- **Concerns used**: [[quoin.concerns]], in particular the public-repository hygiene and
  security concerns.
- **Constraints honored**: Quoin builds no loop (OR-4). batten's CI carries no domain nouns (plan
  A.1 refinement 4). No organization content (OR-5).
- **ADRs referenced**: [[ADR-003]], [[ADR-007]]. Rows also cite Quoin ADR-006, ADR-008, ADR-009
  and ADR-010 by id.
- **Departures**: none.

## Constraints & Assumptions

- **Constraints**:
  - The baselines are fixed: praxis 9ac842eb, batten 973de25, Tether 8547d8b.
  - A new praxis commit needs a new inventory revision and a re-check of this matrix.
- **Assumptions**:
  - The plan's per-concern owner table (A.2) is the owner's intent. If the owner overturns a row,
    the matching CAP rows change owner and direction.
  - Stage boundaries follow the plan's staged path.
- **Dependencies**: batten and Tether, as cited per row.

## Risks

| Risk | Prob | Impact | Mitigation |
|------|------|--------|------------|
| batten records stay Proposed, so B rows never close | M | H | Stage gates in quoin.implementation-plan. praxis keeps the capability embedded meanwhile. |
| A CAP was missed because the survey read names, not behaviour | M | M | The inventory lists its exclusions. Each FEAT author checks the praxis FEAT and FR range it cites against this matrix. |
| The parity claim rests on praxis grades, not runs | M | M | BR-1 and the traceability test: parity is proved by Quoin tests |
| Owner drops a workflow late, after design work | L | M | The scope decisions are listed above for an early answer |
