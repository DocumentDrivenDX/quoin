---
ddx:
  id: ADR-010
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: FEAT-004
      kind: informed_by
    - id: FEAT-005
      kind: informed_by
    - id: ADR-003
      kind: informed_by
    - id: ADR-006
      kind: informed_by
    - id: ADR-009
      kind: informed_by
---

# ADR-010: The audit record is the batten host's append-only table; Quoin declares what a frame names

**Status**: Proposed, amended 2026-12-25 for the owner's acceptance. The amendment replaces the
earlier decision (the joined OpenTelemetry trace is the record) with what the deployment runs. The
table, its write path and the attributes are built in batten 0.1.0a5; the requirements marked
"before real client records" are not.

Depends on: batten CONTRACT-033 audit frames and batten's durable audit store (in the pinned release);
batten feature request BFR-04 only for the optional trace copy.

## Problem

OR-6 requires a complete audit record for every model and tool call. The earlier decision made the
exported trace, joined to the model gateway's records, the record, and rejected a table as "a second
record". The deployment does the opposite. Batten writes one row per frame to its own table
`batten_store.audit_events`, in the same call as the operation, and no OTLP export is configured.
Trace propagation, domain attributes and denial codes, which the earlier text said batten lacked, are
all built. The record the decision named does not exist; the one that exists was not the decision.

## Decision

1. **The record is the host's table.** The audit record of a Quoin deployment is the append-only
   table the batten host writes (`batten_store.audit_events`). The runtime role holds SELECT and
   INSERT only, and a trigger refuses UPDATE, DELETE and TRUNCATE, to the owner too. Quoin keeps no
   audit record of its own. An exported trace (BFR-04) is a copy for analysis that may be added later;
   it is never the record. The model gateway's own records can be joined when someone needs them:
   every model call already sends the gateway a `traceparent` and request tags with the session id,
   principal, turn id and model call id. The record does not depend on that join. On the local host
   without a shared database, frames go to the JSONL file; that is the prototype, not a deployment.
2. **A failed capture refuses the call.** This is the host's behaviour and is the policy. If the start
   row of an operation or a model call cannot be written, the call does not run. Two gaps remain, and
   the queries must show them rather than hide them:
   - When the end row fails after an operation ran, a change may be committed and the table holds only
     its start row. The call returns `uncertain`; the record shows a call with no recorded end.
   - The agent's own frames (turn, tool call, authorization, refusal, the agent's model-call count)
     are written in the background once Quoin declares attributes, as it does. A frame that cannot be
     written is logged and counted, and batten reports the count when the runtime closes; the call is
     not refused. The host's own frame of the same operation or model call is still written or refused
     as above.
3. **What a frame holds.** Who (the person's subject, or the application's name), which operation,
   when, the session for the agent's frames, the engagement and workflow with its version where the
   operation or the agent declares them (Quoin declares `engagement`, `workflow`, `workflow_version`),
   and every refusal with its reason. It holds no question, document text, prompt or answer. Two
   requirements must be met before real client records: a document read is recorded with its session
   and its engagement; the kind of persona is recorded.
4. **Who reads it, and how long it is kept.** For the first deployment, on fabricated data, nothing is
   deleted, and only the operator reads it, through the reviewed audit queries run as a job step. The
   run's output holds people's subjects and document ids, so the operator deletes the run once it is
   read. A retention period and any wider reading are decided before real client records.
5. **Completeness.** For the first deployment the operator runs the queries by hand. Before real
   client records, an automatic check compares, from the table alone, each session's agent frames with
   the host's frames of the same calls and lists every call with no recorded end. A comparison with the
   gateway's records follows when those can be read.

## Why We Chose This

### Over the exported trace as the record
It needs a collector and a readiness signal for the export, neither built, and it makes the record
depend on an export the host does not enforce: a lost export would lose the record. The table is
written in the same call and a failed write refuses the call.

### Over a record of Quoin's own
Execution is the host's. A second record kept by Quoin would duplicate batten's and could disagree
with it (ADR-003).

## Consequences

**Good**: the record exists today, the host enforces it, and it needs nothing beyond the pinned
release. The gateway half can be joined later without changing the record.

**Trade-offs**: the record lives in the application's database, so the platform's superuser and the
owner role (and the login that installed the stores, which may take that role) can drop the table or
its triggers; the runbook accepts this. The table grows without end until a retention period is
decided. The agent's frames are not enforced like the host's (decision 2).

**Drift signals to watch**: a model or tool call with no frame; a start row with no end row; a frame
with document text; a Quoin-side audit table or exporter; a count of lost agent frames above zero.

## Open questions

- Retention period and who besides the operator may read the record. Owner, before real client
  records.
- Must a lost agent frame refuse the call, as a lost host frame does? That would be a batten change.
  Owner, before real client records.
- Does the gateway keep the request tags it is sent? Not checked; it decides whether the gateway half
  of the completeness check can join by session id.

## Sources

- batten 0.1.0a5 as installed: `batten/postgres/audit.py` (table, insert, readiness probe),
  `batten/postgres/_migrate.py` (append-only triggers, SELECT and INSERT grant),
  `batten/hosting/local/_observations.py` (`capture`), `batten/runtime/__init__.py` (start and end
  rows), `batten/tether/_audit.py` (agent frames written in the background),
  `batten/tether/_model.py` and `tether/adapters/pydantic_ai/transport.py` (`traceparent` and request
  tags to the gateway).
- batten feature request BFR-04.
- praxis-harness origin/main 9ac842eb,
  `docs/helix/02-design/adr/ADR-002-audit-record-as-gateway-joined-trace.md` (the design this amends
  away from).
