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

**Status**: Accepted as amended, by the owner, 2026-12-25. The amendment replaces the
earlier decision (the joined OpenTelemetry trace is the record) with what the deployment runs. The
table, its write path and the attributes are built in batten 0.1.0a7; the requirements marked
"before real client records" are not.

Depends on: batten CONTRACT-033 audit frames and batten's durable audit store (in the pinned release);
batten feature request BFR-04 only for the optional trace copy.

## Problem

OR-6 requires a complete audit record for every model and tool call. The earlier decision made the
exported trace, joined to the model gateway's records, the record, and rejected a table as "a second
record". The deployment does the opposite. Batten writes its frames to its own table
`batten_store.audit_events`: one row per host frame in the same call as the operation, and the
agent's entries as decision 2 says. No OTLP export is configured. Trace propagation, domain
attributes and denial codes, which the earlier text said batten lacked, are all built. The record the decision named does not exist; the one that exists was not the decision.

## Decision

1. **The record is the host's table.** The audit record of a Quoin deployment is the append-only
   table the batten host writes (`batten_store.audit_events`). The runtime role holds SELECT and
   INSERT only, and a trigger refuses UPDATE, DELETE and TRUNCATE, to the owner too. Quoin keeps no
   audit record of its own. An exported trace (BFR-04) is a copy for analysis that may be added later;
   it is never the record. Every model call already sends the gateway a `traceparent` and request
   tags with the session id, principal, turn id and model call id, so the gateway's own records may
   be joined when someone needs them, if the gateway keeps those tags (open question). The record
   does not depend on that join. On the local host without a shared database, frames go to the
   JSONL file; that is the prototype, not a deployment.
2. **A failed capture of a host row refuses the call.** This is the host's behaviour and is the
   policy. If the start row of an operation or a model call cannot be written, the call does not run.
   When the end row fails after an operation ran, a change may be committed and the table holds only
   its start row; the call returns `uncertain`, and the queries must show it as a call with no
   recorded end. The agent's own entries are of two kinds:
   - **Written in the call, and a failed write fails it:** the provider's refusals (not entitled,
     outside scope, not admitted to the workflow, state unavailable), `agent:state` and
     `session_started`.
   - **Written in the background, and can be lost:** turn, tool call, the model-call count,
     authorization decisions, approvals, `session_closed`, and the gate's "not admitted" refusal.
     Tether hands each of these but the gate's refusal to batten through a queue that drops it when
     the queue is full, the record is too large, or the queue has closed. Batten's own queue, used for
     all of them because Quoin declares attributes, logs a failed write and goes on. The call is not
     refused.

   A loss shows only in the App's log. Batten's `agent frame not recorded: <error>` appears when a
   write fails. Tether's `audit_records_undelivered count=<n>` and batten's `agent audit records were
   lost: <counts>` are written only when the App closes cleanly; a record Tether's queue dropped
   because it was full or too large is counted only in the second. So such a drop shows only when the
   App stops, and not at all if it does not close cleanly. It does not show in readiness, in the
   table or in any metric. Whether that is acceptable before real client records is the open question
   below.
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
5. **Completeness.** For the first deployment the operator runs the queries by hand. The question
   `completeness` is the table-only check: it exits 1 on a lead and 2 when it could not look at the whole table, so a
   scheduled run of it fails visibly; running it on a schedule waits for scheduled work on a workspace. It cannot
   compare by session, since the host's rows carry no session; it pairs model calls by id and compares tool calls
   by person and day. Before real
   client records, an automatic check compares, from the table alone, each session's agent frames with
   the host's frames of the same calls and lists every call with no recorded end. A comparison with the
   gateway's records follows when those can be read.

## Why We Chose This

### Over the exported trace as the record
It needs a collector and a readiness signal for the export, neither built, and it makes the record
depend on an export the host does not enforce: a lost export would lose the record. The table is
written in the same call, and a failed write of a host row refuses the call.

### Over a record of Quoin's own
Execution is the host's. A second record kept by Quoin would duplicate batten's and could disagree
with it (ADR-003).

## Consequences

**Good**: the record exists today, the host enforces it, and it needs nothing beyond the pinned
release. The gateway half can be joined later without changing the record.

**Trade-offs**: the record lives in the application's database, so the platform's superuser and the
owner role (and the login that installed the stores, which may take that role) can drop the table or
its triggers; the runbook accepts this. The table grows without end until a retention period is
decided. Some of the agent's entries are not enforced like the host's, and their loss shows only in
the App's log (decision 2).

**Drift signals to watch**: a model or tool call with no frame; a start row with no end row; a frame
with document text; a Quoin-side audit table or exporter; any of decision 2's loss lines in the App's
log.

## Open questions

- Retention period and who besides the operator may read the record. Owner, before real client
  records. What is settled: batten 0.1.0a7 has no retention command and its table refuses every delete, so
  any period needs a batten change as well as the owner's number; and its approvers and entitlements do not
  guard the table, so a wider reader is a database grant outside both products or a new batten route
  (`audit-queries.md`). Quoin's `retention` question shows what a candidate period would reach; it decides
  nothing.
- **No agent entry may be lost silently.** This is the requirement to meet before real client
  records; how is the owner's then. Recommended: as strict as the host's own rows (the turn stops when
  an entry cannot be written), because one rule for the whole record is the simplest to state to a
  client's auditor. Named, not chosen: the record itself marks what was lost; readiness shows the
  count. Each is a change in batten and Tether with a design of its own. Until then, for the first
  deployment on fabricated data, the operator reads the App's log for decision 2's loss lines: a
  failed batten write is there when it happens, but a record Tether's queue dropped is there only
  after the App stops, so the check is complete only after a clean stop of the App; and the hand-run queries (and later the table-only completeness check) compare tool
  calls with the host's operation rows, the model-call count with the model streams, and turn starts
  with turn ends. That comparison cannot find a lost entry with no host counterpart: a lost "not
  admitted" refusal, an approval, an authorization decision, or a tool call Tether refused before it
  reached the host.
- Does the gateway keep the request tags it is sent? Not checked; it decides whether the gateway half
  of the completeness check can join by session id.

## Sources

- batten 0.1.0a7 as installed: `batten/postgres/audit.py` (table, insert, readiness probe),
  `batten/postgres/_migrate.py` (append-only triggers, SELECT and INSERT grant),
  `batten/hosting/local/_observations.py` (`capture`), `batten/runtime/__init__.py` (start and end
  rows), `batten/tether/_audit.py` (agent entries written in the background),
  `batten/tether/_provider.py` and `_runtime.py` (entries written in the call),
  `tether/engine/observers/delivery.py` (Tether's queue and what it drops),
  `batten/tether/_model.py` and `tether/adapters/pydantic_ai/transport.py` (`traceparent` and request
  tags to the gateway).
- batten feature request BFR-04.
- praxis-harness origin/main 9ac842eb,
  `docs/helix/02-design/adr/ADR-002-audit-record-as-gateway-joined-trace.md` (the design this amends
  away from).
