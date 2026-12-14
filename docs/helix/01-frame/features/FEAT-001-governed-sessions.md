---
ddx:
  id: FEAT-001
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

# FEAT-001: Governed sessions and streamed turns

**Status**: Draft
**Feature ID**: FEAT-001
**Priority**: P0
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Governed sessions and streamed turns
**Covered PRD Requirements**: FR-1–8
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

A session is one conversation between one person and the workflows Quoin runs for
them, on at most one engagement. This feature makes sessions durable, private to their
owner and serial, and makes each turn stream and stay followable. It realizes PRD
FR-1–8 on Tether's engine and journal, bound by batten.

## Ideal Future State

An analyst types a request and sees the answer grow, with each tool call shown as it
runs. They reload the page mid-turn and the turn completes without repeated text. A
second tab follows the same turn. After a redeploy the session is still in the list,
grouped by engagement. A colleague who guesses the session id sees "not found".

## Problem Statement

- **Current situation**: praxis runs its own turn loop, advisory-lock turn lock,
  turn-event table, stream and watch routes.
- **Pain points**: That mechanism duplicates Tether's engine and journal and batten's
  planned agent-session route, and only praxis maintains it.
- **Desired outcome**: The same session guarantees with no Quoin-owned loop or lock.

## Traceability

- praxis FEAT-001 Governed sessions (Start, Lifecycle, Organize, Ownership,
  Concurrency, Windows areas); praxis ADR-020 (conversation needs no engagement), ADR-049
  (turn events followed by any window).
- praxis modules: `praxis/harness.py`, `turn_loop.py`, `step_budget.py`,
  `postgres_sessions.py`, `stream_routes.py`, `watch_routes.py` (praxis-harness
  origin/main 9ac842eb).
- Owner requirements: OR-1, OR-4.

## Ownership

- **Tether mechanism**: engine, step budget, stop reasons, append-only journal, fenced
  per-session lease (the turn lock), follow and replay (Tether CONTRACT-002,
  CONTRACT-003).
- **batten mechanism**: `batten.tether` binding, agent-session capability and turn SSE
  route (batten ADR-022, CONTRACT-033; Proposed, unwritten).
- **Quoin policy and content**: session records as UMF (ADR-008), per-workflow step
  ceilings, session naming and tags, suggestion prompts.

## Functional Areas

| Area | User question | Responsibility |
|------|---------------|----------------|
| Start | Can I just ask? | Accept a request with no workflow or engagement chosen. |
| Lifecycle | Is my session still there? | Durable session, history, close. |
| Ownership | Is it mine alone? | Owner-only reads and turns. |
| Concurrency | What if I send twice? | One turn per session across instances. |
| Streaming | What is happening now? | Incremental text and tool rows; follow and replay. |
| Organize | Where is that session? | Names, tags, grouping. |

## Requirements

### Functional Requirements by Area

#### Start
- **SES-01**: The system must accept a request with no workflow and no engagement set and
  must never disable input while no turn runs. (FR-1)

#### Lifecycle
- **SES-02**: Sessions and transcripts must survive process restart and redeploy. (FR-2)
- **SES-03**: A closed session must keep its record and refuse new turns. (FR-2)

#### Ownership
- **SES-04**: Every session read and turn must be scoped to the owner; a non-owner
  must receive the same outcome as for a nonexistent id, and the attempt must be
  audited. (FR-3)

#### Concurrency
- **SES-05**: A second turn on a session with a running turn must be refused, on any
  instance. (FR-4)

#### Streaming
- **SES-06**: Tool activity must be visible before answer text in the same turn. (FR-5)
- **SES-07**: A window that reloads or opens later must follow a running turn and
  replay a finished one without duplicated text. (FR-6)
- **SES-08**: A turn whose process dies must be recorded as interrupted. (FR-6)
- **SES-09**: A turn must stop at the workflow's step ceiling with a recorded stop
  reason. (FR-7)

#### Organize
- **SES-10**: A person must be able to name and tag sessions and list them by recency,
  engagement, tag and workflow; naming and tags change no permissions. (FR-8)

### Non-Functional Requirements

- **Security**: Ownership checks run before any data load.
- **Reliability**: No turn text is lost on reload during a running turn.

## User Stories

None yet. The acceptance criteria below stand in until stories exist.

## Acceptance Criteria

- A scripted turn lists, reads and answers with stop reason `final`; tool rows precede
  text in the stream.
- A looping double stops at the step ceiling with a recorded reason.
- Two concurrent turns: one proceeds, one is refused.
- A killed turn is recovered as `interrupted`.
- Reload mid-turn completes from follow without duplicate text; a second tab follows.
- A second person reading the session gets the not-found outcome; the attempt is in
  the audit record.

## Edge Cases and Error Handling

- **Actor change mid-follow**: the follow is refused (conflict), not served.
- **Turn running during redeploy**: recorded interrupted; the session stays usable.

## Constraints and Assumptions

- Tether streams provisional text only within the owning process; Databricks needs
  sticky routing or a relay (plan B.4 risk 5).
- Turn deadlines are the turn's own, not the host's per-call timeout.

## Dependencies

- **Other features**: FEAT-003, FEAT-004, FEAT-005, FEAT-006, FEAT-017.
- **External**: Tether CONTRACT-002, CONTRACT-003; batten CONTRACT-033 (Proposed).

## Out of Scope

- Session sharing between people. Engagement rules (FEAT-002). Voice dictation (parity
  disposition in SD-001).

## Open Questions

- Should session records beyond Tether's journal hold anything other than what the UI
  lists (ADR-008)? Owner.
