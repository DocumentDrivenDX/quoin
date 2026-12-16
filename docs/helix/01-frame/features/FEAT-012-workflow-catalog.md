---
ddx:
  id: FEAT-012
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

# FEAT-012: Workflow catalog

**Status**: Draft
**Feature ID**: FEAT-012
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Workflow catalog
**Covered PRD Requirements**: FR-66–71
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

The catalog is the small set of general business workflows Quoin ships: three agent
workflows declared against batten CONTRACT-033 (agent sessions and agent workflows, Proposed),
each with states, `when` facts, a tool subset and a prompt section per state, and an
evaluation suite on fabricated data. None is specific to one industry. `engagement-qa` is the
first one built (prototype M8).

## Ideal Future State

Each workflow appears in the catalog with its version and state table, passes its evaluation
suite in CI, including a case that proves a hidden tool is refused, and runs unchanged on the
local and the Databricks host.

## Problem Statement

- **Current situation**: praxis ships workflow plug-ins as manifests on its own harness. Most
  of them encode one industry's vocabulary and documents.
- **Pain points**: The content is tied to praxis's manifest format, and its domain-specific
  workflows do not generalize to other professional-services work.
- **Desired outcome**: A few general workflows, declared once as batten agent workflows, that
  exercise every governance mechanism Quoin carries (entitlements, state-gated tools,
  confirmations, audit, schedules).

## The catalog

| Workflow id | Purpose | States (in order) | State-gated tools | Spec |
|---|---|---|---|---|
| `engagement-qa` | Answer questions from the documents of one engagement the person may access, citing document ids | `choose`, `answer` | `list_documents`, `read_document` only in `answer` | this spec |
| `company-research` | Research a company from public sources into a sourced brief | `scope`, `collect`, `synthesize`, `review` | web tools only in `collect`; drafting only from archived sources | FEAT-013 |
| `topic-watch` | Define a watch on public sources and review what it finds | `define`, `watch` | finding tools only once the watch is confirmed | FEAT-014 |

### `engagement-qa` state table

Agent tools: `list_engagements`, `list_documents`, `search_documents`, `read_document`
(CONTRACT-032 operation tools). `list_documents` and `search_documents` declare resource `engagement` from its `engagement_id` input and
`read_document` declares resource `document` from its `document_id` input, both with action
`read` (the workflow has no mutating tool); batten resolves a
document's engagement from the record and refuses one outside the held engagement
(`x.batten.denied`, audit `outside_scope`; ADR-006).

| State | `when` | Tools | Prompt section |
|---|---|---|---|
| `choose` | — | `list_engagements` | Ask which engagement the question is about; list only engagements the person may access. |
| `answer` | `engagement_held` | `list_documents`, `search_documents`, `read_document` | Answer only from the held engagement's documents and cite each document id used. |

Fact `engagement_held` is true when the session's held scope names an engagement. Only the host
sets that scope, when Quoin's own route starts the session for an engagement the person chose on
the page; nothing changes it afterwards. `list_engagements` is not offered in `answer`, because no
resource ties it to the session and it would name the person's other engagements. If access is
withdrawn mid-session, the entitlement check (FEAT-002) refuses every further request of the session.

## Traceability

| Catalog item | praxis source (praxis-harness origin/main 9ac842eb) | Owner requirement |
|---|---|---|
| `engagement-qa` | the document-query workflow (CAP-093) over engagement documents (CAP-090) | OR-1, OR-7 |
| `company-research` | the confirm-then-research party workflow (CAP-102, CAP-103) and public lookup (CAP-097) | OR-1, OR-7 |
| `topic-watch` | the public-document monitoring pipeline, findings, subscriptions and coverage (CAP-104 to CAP-110) | OR-1, OR-7 |
| Not carried | praxis's industry-specific workflows: prior-work search (CAP-094), document review against a position checklist (CAP-095), time-entry review (CAP-096), time-entry query (CAP-098), and the SDK example plug-in (CAP-099); see SD-001 | OR-7 |
| Owner decision | the two workspace-hosted workflows (CAP-100, CAP-101) | OR-1 |

Conversation without a workflow (praxis's general assistant) is session behaviour, FEAT-001.

## Ownership

- **batten mechanism**: the agent workflow declaration, state resolution and enforcement
  (`prompt_section`, `hidden_tools`, and the `before_call` refusal `state_tool_not_offered`)
  from batten CONTRACT-033; operations as tools from CONTRACT-032.
- **Tether mechanism**: engine, approvals, journal and provider hooks.
- **Quoin policy and content**: each workflow's instructions, tools, state table, registered
  facts, prompts and evaluation suite.

## Requirements

- **CAT-01**: The catalog must contain `engagement-qa`, `company-research` and
  `topic-watch`, each declared as a batten agent workflow with a version, a state table of
  at most 8 states and an evaluation file. (FR-66)
- **CAT-02**: `engagement-qa` must list and read only documents of the held engagement and
  cite document ids. (FR-67)
- **CAT-03**: `engagement-qa` must not offer `list_documents` or `read_document` before
  `engagement_held` is true; a call to either is refused `state_tool_not_offered`. (FR-68)
- **CAT-04**: Every fact a workflow uses must be registered by Quoin and computed from
  application records or the session's held scope, never from model output. (FR-69)
- **CAT-05**: Workflow instructions, prompts and fixtures must be industry-neutral. (FR-70)
- **CAT-06**: Every workflow must ship an evaluation suite on fabricated data, with at least
  one case that proves a state-gated tool is refused. (FR-71)

### Non-Functional Requirements

- **Hygiene**: Prompts and suites contain no client, organization or person names (OR-5).

## User Stories

None yet.

## Acceptance Criteria

- Admission accepts each workflow's state table (batten CONTRACT-033 admission rules).
- `engagement-qa`: a scripted `read_document` call in `choose` is refused and no operation is
  invoked; after the engagement is held, the same call succeeds and the answer cites the
  document id.
- `engagement-qa` passes the cases ported from praxis's document-query suite on the
  deterministic model double; the case that needs a live model is run by hand (plan M8).

## Edge Cases and Error Handling

- **Engagement the person may not access**: no session is started about it; the route answers
  `denied` (FEAT-002).
- **Fact raises or times out**: the step fails closed with `state_unavailable`.

## Constraints and Assumptions

- Fixtures use fabricated, industry-neutral engagements, documents, companies and sources.
- The state table follows batten CONTRACT-033 admission rules: at most 8 states, no `when` on the
  first, each later state's facts include the previous state's, every agent tool offered by some
  state.

## Dependencies

- **Other features**: FEAT-002, FEAT-006, FEAT-007, FEAT-013, FEAT-014, FEAT-016.
- **batten**: CONTRACT-032, CONTRACT-033 (Proposed).

## Out of Scope

- Industry-specific workflows. A deployment may add its own; they are not part of Quoin.

## Open Questions

- Should a fact also see the session's committed tool results (batten CONTRACT-033 open
  question 2)? `company-research` would use it for `sources_archived`; until then it reads
  application records.
