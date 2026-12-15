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

# FEAT-014: Topic watch workflow

**Status**: Draft
**Feature ID**: FEAT-014
**Priority**: P1
**Owner**: Erik LaBianca
**Covered PRD Subsystem(s)**: Topic watch
**Covered PRD Requirements**: FR-77–82
**Cross-Subsystem Rationale**: None — single subsystem.

## Overview

`topic-watch` lets a person watch public sources for a topic (a company, a product category, a
regulation, a technology) and be told when something new appears. The agent helps define the
watch; a scheduled job collects new items and records findings with their evidence; recipients
get one alert per new item; the agent answers questions about findings. Coverage shows what was
and was not collected.

## Ideal Future State

An analyst asks to watch announcements about a fabricated competitor. The agent drafts the
watch (terms, sources, recipients, cadence); the analyst confirms it. A daily run finds two new
items; each recipient gets one email. Later the analyst asks "what changed this week?" and the
agent answers from the findings, citing each one. The coverage view shows one source failing, so
nothing is silently missing.

## Problem Statement

- **Current situation**: praxis has a monitoring pipeline for one kind of public document, with
  findings, subscriptions, email alerts and coverage, built offline on fabricated data.
- **Pain points**: Collection jobs, schedules and alerts ride on praxis's own queue and clock,
  and the pipeline is specific to one document type.
- **Desired outcome**: A general watch over configurable public sources: jobs and schedules on
  batten, the agent declared as a batten agent workflow, findings and alerts as Quoin content.

## State table

Agent tools: `preview_sources`, `draft_watch`, `list_findings`, `read_finding`, `pause_watch`.

| State | `when` | Tools | Prompt section |
|---|---|---|---|
| `define` | — | `preview_sources`, `draft_watch` | Help the person describe the topic, choose sources, recipients and cadence; save a draft watch and ask the person to confirm it. |
| `watch` | `watch_confirmed` | `list_findings`, `read_finding`, `pause_watch`, `draft_watch` | Answer questions about the watch's findings, citing finding ids; change or pause the watch on request. |

Fact `watch_confirmed`: the session's watch record is confirmed by its owner through a UI
operation that is not a model tool. A paused watch stays confirmed. Any change to the watch clears
the confirmation and returns the session to `define`.

## Traceability

- praxis-harness origin/main 9ac842eb: the findings chat workflow (CAP-104), collection of newly
  posted public documents (CAP-105), model screening with code verification and verbatim evidence
  (CAP-106), findings browse (CAP-108), subscriptions with email alerts sent once (CAP-109) and
  coverage (CAP-110); praxis FEAT-009, SD-003.
- Owner requirements: OR-1 (parity of collection, alerts and coverage), OR-7 (general business
  workflows on batten CONTRACT-033 states).

## Ownership

- **batten mechanism**: jobs and schedules (FEAT-015), egress, email delivery provider, object
  storage for collected items; state enforcement (CONTRACT-033).
- **Tether mechanism**: the agent's engine.
- **Quoin policy and content**: the watch, item, finding, alert and coverage records, the
  screening prompt and verification rules, alert wording.

## Requirements

- **WAT-01**: A person must define a watch (topic terms, public sources, recipients, cadence);
  it must run only after its owner confirms it. (FR-77)
- **WAT-02**: Each scheduled run must collect new items once (kept unchanged with a content
  hash), record each finding with its source, date and verbatim evidence, and record a run that
  found nothing. (FR-78)
- **WAT-03**: A person must be able to browse findings and ask the agent about them; finding
  tools are offered only in state `watch`. (FR-79)
- **WAT-04**: Each recipient must get at most one alert per item version. (FR-80)
- **WAT-05**: Coverage per source and window must show success, failure and unattempted.
  (FR-81)
- **WAT-06**: A scheduled run must use the application's batch identity, never the owner's,
  for collection egress, screening model calls and data access (ADR-011). It must first check that the watch is confirmed and its owner still active in the identity map;
  otherwise it records the skip and does not collect or alert. (FR-82)

### Non-Functional Requirements

- **Reliability**: A failing source is visible within one collection window.

## User Stories

None yet.

## Acceptance Criteria

- In `define`, a scripted `list_findings` call invokes nothing. A tool the state never offered ends
  the turn (`model_unavailable`, `invalid_response`); `state_tool_not_offered` is the refusal when
  the state changes between the offer and the call.
- A person confirms the draft they read: one changed since then is refused `watch_changed`.
- A withheld term in a source address is refused before any call out.
- Re-running collection on the same item creates no new item version.
- Two watches matching one item for the same recipient send one alert.
- A failing source shows as failed in coverage.
- A run whose owner was deactivated records a skip, with no egress request and no alert.

## As Built

Choices made on the local prototype, smaller than the text above or not stated there:

- **A person starts the watch, with the terms to keep inside, before the agent helps.** Previewing
  a source sends its address out, so the terms must be known first. The check is the one company
  research uses (FEAT-013), on every address previewed or saved.
- **A session has one watch**, and batten's `authorize` hook refuses a tool call that names another.
- **Any change needs a new confirmation**, not only one to sources or recipients, so what runs is
  always what its owner last read. Resuming a paused watch is a page operation, not a tool.
- **Recipients are known people**, never addresses. A watch has at most ten topics, five sources and
  five recipients, and runs daily or weekly.
- **Sources are read through the research provider** (implementation plan, gap 8), which turns a feed
  or a plain page into a list of items. At most the first 20 items of a source are read, and
  coverage says when a source showed more.
- **Two schedules, one run for each watch.** A daily and a weekly schedule (06:00 UTC, weekly on
  Monday) start a batten job for each confirmed watch of that cadence. Coverage is shown by run,
  each with the window since the run before it, so a day without a run is a longer window.
- **An item version is its address and the hash of its title and text.** It is kept once for all
  watches and never changes. A watch judges a version once; changing the topics judges what the
  sources still show again.
- **A model judges, code checks.** The model says whether an item bears on the topics and copies the
  evidence, which must be word for word in the item and at least 20 characters. An item with no
  usable answer is counted in coverage as unscreened and judged again by the next run.
- **The first run reports everything the sources show**, not only what is new since confirmation.
- **A run reads the watch again before each source**, so pausing, changing or the owner leaving stops
  it there; the sources left show as not attempted.
- **An alert is claimed before it is sent**, as one record for each recipient and item version. When a
  run is cut off in between, or the provider does not say whether it took the message, the alert
  stays `unsure` and is never sent again. So a provider that is down loses alerts, not findings:
  WAT-04 asks for at most one, and batten cannot tell the two cases apart. The owner sees the number
  of such alerts on the page, and each run of the watch ends in the audit log with it
  (`alerts_unsure:2`, the watch's total so far). An alert held back by the channel's ceiling waits for the next run.
- **An alert carries the title, the evidence and the address of the item**, and not the topics or the
  withheld terms. A recipient who was taken off the watch, or is no longer active, is not told.
- **The page asks for the terms to keep inside first**, and takes no message for the assistant until
  the watch is started. It lists a person's watches, so one is found again after other work.
- Findings are for the watch's owner only. A recipient who is not the owner gets alerts, not the
  findings view.

## Edge Cases and Error Handling

- **Item updated at the source**: a new version, alerted once.

## Constraints and Assumptions

- Sources are public; recipients and watches in fixtures are fabricated.

## Dependencies

- **Other features**: FEAT-009, FEAT-011, FEAT-012, FEAT-015, FEAT-017.

## Out of Scope

- Paid news or data feeds as a required source.

## Open Questions

- Does the first release ship any built-in source adapters beyond RSS/Atom feeds and plain web
  pages? Owner.
