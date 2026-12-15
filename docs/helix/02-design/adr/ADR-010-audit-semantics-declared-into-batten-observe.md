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

# ADR-010: Audit semantics are Quoin's, declared into batten audit slots; the joined OTel trace is the record

**Status**: Proposed. Design only; nothing is built.

Depends on: batten feature request BFR-04 (audit export and attribute slots) on top of CONTRACT-033 audit frames, the CONTRACT-024 amendment, BFR-05.

## Problem

OR-6 requires a complete audit record for every model and tool call. praxis records audit as
OTel span events exported to the gateway collector and joined to AI Gateway traces by
`traceparent` (praxis ADR-002, ADR-012; praxis-harness origin/main 9ac842eb, `praxis/audit.py`,
`praxis/tracing.py`). batten captures audit to local JSONL on App disk, with no exporter, no
trace propagation, no domain attributes, and denials without their code.

## Decision

1. **The record** is the OTel trace, exported over OTLP by batten (BFR-04) and joined by
   W3C `traceparent` with the model gateway's trace. Interactive model calls run as the person in
   production (the batten CONTRACT-024 amendment), so the gateway attributes them to the person.
   Scheduled work runs as the application's batch identity (ADR-011); its frames carry the run id
   and the record's owner as attributes.
2. **Quoin declares** its attributes into BFR-04 slots (emitted as `app.<id>`): at least
   `engagement`, `workflow`, `workflow_version` and `persona_kind`, and its event kinds. batten chooses
   what is required; Quoin chooses which domain facts are recorded.
3. **Every denial** is captured with its code (host or Quoin reason, ADR-006).
4. **No content in audit**: no document text, prompt text or model output in frames or
   attributes.
5. **Prototype**: attributes and denials go to local JSONL; OTLP export is Stage 3.

## Why We Chose This

### Over an audit table in the application schema
praxis's design and its KPI rest on the gateway-joined trace; a table would be a second record
and miss the gateway half.

### Over Quoin's own exporter
OTLP export, propagation and denial capture are mechanism any Databricks app needs (a
time-tracker's App disk is not durable either).

## Consequences

**Good**: one record that spans Quoin, batten and the gateway; batten never names an engagement.

**Trade-offs**: the record lives in the operator's collector; retention and query are outside
Quoin and batten. Attribute values are capped (default 64 characters, ceiling 256).

**Drift signals to watch**: a model or tool call with no frame; a frame with document text; a
Quoin-side OTLP exporter.

## Open questions

- Where does the record land on Databricks: the AI Gateway collector, a UC table, or both
  (gap analysis question 12)?
- Retention period and who may read the record.

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): A.2 table 2, A.6, B.2 M3.
- batten feature request BFR-04.
- praxis-harness origin/main 9ac842eb,
  `docs/helix/02-design/adr/ADR-002-audit-record-as-gateway-joined-trace.md`,
  `docs/helix/02-design/adr/ADR-012-user-scoped-calls-run-on-behalf-of-the-user.md`.
