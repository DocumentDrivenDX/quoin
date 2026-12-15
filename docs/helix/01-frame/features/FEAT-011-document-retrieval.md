---
ddx:
  id: FEAT-011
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

# FEAT-011: Document corpus and retrieval

**Status**: Draft
**Feature ID**: FEAT-011
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Document corpus and retrieval
**Covered PRD Requirements**: FR-61–65
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Quoin lets people attach files to a message and lets workflows search attached and
organization-corpus documents by keyword and meaning, always within the session's owner and
engagement. Extraction, chunking, embedding and search are batten mechanism; the organization
corpus pipeline and retention are Quoin's.

## Ideal Future State

An analyst attaches a fabricated contract; the assistant searches it and cites a
passage. A corpus search returns organization documents from the same engagement team's corpus
with citations that open the PDF at the page. A file from one engagement never reaches a
model under another.

## Problem Statement

- **Current situation**: praxis has a docproc pipeline, chunk tables, pgvector and
  Vector Search paths, and reads chunks and volumes as the app with its own scope
  checks.
- **Pain points**: App-identity reads conflict with batten CONTRACT-017; retrieval
  mechanism is not shared.
- **Desired outcome**: batten document retrieval over app-owned stores; organization corpus as
  Quoin content.

## Traceability

- praxis FEAT-001 (Attachments area); praxis ADR-016 (uploads are volume files),
  ADR-064 (corpus pipeline), ADR-065 (corpus readable only by the engagement team).
- praxis sources: `plugins/docproc/`, praxis's prior-work search plug-in, `asset_files.py`
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: extract, chunk, embed, keyword and semantic search with an
  `organisation` flag (batten feature request BFR-07); Volumes adapter (batten
  CONTRACT-006); upload tokens (batten feature request BFR-08).
- **Tether mechanism**: none.
- **Quoin policy and content**: organization corpus pipeline (Delta plus Vector Search),
  engagement binding of attachments, retention and hold.

## Requirements

- **DOC-01**: Attachments must bind to the session's engagement at first model use and
  never be sent under another; unreadable files must be reported. (FR-61)
- **DOC-02**: Search tools must return only chunks held by the session, owner and
  engagement. (FR-62)
- **DOC-03**: Organization-corpus documents must be retrievable only within an entitled engagement.
  (FR-63)
- **DOC-04**: Corpus search must return citations to source documents and pages.
  (FR-64)
- **DOC-05**: Engagement close, retention and hold must apply to Quoin-held content.
  (FR-65)

### Non-Functional Requirements

- **Security**: Retrieval enforces entitlement in storage, not only in tool code.

## User Stories

None yet.

## Acceptance Criteria

- A search on an excluded engagement's corpus returns nothing and records a denial.
- An attachment bound to engagement A is refused as context in a session on engagement B.

## Edge Cases and Error Handling

- **Scanned PDF with no text**: reported unreadable; no empty index entry.

## Constraints and Assumptions

- Out of the prototype (plan B.1).

## Dependencies

- **Other features**: FEAT-002, FEAT-007, FEAT-010, FEAT-015 (ingestion jobs).
- **External**: batten feature request BFR-07, BFR-08; CONTRACT-006.
- **Entitlements**: corpus and attachment search declare resource `engagement` with action
  `read`; results come only from documents in the caller's effective-read access record
  (ADR-006 decisions 2 and 5).

## Out of Scope

- OCR quality work; external research databases.

## Open Questions

- Does document parsing, and later Delta plus Vector Search, become a batten
  Databricks provider or stay Quoin corpus code (plan C13)? Owner.
- Chunk store of record: Delta plus Vector Search or pgvector on Lakebase (gap
  analysis Q16)? Owner.
