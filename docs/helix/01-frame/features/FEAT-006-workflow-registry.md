---
ddx:
  id: FEAT-006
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

# FEAT-006: Workflow plug-ins and registry

**Status**: Draft
**Feature ID**: FEAT-006
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Workflow plug-ins and registry
**Covered PRD Requirements**: FR-32–39
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

A workflow is a declaration: prompt, tools, tier, scope context, roles, states,
skills and evals. Quoin validates and publishes declarations, pins a session to a
version, routes requests to workflows, and applies states, skills and the injection
scan through Tether's hooks.

## Ideal Future State

A workflow author changes a prompt, runs the check and evals on their machine, and
publishes. Open sessions keep the old version; new ones get the new. A malformed
declaration is refused with a reason and the previous version stays on the menu.

## Problem Statement

- **Current situation**: praxis loads manifests (`plugin.toml`, `prompt.md`,
  `evals.jsonl`), routes by model, resolves workflow states and loads skills in its
  own harness.
- **Pain points**: The declaration format and its hooks are generic agent mechanism
  owned by one domain app.
- **Desired outcome**: batten's agent profile declaration, consumed by Tether, filled
  with Quoin's values.

## Traceability

- praxis FEAT-002 Plug-in contract (Manifest and registry, Authoring and evals, Menu,
  Session pins, Skills); praxis FEAT-001 Routing area; praxis ADR-003, ADR-005,
  ADR-055 (skills), ADR-063 (workflow states).
- praxis modules: `workflows.py`, `states.py`, `skills.py`, `scan.py`; `plugins/*/`
  manifests (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-4.

## Ownership

- **batten mechanism**: agent profile declaration (batten CONTRACT-033, Proposed);
  composition and packaging of the unit (batten CONTRACT-003; ADR-007).
- **Tether mechanism**: `prompt_section` and `hidden_tools` hooks, skills provider,
  `ResultGuard` for the scan, auxiliary profiles for routing and naming.
- **Quoin policy and content**: prompts, tool lists, tiers, states and their facts,
  skill text, the injection-scan rule list, routing prompt.

## Functional Areas

| Area | Question | Responsibility |
|------|----------|----------------|
| Declaration | Is this workflow valid? | Validate and publish; keep the last good version. |
| Routing | Which workflow fits? | Model routing; optional catalog. |
| Steps | What may the model do now? | States, skills, scan. |

## Requirements

#### Declaration
- **WFL-01**: A declaration must be validated before publishing; an invalid version
  must be refused with a reason, and the previous version must stay published. (FR-32)
- **WFL-02**: Declarations must carry no credential; a key or value shaped like one
  must be refused naming the key path, never the value. (FR-32)
- **WFL-03**: A session must keep the workflow version it started with. (FR-33)
- **WFL-04**: A workflow must declare its scope context (`engagement`, fixed or growing);
  a workflow pinning an engagement tool without it must be treated as fixed `engagement`.
  (FR-39)

#### Routing
- **WFL-05**: The router must select a published workflow the person may run; with no
  fit, the model answers with no tools. (FR-34)
- **WFL-06**: The catalog must list published workflows as an optional start. (FR-34)

#### Steps
- **WFL-07**: Declared states must set the prompt section and visible tools at each
  step from session facts. (FR-35)
- **WFL-08**: Skills must load only through a gated tool, pinned with the workflow,
  and each load must be recorded. (FR-36)
- **WFL-09**: Tool results must pass the injection scan before the model sees them;
  hits must be recorded. (FR-37)

#### Authoring
- **WFL-10**: An author must be able to check and run evals locally with the
  production loader. (FR-38)

### Non-Functional Requirements

- **Security**: Declarations are inert; publishing runs no code.

## User Stories

None yet.

## Acceptance Criteria

- A declaration naming an unknown tool is refused; the previous version stays.
- A session started on version 1 keeps version 1 after version 2 publishes.
- A state that hides a tool prevents the model from calling it at that step.
- A tool result containing a scan-rule hit is flagged in the record.

## Edge Cases and Error Handling

- **Router proposes a workflow the person may not run**: not offered.
- **Skill text changed after pinning**: the pinned digest is used.

## Constraints and Assumptions

- The prototype uses one agent profile (engagement-qa) (plan B.1).

## Dependencies

- **Other features**: FEAT-005, FEAT-007, FEAT-016.
- **External**: batten CONTRACT-033 (Proposed); Tether hooks.

## Out of Scope

- A Quoin plug-in SDK, packaging tool or runtime wheel admission (retired; ADR-007).

## Open Questions

- Is the agent profile a batten contract, and do states stay separate from
  `umf.workflow` (plan C8)? Owner.
- None on admission: plug-ins ship as reviewed releases (BFR-09 dropped, owner 2026-12-14).
