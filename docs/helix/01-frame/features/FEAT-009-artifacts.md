---
ddx:
  id: FEAT-009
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

# FEAT-009: Artifacts

**Status**: Draft
**Feature ID**: FEAT-009
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Artifacts
**Covered PRD Requirements**: FR-51–54
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

An artifact is a document the model writes for the person to read, keep and revise,
shown in a pane beside the transcript. Quoin holds its text and versions, scopes it
to the session and engagement, and renders it so nothing the model wrote can make the
browser reach an address the model chose.

## Ideal Future State

An analyst asks for a first-draft memo on a fabricated engagement. A pane opens with
version 1. They ask for a shorter second section and see version 2, with version 1
one click away. A link in the memo shows its address and asks before opening.

## Problem Statement

- **Current situation**: praxis holds artifacts in its own tables and renders them in
  its SPA.
- **Pain points**: State and renderer are praxis-specific; downloads use praxis routes.
- **Desired outcome**: Artifacts as Quoin UMF records with batten file delivery.

## Traceability

- praxis FEAT-007 Artifacts (FR-33–35 there); praxis ADR-051 (artifact store), ADR-052
  (hardened renderer).
- praxis modules: `artifacts.py`, `artifact_tools.py`, `artifact_routes.py`
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1.

## Ownership

- **batten mechanism**: single-use downloads (batten feature request BFR-08); UMF
  record storage.
- **Tether mechanism**: none beyond tool calls.
- **Quoin policy and content**: artifact records (ADR-008), artifact tools, renderer
  and its sanitisation rules.

## Requirements

- **ART-01**: The model must be able to create an artifact and revise it into a new
  version through gated tools. (FR-51)
- **ART-02**: Artifacts must be readable only within their session by its owner and
  under its engagement. (FR-52)
- **ART-03**: Artifact text must not appear in the audit record. (FR-52)
- **ART-04**: Rendering must make no request to an address from model output; links
  must show their address and confirm. (FR-53)
- **ART-05**: All windows on a session must show the same artifact and versions.
  (FR-54)

### Non-Functional Requirements

- **Security**: Renderer passes a test corpus of hostile markup with zero outbound
  requests.

## User Stories

None yet.

## Acceptance Criteria

- Revising creates version 2; version 1 remains readable.
- Hostile markup (image, style, iframe with model-chosen URLs) triggers no request.
- A second person cannot read the artifact by id.

## Edge Cases and Error Handling

- **Revision during a running turn in another window**: serialised by the turn lock.

## Constraints and Assumptions

- PDF save is via print of the pane (praxis ADR-062), reused by FEAT-013.

## Dependencies

- **Other features**: FEAT-001, FEAT-002, FEAT-017.
- **External**: batten feature request BFR-08.
- **Entitlements**: creating or revising an artifact on an engagement declares resource
  `engagement` with action `write`; reading one declares action `read` (ADR-006 decision 2).

## Out of Scope

- Collaborative editing; export to document-management systems.

## Open Questions

- None beyond SD-001 parity confirmation.
