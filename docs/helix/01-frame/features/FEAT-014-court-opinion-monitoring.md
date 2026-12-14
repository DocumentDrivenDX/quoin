---
ddx:
  id: FEAT-014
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

# FEAT-014: Court opinion monitoring

**Status**: Draft
**Feature ID**: FEAT-014
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Court opinion monitoring
**Covered PRD Requirements**: FR-77–82
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

A monitor collects newly posted appellate and state high-court decisions, screens
each for divisions among courts with evidence for and against, and records findings.
People browse findings in Quoin, ask the assistant about one, and subscribe by saved
search and recipient list. Coverage per court is visible.

## Ideal Future State

An attorney's subscription matches a new decision; each recipient gets one email with
the decision attached. In Quoin they read the finding's quotations, each opening the
PDF at its page. The coverage view shows one court failing, so nothing is silently
missing.

## Problem Statement

- **Current situation**: praxis has a monitor pipeline and a browse plug-in, mostly
  built offline on fabricated data, with live paths deferred.
- **Pain points**: Collection jobs, schedules and alerts ride on praxis's queue and
  clock.
- **Desired outcome**: Jobs and schedules on batten; findings, screening and alerts as
  Quoin content.

## Traceability

- praxis FEAT-009 Court opinion monitoring (FR-54–61 there); praxis SD-003; ADR-075,
  ADR-078; praxis CONTRACT-032 (findings, subscriptions, alerts).
- praxis source: `plugins/court-findings/` (praxis-harness origin/main 9ac842eb).
- Owner requirement: OR-1.

## Ownership

- **batten mechanism**: jobs and schedules (FEAT-015), egress, email delivery
  provider, volumes for PDFs.
- **Tether mechanism**: the browse assistant's engine.
- **Quoin policy and content**: domain objects (decision, finding, evidence,
  subscription, alert, coverage window), screening prompts, verification rules, alert
  wording.

## Requirements

- **MON-01**: Each decision version must be collected once and kept unchanged with its
  hash. (FR-77)
- **MON-02**: Each decision must be screened into findings with supporting and contrary
  evidence; a negative result must be recorded. (FR-78)
- **MON-03**: A person must be able to browse findings, open evidence at its page, and
  ask the assistant about a finding. (FR-79)
- **MON-04**: Each recipient must get at most one alert per decision version. (FR-80)
- **MON-05**: Coverage per court and window must show success, failure and
  unattempted. (FR-81)
- **MON-06**: Counsel per party must come from the opinion where it names them. (FR-82)

### Non-Functional Requirements

- **Reliability**: Collection failures are visible within one collection window.

## User Stories

None yet.

## Acceptance Criteria

- Re-running collection on the same posting creates no new decision version.
- Two matching subscriptions for one recipient send one alert.
- A failing court shows as failed in coverage.

## Edge Cases and Error Handling

- **Amended opinion**: a new version of the same case, alerted once.

## Constraints and Assumptions

- Court opinions are public; recipients and subscriptions in fixtures are fabricated.

## Dependencies

- **Other features**: FEAT-011, FEAT-015, FEAT-017.

## Out of Scope

- Paid docket services as a required source.

## Open Questions

- In scope for parity, given live paths were deferred in praxis? Owner.
