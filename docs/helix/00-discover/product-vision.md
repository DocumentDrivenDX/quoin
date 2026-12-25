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

Quoin runs governed AI workflows for professional-services organizations: each analyst works with AI on
engagements they are entitled to, and the organization keeps an authorization decision and an
audit record for every model and tool call.

## Positioning

For professional-services organizations whose risk and security reviewers will not clear AI over client material without
exclusions and an organization-owned audit record, Quoin is a governed workflow
application built on the batten application SDK. Its workflows are engagement-scoped,
pluggable and audited. Organizations today use vendor chat tools that keep their own records
and enforce no exclusions, or a bespoke harness that also maintains its own platform.
Unlike either, Quoin takes identity, data, jobs, audit export and the agent loop from
shared, separately qualified platforms (batten and Tether) and keeps only domain policy
and content.

## Vision

An analyst's AI work happens inside a session tied to one engagement at most. The organization
can answer "who ran what, on which engagement, with which model and tools, and what was
refused" from a record it owns. A workflow author adds a workflow as a declaration and
an evaluation suite, without changing the host. The platform underneath is shared
with other applications, so fixes to identity, storage, jobs and the agent loop
arrive without Quoin rebuilding them.

**North Star**: Every model and tool call made through Quoin carries an authorization
decision and a complete audit record, while workflow authors ship workflows without
host changes.

### What Quoin is not

Quoin is the domain policy and content layer. Agent loops, host mechanism, identity
providers and storage engines belong to Tether and batten. Quoin holds no client data
in its repository; its fixtures are fabricated. The PRD lists the non-goals.

## User Experience

An analyst opens Quoin and types "summarise the open action items on engagement e-sandbox"
(fabricated). Quoin resolves the engagement from the request and confirms the analyst is on
its team and not excluded from it. The `engagement-qa` workflow moves from its `choose` state
to `answer`, which is the first point at which its document tools are offered. The answer
streams in: a row shows the `list_documents` tool running, then `read_document`, then text
citing the document ids. The analyst asks a follow-up in
a second browser tab; the tab follows the running turn instead of starting another.
A request to read a document on an excluded engagement returns a typed refusal, and nothing
from that engagement reaches the page. Later, the risk reviewer looks the session up by
engagement and sees each tool call, each refusal, the workflow version and the model
alias, and no document text.

The same analyst then asks Quoin to research a company before a meeting. The
`company-research` workflow proposes the company it thinks is meant; web search is offered
only after the analyst confirms it. The brief that comes back cites an archived source for
every statement, and a shareable version leaves out the internal notes.

## Target Market

| Attribute | Description |
|-----------|-------------|
| Who | Professional-services organizations that run Databricks as their governed data platform and keep exclusions across engagement teams. |
| Pain | AI use over engagement material waits months in risk and security review because current tools record no engagement and enforce no exclusion. |
| Current Solution | Vendor chat tools with their own records, or a bespoke harness that maintains its own plugin platform, jobs, identity and audit code. |
| Why They Switch | A shared platform carries the host mechanism, so the organization's work concentrates on policy, workflows and evaluations it can show reviewers. |

### Personas

| Persona | Role | Wants from Quoin |
|---------|------|------------------|
| Analyst | Consultant, analyst or other professional doing engagement work | Ask in plain language; get cited answers on entitled engagements; never see excluded material. |
| Engagement lead | Manager responsible for an engagement team | Trust that only the team uses AI on the engagement and that the work is reviewable. |
| Workflow author | Engineer or technical specialist building workflows | Declare a workflow, run its evals locally and publish it without host changes. |
| Platform operator | Organization administrator for the deployment | Admit people, map identities to personas, set tool policy, deploy reviewed plug-in releases, watch readiness. |
| Risk reviewer | Risk, compliance or information-security reviewer | Query the audit record by session, person, engagement and refusal. |
| Access administrator | Staff who set up engagements, teams and exclusions | Maintain engagement teams and exclusions that Quoin enforces at the next call. |

## Key Value Propositions

| Value Proposition | Customer Benefit |
|-------------------|------------------|
| Engagement entitlement on every call, deny by default | Reviewers can clear workflows against a demonstrable exclusion, not a promise. |
| Audit record joined across app, gateway and tools | Reviewers answer usage questions from one organization-owned record. |
| Workflows as declarations with eval suites | New workflows reach analysts without host releases and with evidence attached. |
| Platform shared with other apps | The organization stops paying to maintain identity, jobs, storage and agent-loop code alone. |
| Open-source, fabricated fixtures | Organizations and vendors can inspect and extend Quoin without touching client data. |

## Success Definition

These strategic goals guide learning and priorities; they imply no delivery gate.

| Metric | Target |
|--------|--------|
| Audit completeness | Hypothesis: 100% of sessions pass the completeness check over the audit record. |
| Praxis parity | Every praxis capability carried, retired into batten or Tether, or dropped with a reason (parity matrix SD-001). |
| Quoin-owned mechanism | Count of host mechanisms Quoin implements that batten or Tether provide; trend to zero. |
| Workflow lead time | Observe time from a workflow declaration to its eval suite passing in CI. |

## Why Now

On 2026-12-14 two facts changed the cost of a rebuild. Tether 0.3.2, a qualified
library that descends from praxis's loop design, already has a streaming tool-calling
engine, approvals and a leased PostgreSQL journal. batten qualifies identity, stores,
ledger and operations against PostgreSQL 18. Meanwhile praxis built a second
application platform that overlaps batten item for item. Each month of divergence adds
code to migrate later. Separating domain policy from mechanism now lets the next
workflows land on the shared platform.
