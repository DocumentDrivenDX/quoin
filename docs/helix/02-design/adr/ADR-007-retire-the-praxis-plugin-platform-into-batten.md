---
ddx:
  id: ADR-007
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: quoin.inventory.praxis
      kind: informed_by
    - id: FEAT-001
      kind: informed_by
    - id: FEAT-004
      kind: informed_by
    - id: FEAT-006
      kind: informed_by
    - id: FEAT-007
      kind: informed_by
    - id: FEAT-008
      kind: informed_by
    - id: FEAT-015
      kind: informed_by
    - id: FEAT-016
      kind: informed_by
    - id: FEAT-017
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-011
      kind: informed_by
---

# ADR-007: Retire the praxis plug-in platform into batten and Tether

**Status**: Proposed. Design only; nothing is built.

Depends on: batten CONTRACT-003 (exists), ADR-022, BFR-09, BFR-03, BFR-03, BFR-10, ROADMAP (worker transport),
CONTRACT-032, BFR-04, BFR-05, BFR-09, ROADMAP (worker transport); `batten.packaging`
(ROADMAP item).

## Problem

praxis's plug-in platform (praxis ADR-089, ADR-090; praxis CONTRACT-033 frames; praxis
BFR-06 schedules; `packages/praxis-plugins-sdk`) duplicates batten: UMF emitter, packaging,
operations, frame UI, jobs, schedules, sandboxed workers. The extension SDK (praxis FEAT-011) is
therefore not a Quoin feature. OR-1 still requires every praxis capability to be carried, retired
or dropped with a reason.

## Decision

We will retire each praxis platform piece in the direction below and carry no second copy in
Quoin. Direction codes: **→B** the praxis piece retires into batten's; **B←** batten adopts
praxis's design, generalised; **↑U** both move upstream to UMF/Weft; **→T** it retires into
Tether.

| Praxis piece | batten or Tether equivalent | Direction | Interim rule | Order |
|---|---|---|---|---|
| Turn loop, confirmation, turn lock, `turn_events`, session watch, stream routes | Tether via `batten.tether` | →T | praxis's loop stays inside embedded mode until engagement-qa runs on Tether | prototype, then Stage 4 |
| `gateway*.py` wire and stream code | Tether's Databricks adapter behind a batten model alias (CONTRACT-024 amendment) | →T (no third copy) | check request tags and policy-block mapping against Tether ADR-013 | Stage 3 |
| SDK UMF DDL emitter and migration planner | `umf_postgres` plus Weft | ↑U, gated on an open UMF issue | disjoint schemas: no table migrated by both | Stage 4, external |
| SDK packaging | `batten.packaging` | B← | keep `praxis-plugin build`; batten's checker accepts praxis wheels unchanged | Stage 4 |
| `PluginSpec`, `praxis_plugin.json` | batten CONTRACT-003 composition | →B, staged via an emitter | PluginSpec is the only source of truth; batten reads it only through the emitter | Stage 4, after `batten.umf` `assess()` |
| Operation adapters (route, chat tool, bundle) | batten operations plus CONTRACT-032 | →B | no operation gets two handlers | after CONTRACT-032 |
| Sandboxed workers and broker | `batten.workers` (ROADMAP (worker transport), ROADMAP (worker transport)) | B← | praxis workers run praxis plug-ins; batten hooks stay in-process, admitted at deploy | Stage 4 |
| Volume wheels, `plugin_wheel_approvals` (praxis ADR-090) | batten feature request BFR-09, BFR-09, ledger approval | B← (shared tier) | both praxis volumes keep working through praxis's loader as app data | Stage 4, declarations first |
| Job queue (praxis ADR-036, `postgres_jobs.py`), schedules (praxis CONTRACT-034), `JobSpec` | `batten.jobs` plus BFR-03, BFR-03 | B← semantics, →B queue | one queue per database; never cross-call | first in Stage 4 |
| Frame UI (praxis CONTRACT-033) | batten browser client (BFR-10) | B← | praxis keeps its code until batten's passes praxis's frame tests | Stage 4 |
| `identity.py`, `user_token.py`, `token_scopes.py` | batten gate, token vault, BFR-05 | →B | — | Stage 3 |
| `database.lakebase_password`, `read_grants.py` | `batten.lakebase`, `stores-migrate --grant-read` | →B | — | Stage 3 |
| `tracing.py` OTLP export | batten feature request BFR-04 | →B | — | Stage 3-5 |
| `graders.py`, `workflow_evals.py` runner | Tether testing (suites stay Quoin's) | →T | — | prototype |

Quoin keeps the declarations these pieces carry: workflow profiles (FEAT-006), domain operations
(FEAT-007), schedules it declares (FEAT-015, ADR-011) and its SPA (FEAT-017).

## Why We Chose This

### Over batten adopting the praxis SDK wholesale
The SDK names praxis concepts and ships its own emitter; adopting it would put a second UMF path
and praxis-shaped packaging into batten.

### Over keeping the praxis SDK inside Quoin
It is the duplicate ADR-001 removes, and it keeps two jobs queues, two frame protocols and two
packaging paths in one deployment.

## Consequences

**Good**: one platform per concern; praxis designs that are better (frames, wheel inspector,
worker broker, leased jobs) become batten's.

**Trade-offs**: most rows are Stage 4 and depend on L-sized batten records. Interim rules keep
praxis code running beside batten for a long time, under the rule "never two owners for one
table, queue or operation".

**Drift signals to watch**: a new Quoin feature built on the praxis SDK; a table migrated by both
the emitter and `umf_postgres`; an operation with two handlers.

## Open questions

Owner decisions, plan C:
- C.8: answered by batten PR 78: the agent declaration and its workflow states are batten
  CONTRACT-033 (Proposed), separate from UMF record workflows.
- C.9: does runtime code admission (batten feature request BFR-09) survive; is the ledger its approval record?
- C.10: does the UMF emitter move upstream, and who owns the lift?
- C.11: frame envelope: rename and keep praxis's version 1, or start a new version?
- C.12: is no batten record (not requested) a realtime sibling or a log mode of messaging channels?

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.3, A.4, C.8-C.12.
- praxis-harness origin/main 9ac842eb, `packages/praxis-plugins-sdk/`, `praxis/postgres_jobs.py`,
  `praxis/graders.py`, `praxis/workflow_evals.py`, `praxis/tracing.py`.
