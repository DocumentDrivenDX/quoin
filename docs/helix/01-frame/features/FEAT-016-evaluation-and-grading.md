---
ddx:
  id: FEAT-016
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

# FEAT-016: Evaluation and grading

**Status**: Draft
**Feature ID**: FEAT-016
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Evaluation and grading
**Covered PRD Requirements**: FR-89–92
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Every workflow ships a JSONL eval suite. CI runs each suite through the real engine
against deterministic model doubles and grades the outcomes. Cases that need a live
model are skipped in CI and run manually.

## Ideal Future State

A workflow author changes a prompt; CI replays the suite's cassettes and reports
which checks failed: a tool not called, a denial missing or a citation absent. The
result names the workflow version and commit.

## Problem Statement

- **Current situation**: praxis has its own graders and eval runner.
- **Pain points**: The graders are generic agent mechanism.
- **Desired outcome**: Tether's testing runner and graders; suites stay Quoin's.

## Traceability

- praxis FEAT-002 (Authoring and evals); `plugins/*/evals.jsonl` format (`input`,
  `checks`, `engagement`, `needs_model`, `attachments`).
- praxis modules: `graders.py`, `workflow_evals.py`, `demo_model.py` (praxis-harness
  origin/main 9ac842eb).
- Owner requirements: OR-1, OR-4.

## Ownership

- **batten mechanism**: none (testing helpers are a batten roadmap item).
- **Tether mechanism**: eval runner and graders over praxis's JSONL format (plan K12).
- **Quoin policy and content**: suites, fabricated engagements, cassettes, demo-model
  rules.

## Requirements

- **EVL-01**: CI must run each workflow's suite against a scripted or replay double.
  (FR-89)
- **EVL-02**: Graders must check at least tool called, tool denied and citation
  present, keeping praxis's `denied:` prefix and document-citation semantics. (FR-90)
- **EVL-03**: `needs_model` cases must be skipped in CI and recorded as skipped.
  (FR-91)
- **EVL-04**: Results must record workflow version and source commit. (FR-92)

### Non-Functional Requirements

- **Determinism**: Identical inputs and cassettes give identical grades.

## User Stories

None yet.

## Acceptance Criteria

- engagement-qa suite: four cases pass on the replay double; one is skipped as
  `needs_model`.
- A deliberately broken prompt makes a case fail with a named check.

## Edge Cases and Error Handling

- **Cassette missing for a case**: the case fails, not skips.

## Constraints and Assumptions

- Doubles can pass by construction; cassettes stay beside suites and `needs_model`
  cases stay manual (plan B.4 risk 3). Record the praxis commit graders were copied
  from (risk 4).

## Dependencies

- **Other features**: FEAT-005, FEAT-006, FEAT-012.
- **External**: Tether testing.

## Out of Scope

- Live-model benchmarking in CI.

## Open Questions

- Does the eval runner live in Tether or batten (plan K12 "T or B")? Owner.
