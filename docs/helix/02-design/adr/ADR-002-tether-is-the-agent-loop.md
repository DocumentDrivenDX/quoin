---
ddx:
  id: ADR-002
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: TA-001
      kind: informed_by
    - id: FEAT-001
      kind: informed_by
    - id: FEAT-005
      kind: informed_by
    - id: FEAT-006
      kind: informed_by
    - id: FEAT-016
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-008
      kind: informed_by
---

# ADR-002: Tether is the agent loop, bound by batten.tether

**Status**: Accepted. Owner-directed 2026-12-14 (plan question C.1). Design only; nothing is built.

Depends on: batten ADR-022, CONTRACT-032, CONTRACT-033 (Proposed, merged in batten PR 78) and
the CONTRACT-024 amendment for streamed tool calls; Tether CONTRACT-001, CONTRACT-002, CONTRACT-003 (built, 0.3.2).

## Problem

Every praxis workflow is a governed agent turn: steps, tool calls, a per-workflow step budget,
pending confirmations with narrowed arguments, a per-session turn lock and a replayable turn
event log (praxis-harness origin/main 9ac842eb, `praxis/harness.py`, `praxis/confirmation.py`,
`praxis/tool_runner.py`). batten has none of this; its only place for a loop is a hook under a
per-call deadline (`packages/batten/src/batten/runtime/__init__.py:101`).

Tether 0.3.2 descends from praxis's design and already provides:
- a streaming, tool-calling model port with caller and application identity modes and
  deterministic doubles (Tether CONTRACT-001);
- an engine with one policy decision point, `max_steps`, approvals bound to one invocation,
  edited approvals, resume and result guards (Tether CONTRACT-002);
- an append-only PostgreSQL 18 journal with a fenced per-session lease and follow and replay
  (Tether CONTRACT-003).

batten's architecture says `batten.tether` binds Tether and must not be a second agent loop.

## Decision

We will run every Quoin agent turn on Tether, through `batten.tether` (batten ADR-022,
`batten.agent/1` in CONTRACT-033).

1. Quoin builds no loop, turn lock, journal or approval state.
2. Quoin reaches Tether only through batten: model calls through a batten model alias (CONTRACT-024 amendment)
   (the CONTRACT-024 amendment), tools as batten operations (CONTRACT-032), sessions through CONTRACT-033,
   workflow declarations as CONTRACT-033 agent workflow declarations. Quoin imports Tether directly only for a
   policy value hook the binding does not expose (for example a `ResultGuard` rule list), and a
   record names each such import. Named so far: `tether.client` and `tether.client.postgres`, for
   the model port, message and limit types that `batten.tether` takes as arguments and does not
   re-export (`demo.py`, `host.py`). `scripts/check_build.py` refuses every other Tether import.
3. Quoin supplies values: prompts, tool lists, step ceilings, workflow states (each with `when`
   facts, a tool subset and a prompt section, enforced by batten's state provider and its
   `state_tool_not_offered` dispatch check) and the facts' implementations,
   skills text, the injection-scan rule list, eval suites with fabricated engagements.
4. Eval running uses Tether's testing graders; suites stay Quoin's (FEAT-016).

## Why We Chose This

### Over a batten-native loop
About 15-20 more engineer-days (a turn lease and event store as a batten ADR-021 component, plus
BFR-08 and no batten record (not requested)), and it contradicts batten's architecture (plan B.4, risk 1).

### Over keeping praxis's loop as a Quoin library
It keeps the duplicate the owner asked to retire (OR-4) and leaves model, tool and audit paths
outside batten's gates.

## Consequences

**Good**: the turn semantics praxis relies on already exist and are released. One model, tool,
budget and audit path per host.

**Trade-offs**:
- Tether lacks MCP, a scope-kinds package (`tether.scope`, unbuilt; Tether ADR-017 makes it
  optional) and cross-process streaming of provisional text.
- Integration is untested. pydantic-ai must stay inside the `batten-tether` wheel; the attempt
  recorder must thread through batten's budget and ledger; distribution names differ
  (`novirhiza-tether` versus `novirhyza-*`).
- A Tether pin change that alters step, approval or recovery semantics is a version change in
  CONTRACT-033 and must be re-run against Quoin's evals.

**Drift signals to watch**: a Quoin module holding a turn lock or step counter; a model call that
bypasses the batten model alias; a tool that is not an operation or MCP tool.

## Assumptions

- Engagement scope can be pinned per session without `tether.scope`: the prototype sets the engagement
  once on Quoin's `Session` record (plan B.1). Invalidated if multi-engagement sessions (`grows`
  mode, praxis ADR-020) are in parity scope before a scope package exists.

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): "What changed", A.2 table 1, B.4.
- batten ADR-022 (Proposed); batten docs/helix/02-design/architecture.md, `batten.tether`.
- Tether 0.3.2: CONTRACT-001..003, ADR-017.
