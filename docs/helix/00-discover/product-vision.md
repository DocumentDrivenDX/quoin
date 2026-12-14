---
ddx:
  id: quoin.product-vision
  type: product-vision
  activity: discover
  authoring:
    home: repo
  links:
    - id: TA-001
      kind: informed_by
---

# Quoin product vision

**Status**: Draft

## Mission Statement

Quoin runs governed AI workflows for law firms: each fee-earner works with AI on
matters they are entitled to, and the firm keeps an authorization decision and an
audit record for every model and tool call.

## Positioning

For law firms whose general counsel will not clear AI over client material without
ethical walls and a firm-owned audit record, Quoin is a governed workflow
application built on the batten application SDK. Its workflows are matter-scoped,
pluggable and audited. Firms today use vendor chat tools that keep their own records
and enforce no walls, or a bespoke harness that also maintains its own platform.
Unlike either, Quoin takes identity, data, jobs, audit export and the agent loop from
shared, separately qualified platforms (batten and Tether) and keeps only legal policy
and content.

## Vision

A fee-earner's AI work happens inside a session tied to one matter at most. The firm
can answer "who ran what, on which matter, with which model and tools, and what was
refused" from a record it owns. A legal engineer adds a workflow as a declaration and
an evaluation suite, without changing the host. The platform underneath is shared
with non-legal applications, so fixes to identity, storage, jobs and the agent loop
arrive without Quoin rebuilding them.

**North Star**: Every model and tool call made through Quoin carries an authorization
decision and a complete audit record, while legal engineers ship workflows without
host changes.

### What Quoin is not

Quoin is the legal policy and content layer. Agent loops, host mechanism, identity
providers and storage engines belong to Tether and batten. Quoin holds no client data
in its repository; its fixtures are fabricated. The PRD lists the non-goals.

## User Experience

An associate opens Quoin and types "summarise the open bills on matter m-sandbox"
(fabricated). Quoin resolves the matter from the request and confirms the associate is on
its team and not behind a wall. It routes the request to the matter-query workflow.
The answer streams in: a row shows the `list_documents` tool running, then
`read_document`, then text citing the document ids. The associate asks a follow-up in
a second browser tab; the tab follows the running turn instead of starting another.
A request to read a document on a walled matter returns a typed refusal, and nothing
from that matter reaches the page. Later, the risk reviewer looks the session up by
matter and sees each tool call, each refusal, the workflow version and the model
alias, and no document text.

## Target Market

| Attribute | Description |
|-----------|-------------|
| Who | Law firms that run Databricks as their governed data platform and keep ethical walls across matter teams. |
| Pain | AI use over matter material waits months in general-counsel and security review because current tools record no matter and enforce no wall. |
| Current Solution | Vendor chat tools with their own records, or a bespoke harness that maintains its own plugin platform, jobs, identity and audit code. |
| Why They Switch | A shared platform carries the host mechanism, so the firm's work concentrates on policy, workflows and evaluations it can show reviewers. |

### Personas

| Persona | Role | Wants from Quoin |
|---------|------|------------------|
| Fee-earner | Associate or attorney doing matter work | Ask in plain language; get cited answers on entitled matters; never see walled material. |
| Matter lead | Supervising partner responsible for a matter team | Trust that only the team uses AI on the matter and that the work is reviewable. |
| Workflow author | Legal engineer building workflows | Declare a workflow, run its evals locally and publish it without host changes. |
| Platform operator | Firm administrator for the deployment | Admit people, map identities to personas, set tool policy, approve plug-ins, watch readiness. |
| Risk reviewer | Risk, compliance or general-counsel reviewer | Query the audit record by session, person, matter and refusal. |
| Intake analyst | Conflicts and new-business intake staff | Maintain matter teams and walls that Quoin enforces at the next call. |

## Key Value Propositions

| Value Proposition | Customer Benefit |
|-------------------|------------------|
| Matter entitlement on every call, deny by default | General counsel can clear workflows against a demonstrable wall, not a promise. |
| Audit record joined across app, gateway and tools | Reviewers answer usage questions from one firm-owned record. |
| Workflows as declarations with eval suites | New workflows reach fee-earners without host releases and with evidence attached. |
| Platform shared with non-legal apps | The firm stops paying to maintain identity, jobs, storage and agent-loop code alone. |
| Open-source, fabricated fixtures | Firms and vendors can inspect and extend Quoin without touching client data. |

## Success Definition

These strategic goals guide learning and priorities; they imply no delivery gate.

| Metric | Target |
|--------|--------|
| Audit completeness | Hypothesis: 100% of sessions pass the completeness check over the joined trace. |
| Praxis parity | Every praxis capability carried, retired into batten or Tether, or dropped with a reason (parity matrix SD-001). |
| Quoin-owned mechanism | Count of host mechanisms Quoin implements that batten or Tether provide; trend to zero. |
| Workflow lead time | Observe time from a workflow declaration to its eval suite passing in CI. |

## Why Now

On 2026-12-14 two facts changed the cost of a rebuild. Tether 0.3.2, a qualified
library that descends from praxis's loop design, already has a streaming tool-calling
engine, approvals and a leased PostgreSQL journal. batten qualifies identity, stores,
ledger and operations against PostgreSQL 18. Meanwhile praxis built a second
application platform that overlaps batten item for item. Each month of divergence adds
code to migrate later. Separating legal policy from mechanism now lets the next
workflows land on the shared platform.
