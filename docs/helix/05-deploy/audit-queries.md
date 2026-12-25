---
ddx:
  id: quoin.audit-queries
  type: runbook
  activity: deploy
  authoring:
    home: repo
  links:
    - id: quoin.runbook
      kind: informed_by
    - id: FEAT-004
      kind: informed_by
    - id: ADR-010
      kind: informed_by
---

# Runbook: asking the audit record

**Status**: Every query on this page has been **run locally only**: on batten's local PostgreSQL, on rows
that real local turns wrote, in a copy of batten's table (`tests/deploy/test_audit_queries.py`). None has run on a workspace. The first
workspace run updates this page; until then a column or a count here is what the code and the local run
say, not what a deployment shows.

The durable audit record is one table, `batten_store.audit_events`, written by batten's host. This page
says what a row holds, who can read or change it, which question each query answers, and what the record
cannot answer. It is not a policy: where a rule is not decided, the page says what is true today.

## What one row holds

**[read]** in batten 0.1.0a5 (`postgres/audit.py`) and **[ran]** locally. One row for every frame the host
writes, in the same call that makes the frame; the host refuses the call when the row cannot be written.

| Column | Holds |
|---|---|
| `application` | The application's id |
| `seq` | A number that only grows, in the order the rows were written |
| `at` | The database's time when the row was written |
| `actor` | Who the call was for: the person's subject, or a name the application runs as (`system`, `watcher`) |
| `operation` | What was called: an operation (`read_document`), `agent:<kind>:<workflow>`, or `model:stream:<alias>` |
| `invocation` | The call's id. For the `agent:` frames it is the **session's** id, so every frame of one session shares it |
| `status` | The outcome: `started`, `succeeded`, `denied`, or a short line of `key=value` words (`tool=read_document`, `in=164 out=8`) |
| `mutation` | Whether the operation changes data |
| `frame` | The whole frame as JSON: the columns above, `at_ns`, and when there are any `code`, `attributes`, `trace_id`, `span_id`, `via` and `client` |

`attributes` hold identifiers Quoin declares (`engagement`, `workflow`, `workflow_version`), and what the
operation names (`document`, `resource_kind`, `resource_id`, and for access changes `person`, `team`,
`change`, `expires_at`). **[read]**: `about.py`, `operations.py`, `access.py`.

**Not in a row [read, ran]:** the question put to the agent, a document's text, a search term, a model's
answer, a tool's arguments or result. A test appends the frames of real turns, then runs every query and
checks that none of the question, the seed documents' text and their markers is in any output.
A `status` line holds token counts and names, never text. **Not there either:** the model endpoint's name
(only the alias), and the persona kind (`persona_kind` of ADR-010 is declared nowhere in Quoin yet).

## Who can read it, change it or remove a row

- **Read [read]:** the App's own database login (it holds `SELECT` and `INSERT` on the table); **[inferred]** the job identity
  that installed the stores, whose connection the steps use; and, as the runbook accepts in step 5 **[read]**,
  the platform's superuser, gateway and reader roles. No route of the App, of batten's host or of Quoin reads
  the table: the host only asks whether it may insert (`/api/readiness`, `audit`).
- **Change or delete [read, ran]:** the App's login has no right to update, delete or truncate. The table also
  refuses `UPDATE`, `DELETE` and `TRUNCATE` by trigger, even to the role that owns it; the local test shows all
  three refused. What a trigger cannot stop is its owner dropping or altering the table, or the platform's
  superuser disabling it. Nothing in Quoin or batten does either.

## The questions

Settings go in the step's `env`, as the runbook's ["The settings of a step"](runbook.md#the-settings-of-a-step)
says; `AUDIT_QUERY` names the question. Every one reads in a read-only transaction. Common settings:
`AUDIT_DAYS` (how far back, default 7, at most 366), `AUDIT_LIMIT` (rows listed, default 200, at most 1000).
The narrowing settings `AUDIT_ACTOR`, `AUDIT_SESSION`, `AUDIT_ENGAGEMENT`, `AUDIT_DOCUMENT`,
`AUDIT_WORKFLOW` and `AUDIT_REASON` apply to every question that can use them.

The file `deploy/job/audit_queries.py` goes on the step's volume with the other step files.

```json
{"script": "audit_queries.py", "env": {"AUDIT_QUERY": "refusals", "AUDIT_DAYS": "7"}}
```

**Who may run them.** Whoever can run a database step as the job identity, which is the operator (the runbook's
operator entry points). The step's login can read every row, and `actor` is a person's subject: treat
the output like the table. Keep it out of this repository.

| Question | `AUDIT_QUERY` | Prints | Needs | Status |
|---|---|---|---|---|
| What did this person do? (AUD-04, person) | `person` | Time, operation, status, engagement and document of each frame | `AUDIT_ACTOR` | run locally only |
| What happened in this session? (session) | `session` | The frames of one session in order: turns, states, model calls, tool calls, refusals | `AUDIT_SESSION` | run locally only |
| What happened in this engagement? (engagement) | `engagement` | Time, person, operation, status and document of each frame that names the engagement | `AUDIT_ENGAGEMENT` | run locally only |
| How much did each workflow version do? (workflow) | `workflow` | Sessions, turns, tool calls and refusals of each version | none | run locally only |
| Who read which document? | `documents` | Time, person, document and path of each read that succeeded | none | run locally only |
| What was refused, and why? (AUD-02, refusal reason) | `refusals` | Counts by reason, then each refusal: time, person, operation, reason, engagement, document, tool | none | run locally only |
| What did the agent's tools do? | `tools` | Counts by tool and result, then each call: time, person, session, tool, effect, result, engagement | none | run locally only |
| What ran as the application and not as a person? | `application` | What `system` and `watcher` (and `AUDIT_APPLICATION_ACTORS`, a comma-separated list) did, then every name in the window with its count and whether it is listed | none | run locally only |
| How big is the record? | `size` | Rows, first and last time, bytes with indexes, then rows for each day | none | run locally only |

`deploy/job/audit.py` stays the count-and-first-row check of runbook step 8.4.

### What each answer cannot tell you

- **`documents`**: the frame of a read names the document and not its engagement, session or turn. It says who
  and when. To say which session or engagement, match the person and time to `session` and `engagement`, or look
  the document's engagement up in the records. A document that was only listed or found by a search is not a
  read here: `engagement` shows the listing and the search by engagement, not which documents they returned.
- **`tools`**: the tool-call frame carries the session, the tool, its effect and its result (`ok` or `denied`),
  not the arguments. The frame of what the tool touched (`documents`, `engagement`) has no session.
- **`refusals`**: a refusal in a turn is `agent:refusal:*`, with the reason (`not_entitled`, `outside_scope`, and
  the like); the host's own refusals are `denied` with a `code`; a model call that was not allowed and an
  authorization decision that said `allowed=false` count too.
- **`application`**: the record says who a call was for, not whether that name is a person. The query tells them
  apart by a list of names (`system`, `watcher`). The name of the job identity on Databricks is not known
  until a scheduled run has been seen there: add it with `AUDIT_APPLICATION_ACTORS`, and read the second list
  of the answer, which shows every name. No scheduled job runs on Databricks yet, so on a workspace this list is
  expected to show only `system`.
- **Every question**: the window is `at`, the database's time, in UTC on a workspace. The host's own lookups
  (`locate_*`, `agent:authorization:*`) are left out of the lists because every turn repeats them (in the
  deployment checklist's first run, 348 lookups and 513 authorization rows of 1,269); they are in the table.
- **Not answerable from the table**: which model endpoint answered (the alias is recorded, the endpoint is not);
  what the gateway saw (the join by `traceparent` is not built); a person's groups at the time; whether a turn
  has all its records (the completeness check of ADR-010 is not built).

## Retention, as it is today

This is a fact and not a policy.

- **Nothing removes a row.** The App, Quoin and batten have no job, setting or command that deletes or expires
  one, and the table refuses it (above). The runbook's routine table says "batten removes none".
- **Who could remove rows:** only a role that can alter or drop the table or disable its triggers: the job
  identity that owns the schema, and the platform's superuser. Dropping the Lakebase project removes them with
  everything else ([what a teardown removes](deployment-checklist.md#what-is-created-and-removed-afterwards)).
- **How much a day adds**, from the recorded runs:
  - One run of the smoke test (a session, a question that reads two documents) added about 190 rows: 216 rows
    after the first run and 406 after the restart and the second run, on 2026-12-25.
  - On the version before the lookups were cut back, about five turns wrote 1,269 rows (the deployment checklist).
  - A row's frame is about 385 bytes of JSON (measured locally on 229 rows), so 190 rows are about 75 KB of
    frames, and a few times that with the table's overhead and its two indexes. The `size` query gives the real
    number on a workspace.
  - **No run recorded a day of use,** so a day's growth is not known. A person's question adds a turn of the
    kind the smoke test makes, so growth is roughly 190 rows for each such question, and one `size` run a month
    shows the real rate.

## What is checked here

`tests/deploy/test_audit_queries.py` runs each question on a table in batten's local PostgreSQL server, filled
by real turns (an answered question, two refused document reads, a scheduled run): the frames the local host
wrote are appended the way batten's `PostgresAudit` appends them. The table is made by statements copied from
batten 0.1.0a5 (`postgres/audit.py`), because Quoin may not import batten's stores; a test fails when the pin
moves, so the copy is read again. The test checks each answer, that nothing printed holds the question, a
document's text or an answer, that the connection cannot write, and that the table refuses a change or a
removal. It does not check anything on a workspace, nor that batten's own migration makes this very table.
