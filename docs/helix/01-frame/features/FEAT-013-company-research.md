---
ddx:
  id: FEAT-013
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

# FEAT-013: Company research workflow

**Status**: Draft; being built on the local host (see the implementation plan's progress table)
**Feature ID**: FEAT-013
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Company research
**Covered PRD Requirements**: FR-72–76
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

`company-research` turns "research this company" into a sourced brief. The person names a
company; the workflow proposes who it means and the person confirms the subject and any terms
to keep out of searches. Only then are web tools offered. Research covers fixed tracks, every
page used is archived as a source, the draft quotes archived sources only, and a deterministic
check verifies every quotation before the brief is rendered. It is the reference workflow for
state-gated tools.

It follows the shape of an existing outside-in company research pipeline: parallel research
tracks, local archiving of cited pages, synthesis that quotes only archived text, deterministic
citation checks, and two renderings of the result (internal and shareable).

## Ideal Future State

An analyst types "research Example Industries before Thursday's meeting". The workflow proposes
Example Industries Inc. with its website and type (public, private or nonprofit); the analyst
confirms it and withholds the name of the analyst's own client. Research runs over five tracks,
archives 30 pages and public filings, and drafts a brief in which every statement cites an
archived source. Two quotations fail the check and are rewritten. The analyst downloads the
internal brief and a shareable version without internal notes.

## Problem Statement

- **Current situation**: praxis has a stateful public-web research workflow with a harness-held
  research record, person-approved calls and a PDF document.
- **Pain points**: The record, approvals and states are praxis harness code, and the workflow is
  tied to one industry's use.
- **Desired outcome**: A general company-research workflow declared as a batten agent workflow
  (CONTRACT-033) with Quoin facts, prompts and tools.

## State table

Agent tools (CONTRACT-032 operation tools): `propose_subject`, `read_attachment`, `web_search`,
`fetch_page`, `site_map`, `public_filings`, `read_source`, `save_brief_draft`,
`verify_citations`, `render_brief`.

| State | `when` | Tools | Prompt section |
|---|---|---|---|
| `scope` | — | `propose_subject`, `read_attachment` | Work out which company is meant (name, website, type, identifiers); record a proposed subject and ask the person to confirm it and to list withheld terms. No external lookups. |
| `collect` | `subject_confirmed` | `web_search`, `fetch_page`, `site_map`, `public_filings`, `read_source` | Research the tracks: business model; financials; leadership and recent events; competitors and suppliers; technology footprint and hiring. Archive every page you rely on with `fetch_page`. |
| `synthesize` | `subject_confirmed`, `sources_archived` | `read_source`, `save_brief_draft` | Draft the brief from archived sources only. Every statement cites a source id and a verbatim excerpt from that source. Mark inferences as hypotheses. |
| `review` | `subject_confirmed`, `sources_archived`, `draft_saved` | `read_source`, `save_brief_draft`, `verify_citations`, `render_brief` | Run the citation check, fix or drop failing statements, then render the internal and shareable versions. |

Facts (registered by Quoin, computed from application records; the model cannot set them):
- `subject_confirmed`: the session's research subject record is confirmed by the person through
  a UI operation that is not a model tool.
- `sources_archived`: the subject has at least the configured minimum of archived sources.
- `draft_saved`: a brief draft artifact (FEAT-009) exists for the subject.

If the person reopens the subject, `subject_confirmed` turns false and the session returns to
`scope`; web tools disappear and a call to one is stopped as RES-01 says.

## Traceability

- praxis-harness origin/main 9ac842eb: the party-research workflow, which confirms subjects found
  in documents and only then researches each on the public web into a sourced profile (CAP-102),
  and its PDF document (CAP-103); praxis FEAT-008, ADR-059 to ADR-063.
- Owner requirements: OR-1 (parity of the confirm-then-research pattern), OR-7 (general business
  workflows on batten CONTRACT-033 states).

## Ownership

- **batten mechanism**: state enforcement (CONTRACT-033); operations as tools (CONTRACT-032);
  egress for web and filings lookups; object storage for archived sources.
- **Tether mechanism**: engine, approvals, provider hooks.
- **Quoin policy and content**: the research subject and source records, the facts, the
  tracks and prompts, the withheld-term check (in each web operation, on its validated arguments, before egress), the
  citation check and the brief layout.

## Requirements

- **RES-01**: Web tools (`web_search`, `fetch_page`, `site_map`, `public_filings`) must be
  offered only after the person confirms the subject. A call before that invokes nothing and
  sends nothing, whichever way it arrives. (FR-72) There are three gates:
  - *Validation of the model's answer.* An answer that names a tool its request did not offer is
    rejected whole by Tether: the turn ends `model_unavailable`, reason `invalid_response`.
  - *Dispatch.* Batten computes the state again before each call. When the subject is reopened
    after the tools were offered, the call is refused `state_tool_not_offered` and the turn goes
    on.
  - *The operation.* A caller that is not the agent, such as the page, meets neither gate. Each
    web operation reads the subject's record and refuses `subject_not_confirmed`.
- **RES-02**: No outgoing query or fetched URL may contain a withheld term. Each web operation
  (`web_search`, `fetch_page`, `site_map`, `public_filings`) checks its arguments after CONTRACT-032
  schema validation and before any egress call, against the subject's withheld terms read from
  the record, and refuses with the typed outcome `withheld_term`; no request leaves the host.
  The check is in the operation, not in the CONTRACT-033 `authorize` hook. The hook does see the
  validated arguments, but only of an agent's call; the operation is the last step before egress
  for every caller. The hook has one task here: it refuses a call that names a subject other than
  the session's, whose withheld terms could differ. (FR-73)
- **RES-03**: Every statement in the brief must cite an archived source and a verbatim excerpt
  that `verify_citations` finds in that source. (FR-74)
- **RES-04**: Drafting must happen in a state that offers no web tools, so the draft can quote
  only archived sources. (FR-75)
- **RES-05**: The workflow must render one brief in two versions, internal and shareable
  (internal notes removed), and show for each research track whether evidence was found.
  (FR-76)

### Non-Functional Requirements

- **Security**: The state check runs at dispatch (`before_call`), the subject check at dispatch
  (`authorize`), and the confirmation and withheld-term checks in the operation before egress;
  none relies on the prompt.
- **Audit**: Each state change and refusal is audited without query or page text (FEAT-004).

## User Stories

None yet.

## Acceptance Criteria

- In `scope`, a model answer that calls `web_search` ends the turn `invalid_response`, and nothing
  is invoked.
- When the subject is reopened between the model's request and its `web_search` call, the call is
  refused `state_tool_not_offered` and no egress happens.
- A `web_search` sent to the operation directly, before confirmation, is refused
  `subject_not_confirmed` and no egress happens.
- After confirmation, the next step offers the web tools and the prompt section changes.
- A `web_search` whose validated query contains a withheld term, and a `fetch_page` whose URL
  contains one, are refused `withheld_term`, and the egress double records no request.
- A draft statement whose excerpt is not in its source fails `verify_citations`.
- Reopening the subject returns the session to `scope`.

## Edge Cases and Error Handling

- **Ambiguous company name**: `scope` proposes candidates; nothing proceeds until one is confirmed.
- **Source blocked or paywalled**: recorded as not archived; the track shows the gap.

## Constraints and Assumptions

- Fixtures use fabricated companies and recorded pages only; CI makes no live web calls.

## Dependencies

- **Other features**: FEAT-007, FEAT-009, FEAT-011, FEAT-012, FEAT-016.
- **batten**: CONTRACT-032, CONTRACT-033 (Proposed); egress.

## Out of Scope

- Paid people-search or credit-data providers; scoring frameworks specific to one consultancy.

## As Built

Choices made on the local prototype, smaller than the text above or not stated there:

- **Archived pages are records, not stored objects.** The citation check and the row rules need the
  text where the person's access is decided. At most 20,000 characters of a page are kept. A page
  is archived once per subject and never changes.
- **A session works on its own subject only.** Every tool call names the subject, and batten's
  `authorize` hook refuses one that is not the session's. Otherwise the model could name another of
  the person's subjects, whose withheld terms differ.
- **Withheld terms are matched broadly.** Case, accents, punctuation and spacing are ignored. The
  text is read as written and after each layer of percent-encoding and punycode, and a term in any
  reading counts. A short term also matches inside a longer word. Other spellings, translations
  and look-alike letters are not recognised. A term that names the subject itself
  is refused when the person confirms. The terms are given on the page and are never sent to the
  model; the research provider sees only queries and addresses that passed the check.
- **Pages are read through one research provider**, because batten's egress reaches only hosts an
  operator approved by name.
- **Drafting starts at five archived pages**, enough for one a track, and web tools end then. A
  company with fewer readable pages stays in `collect`, and the person is told so.
- **A draft is a record, not an artifact** (FEAT-009 is not built). Saving again adds a draft and the
  newest counts.
- **An excerpt must match word for word**, apart from line breaks, spacing and invisible format
  characters, and be at least 20 characters. It may not cut a word or a number at either end:
  "profitable" is not a quotation of "unprofitable" or "non-profitable", nor "5%" of "- 5%",
  nor "200" of "1 200". Whole words do not stop an excerpt that starts after "not" or "minus", or
  that ends before "million". In a
  script that writes no spaces between words, an excerpt therefore has to run from one punctuation
  mark to another. `render_brief` runs the check itself and refuses `citations_not_verified`. The
  topic watch (FEAT-014) checks its evidence with the same code.
- **A checked quotation has a line of its own** under its statement, with the number of its source.
  A statement is one line of escaped text, so it cannot imitate one, and the brief says that
  statements were not checked.
- **All text in the brief that Quoin did not write is escaped**: the company's name, statements,
  excerpts, titles and addresses. A Markdown reader shows it as it was written, so a comment or a
  tag in a page cannot hide a word. Characters that change the reading direction are left out. The
  page shows the brief as plain text without the escapes; the download has them.
- **Both versions are rendered from the draft as Markdown when asked for**, not stored. The shareable
  one leaves out internal statements and the sources only those cite. Where a track has only
  internal statements it says that evidence was found and is not for sharing.
- The check proves that a quotation is in its source. It does not prove that the statement follows
  from the quotation; a person still reads the brief.
- `read_attachment` is not built.

## Open Questions

- Which search providers does the first release support? They are operations over batten egress,
  because MCP is deferred (FEAT-008).
