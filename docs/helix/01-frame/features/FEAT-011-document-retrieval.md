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
firm-corpus documents by keyword and meaning, always within the session's owner and
matter. Extraction, chunking, embedding and search are batten mechanism; the firm
corpus pipeline and retention are Quoin's.

## Ideal Future State

A fee-earner attaches a fabricated complaint; the assistant searches it and cites a
passage. A precedent search returns firm documents from the same matter team's corpus
with citations that open the PDF at the page. A file from one matter never reaches a
model under another.

## Problem Statement

- **Current situation**: praxis has a docproc pipeline, chunk tables, pgvector and
  Vector Search paths, and reads chunks and volumes as the app with its own scope
  checks.
- **Pain points**: App-identity reads conflict with batten CONTRACT-017; retrieval
  mechanism is not shared.
- **Desired outcome**: batten document retrieval over app-owned stores; firm corpus as
  Quoin content.

## Traceability

- praxis FEAT-001 (Attachments area); praxis ADR-016 (uploads are volume files),
  ADR-064 (corpus pipeline), ADR-065 (corpus readable only by the matter team).
- praxis sources: `plugins/docproc/`, `plugins/precedent-search/`, `asset_files.py`
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: extract, chunk, embed, keyword and semantic search with an
  `organisation` flag (batten CONTRACT-042, Proposed); Volumes adapter (batten
  CONTRACT-006); upload tokens (batten CONTRACT-043, Proposed).
- **Tether mechanism**: none.
- **Quoin policy and content**: firm corpus pipeline (Delta plus Vector Search),
  matter binding of attachments, retention and legal hold.

## Requirements

- **DOC-01**: Attachments must bind to the session's matter at first model use and
  never be sent under another; unreadable files must be reported. (FR-61)
- **DOC-02**: Search tools must return only chunks held by the session, owner and
  matter. (FR-62)
- **DOC-03**: Firm-corpus documents must be retrievable only within an entitled matter.
  (FR-63)
- **DOC-04**: Precedent search must return citations to source documents and pages.
  (FR-64)
- **DOC-05**: Matter close, retention and legal hold must apply to Quoin-held content.
  (FR-65)

### Non-Functional Requirements

- **Security**: Retrieval enforces entitlement in storage, not only in tool code.

## User Stories

None yet.

## Acceptance Criteria

- A search on a walled matter's corpus returns nothing and records a denial.
- An attachment bound to matter A is refused as context in a session on matter B.

## Edge Cases and Error Handling

- **Scanned PDF with no text**: reported unreadable; no empty index entry.

## Constraints and Assumptions

- Out of the prototype (plan B.1).

## Dependencies

- **Other features**: FEAT-002, FEAT-007, FEAT-010, FEAT-015 (ingestion jobs).
- **External**: batten CONTRACT-042, CONTRACT-043 (Proposed); CONTRACT-006.

## Out of Scope

- OCR quality work; external legal-research databases.

## Open Questions

- Does document parsing, and later Delta plus Vector Search, become a batten
  Databricks provider or stay Quoin corpus code (plan C13)? Owner.
- Chunk store of record: Delta plus Vector Search or pgvector on Lakebase (gap
  analysis Q16)? Owner.
