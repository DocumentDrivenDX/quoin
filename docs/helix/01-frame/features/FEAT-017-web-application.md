---
ddx:
  id: FEAT-017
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

# FEAT-017: Web application and frames

**Status**: Draft
**Feature ID**: FEAT-017
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Web application and frames
**Covered PRD Requirements**: FR-93–99
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

Quoin's web application is a single-page app: session list, turn view with streamed
text, tool rows and approval prompts, PDF viewer, admin screens, and plug-in screens
hosted in frames whose calls take the gated path.

The first UI is smaller (owner, 2026-12-14): authored pages on batten's approval-desk pattern,
using Tether's browser packages (`@tether/client`, `@tether/react`, `@tether/ui`). The
single-page app shell, SPA route helper and frames wait with BFR-10.

## Ideal Future State

An analyst deep-links to a session, watches a turn stream, approves a tool call,
and opens a cited PDF at its page. An operator edits identities and tool policy in
admin screens. A plug-in's screen runs in a frame; its confirmation dialogs are drawn
by the host.

## Problem Statement

- **Current situation**: praxis ships a React SPA, its own frame protocol and admin
  UI; batten's browser client and frame transport are designed only.
- **Pain points**: Two frame protocols would follow if both continued.
- **Desired outcome**: Quoin's SPA on batten's turn route and browser client, with
  praxis's frame protocol moved into batten.

## Traceability

- praxis CONTRACT-033 (in-shell app spec, frames); praxis FEAT-001 (Organize, Windows,
  Fold, Share areas); praxis ADR-052 (rendering).
- praxis sources: `frontend/` SPA, `frontend/src/pdf/` viewer, admin identities route
  (praxis-harness origin/main 9ac842eb).
- Owner requirements: OR-1, OR-3.

## Ownership

- **batten mechanism**: agent session routes (batten CONTRACT-033, Proposed); SPA route helper and
  frame transport (BFR-10, deferred); file bodies (batten feature request BFR-08), browser OTLP relay.
- **Tether mechanism**: follow and replay behind the session routes; browser client and
  components.
- **Quoin policy and content**: the SPA, its CSP, the PDF viewer, admin screens,
  domain screens.

## Requirements

- **WEB-01**: Sessions must have deep links; the session list must be one action away
  on every screen. (FR-93)
- **WEB-02**: The turn view must show streamed text, tool rows before text, and
  approval prompts. (FR-94)
- **WEB-03** (deferred, BFR-10): Frame-hosted screens' calls must take the gated path; confirmations must
  be drawn by the host. (FR-95)
- **WEB-04**: A cited PDF must open at the cited page. (FR-96)
- **WEB-05**: Admin screens must cover identities and tool policy. (FR-97)
- **WEB-06**: Core flows must meet WCAG 2.1 AA. (FR-98)
- **WEB-07**: The CSP must block inline script and requests to model-chosen addresses.
  (FR-99)

### Non-Functional Requirements

- **Accessibility**: axe reports no serious violations on core flows.

## User Stories

None yet.

## Acceptance Criteria

- Playwright: answer grows in at least 3 steps; tool row before text; a denied
  cross-engagement read ends `denied` with no sentinel text on the page; pre-stream 403;
  reload mid-turn completes from follow without duplicates; a second tab follows;
  actor change gives 409; axe passes (plan M6, M8).

## Edge Cases and Error Handling

- **Frame calls an undeclared operation**: refused by the host.

## Constraints and Assumptions

- The first UI is authored TypeScript on the approval-desk pattern with Tether's browser packages;
  other new UI libraries need owner approval.

## Dependencies

- **Other features**: FEAT-001, FEAT-003, FEAT-007, FEAT-009.
- **External**: batten CONTRACT-033, BFR-08, BFR-10 (deferred).
- **Entitlements**: `annotate_document` (highlights and notes) declares resource `document`
  with action `write`; viewing a document declares action `read` (ADR-006 decision 2).

## Out of Scope

- Native mobile apps.

## Open Questions

- Frame envelope: rename to batten and keep praxis's version 1, or start a new version
  (plan C11)? Owner.
- Is no batten record (not requested; Tether follow covers turns) a realtime sibling or a log mode of messaging channels
  (plan C12)? Owner.
