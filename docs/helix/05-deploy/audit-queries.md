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
that real local turns wrote, in a copy of batten's table (`tests/deploy/test_audit_queries.py`); a few cases that
a local turn cannot make (a crash, a model outage) were run on frames written in batten's form. None has run on a workspace. The first
workspace run updates this page; until then a column or a count here is what the code and the local run
say, not what a deployment shows.

The durable audit record is one table, `batten_store.audit_events`, written by batten's host. This page
says what a row holds, who can read or change it, which question each query answers, and what the record
cannot answer. It is not a policy: where a rule is not decided, the page says what is true today.

## What one row holds

**[read]** in batten 0.1.0a7 (`postgres/audit.py`) and **[ran]** locally. One row for every frame the host
writes. For the host's own entries (an operation's `started` and end rows, a model call's rows) the row is
written in the call, and the host refuses the call when the row cannot be written. **The agent's entries are
not all like that.** Provider refusals, `agent:state` and `session_started` are written in the call and fail it.
Turn starts and ends, tool calls, model-call counts, authorization decisions, approvals, `session_closed` and
the "not admitted" refusal go through a background queue: a lost one is logged and nothing more. It is not in
readiness, in the table or in a metric. **[read]** batten `tether/_audit.py` (`_write`, `aclose`).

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
operation names (`document`, `resource_kind`, `resource_id`; a read that succeeded also names its
`engagement`, from the record it opened, in frames written since the change that added it; never the session, and for access changes `person`, `team`,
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

**Wider reading is not built, and batten has no part of it to use.** Batten's approvers and entitlements decide
who may use an operation, a tool or a release; none of them guards this table, and no route of its host reads it
(the contract says audit is "queried/exported only under current scope and access policy" and leaves the access to
the operator). So any reader beyond the operator is a database grant by the operator or the platform's
owner, outside both products, or a new batten route. Who that is, is the owner's decision (ADR-010, open question).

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
operator entry points). The step's login can read every row, and `actor` is a person's subject.

**Where the output goes.** A step's output is in the job run's logs. It holds people's subjects and document and
engagement ids. Whoever can view that run can read it: the person who submitted it and the workspace's
administrators. It stays until the run is deleted. So the operator reads the output, then deletes the run
(`databricks jobs delete-run`, as the runbook says for every step), and keeps the output out of this repository.

**Losses the table cannot show.** After a run of these queries, read the App's log for the three lines that
say an agent entry was lost, since the log is the only place a loss shows today:
`agent frame not recorded: <error name>`, written when a write fails, and
`audit_records_undelivered count=<n>` and `agent audit records were lost: <counts>`, written when the App
closes. **The last two appear only after a clean stop of the App**, so a record dropped by Tether's queue
shows only then, and the check is complete only after a stop. A log that has none of the three after a clean
stop says nothing was lost through the queue; one without a clean stop says nothing about it.

| Question | `AUDIT_QUERY` | Prints | Needs | Status |
|---|---|---|---|---|
| What did this person do? (AUD-04, person) | `person` | Time, operation, status, engagement and document of each frame | `AUDIT_ACTOR` | run locally only |
| What happened in this session? (session) | `session` | The frames of one session in order: turns, states, model calls, tool calls, refusals; and the count of calls with no end | `AUDIT_SESSION` | run locally only |
| What happened in this engagement? (engagement) | `engagement` | Time, person, operation, status and document of each frame that names the engagement | `AUDIT_ENGAGEMENT` | run locally only |
| How much did each workflow version do? (workflow) | `workflow` | Sessions, turns, tool calls and refusals of each version | none | run locally only |
| Who read which document? | `documents` | Time, person, document, engagement and path of each read that succeeded | none | run locally only |
| What was refused, and why? (AUD-02, refusal reason) | `refusals` | Counts by reason, then each refusal: time, person, operation, reason, engagement, document, tool; then the decisions not allowed, listed apart and not counted | none | run locally only |
| Which calls failed, or have no end? | `failures` | Failures (an operation that ended `unavailable`, `uncertain`, `cancelled` or `invalid`, or a model call that did not complete) by operation, status and code, then each; then the calls that began and have no end row: those, and the count of all of them | none | run locally only |
| What did the agent's tools do? | `tools` | Counts by tool and result, then each call: time, person, session, tool, effect, result, engagement | none | run locally only |
| What can the table say about itself? | `compare` | Sessions where turn starts and ends differ; person and day where the agent's tool call counts differ from the host's; model calls paired one by one by model call id, in both directions | none | run locally only |
| What ran as the application and not as a person? | `application` | What `system` and `watcher` (and `AUDIT_APPLICATION_ACTORS`, a comma-separated list) did, then every name in the window with its count and whether it is listed | none | run locally only |
| Does the table show a gap in itself? (ADR-010 decision 5) | `completeness` | The leads of `failures` and `compare` that point at a call or an entry with no counterpart: calls with no end, turns that began and did not end, tool call counts and model calls that differ; then `leads: N` and, when it could not look at everything, `not checked: <why>`. **Exit status 1 when `N` is more than 0; 2 when it did not look at the whole table** | none; takes no narrowing setting; `AUDIT_DAYS` defaults to 366 | run locally only |
| What would a retention period reach? | `retention` | The rows older than `AUDIT_RETENTION_DAYS` (count, oldest, newest of them, bytes of frames), the rows younger, and the older ones by month. It removes nothing and chooses no period, and has no default: the period is always given | `AUDIT_RETENTION_DAYS` | run locally only |
| How big is the record? | `size` | Rows, first and last time, bytes with indexes, then rows for each day | none | run locally only |

`deploy/job/audit.py` stays the count-and-first-row check of runbook step 8.4.

### What each answer cannot tell you

- **`completeness`**: every row it prints is a lead and not a verdict (the same caveats as `compare` and the call with
  no end below). It is the table-only half of ADR-010 decision 5. **It says "complete" only when it looked at
  everything**: it refuses `AUDIT_APPLICATION_ACTORS` (a name listed there is exempt from the model-call leads, which narrows the check) and `AUDIT_ACTOR`, `AUDIT_SESSION`, `AUDIT_ENGAGEMENT`, `AUDIT_DOCUMENT`, `AUDIT_WORKFLOW` and
  `AUDIT_REASON`, and when its window (`AUDIT_DAYS`, default and most 366) does not reach the table's first row, or the
  table is empty, it prints `not checked: <why>` and exits 2, even with no lead. `leads: N` counts every lead; when
  `AUDIT_LIMIT` cut a list it says so, and the lists show only the newest rows. It cannot compare each session's
  agent frames with the host's frames of the same calls, since the host's rows carry no session. It pairs model
  calls by id (only those that went through, `ok`) and compares tool calls by person and day, where a missing
  agent entry and a surplus host row of the same person and day cancel and show nothing. A model call the host made
  for a name the application runs as (`system`, `watcher`, `AUDIT_APPLICATION_ACTORS`) has no agent entry by design
  and is not a lead. It cannot find a lost entry with no host counterpart (ADR-010, open question), and does not
  compare the gateway's side. Nothing schedules it: running it by hand, or as a job step once scheduled work exists on
  a workspace, is the operator's.
- **Against ADR-010 decision 5**, which says the automatic check compares each session's agent frames with the host's frames
  of the same calls: `completeness` cannot do that, because the host's rows carry no session. It pairs model calls by id
  (only those that went through) and compares tool calls by person and day. Decision 5 is not changed by this page.
- **`retention`**: it counts and decides nothing. The period is the owner's (ADR-010, open question), and no
  command of batten or Quoin removes a row (below).

- **`documents`**: the frame of a read that succeeded names the document, and since the change that added it
  the engagement, and never the session or the turn. Frames written before that change name no engagement. To
  say which session, match the person and time to `session`. A document that was only listed or found by a
  search is not a read here: `engagement` shows the listing and the search by engagement, not which documents
  they returned. A read that was refused leaves no `read_document` frame: nothing was invoked, and the
  `agent:refusal` frame names the document.
- **`tools`**: the tool-call frame carries the session, the tool, its effect and its result (`ok` or `denied`),
  not the arguments. The frame of what the tool touched has no session.
- **`refusals`**: a refusal in a turn is `agent:refusal:*`, with the reason (`not_entitled`, `outside_scope`, and
  the like); the host's own refusals are `denied` with a `code`; and a model call batten refused for a reason
  of `unknown_alias`, `permission_denied` or `budget_exhausted`. A model outage is not a refusal: it is in
  `failures`. An outbound call is a refusal when the host refused it: its outcome is `permission_denied` (not permitted), `method_not_allowed`
  (a method the connection does not allow) or `egress_refused` (a redirect to another host). A secret lookup is a refusal when its
  status is `permission_denied`. The reason shown for these is the outcome word, not the method. The third list of the answer, "decisions not allowed, not counted above", shows every authorization decision that
  was not allowed. It is listed apart because some of them repeat a refusal in the lists above and some do not: batten
  writes a refusal for an entitlement refusal and for "not admitted", and writes none for a missing credential or a
  ledger denial **[read]** (`tether/_policy.py`). Counting them would count some refusals twice; leaving them out
  would hide the two kinds that have no other entry. `person`, `session` and `engagement` show them too, and leave
  out the ones that were allowed. A session that could not start leaves only a `locate_engagement` row with
  `not_found`, which the lists leave out; it is in the table.
- **`failures`**: an operation that ended `unavailable`, `uncertain`, `cancelled` or `invalid`, and a model call that
  did not complete. It never counts a refusal. Outbound calls and secret lookups are read too. An outbound call is an
  `egress:<connection>` row whose status is the method and an outcome, and a secret lookup is a `secret:<purpose>` row that
  says `resolved` or an error code. An outbound call is a failure when its outcome is not `started`, not a 2xx or 3xx code and
  not one of the three refusals below: `egress_failed`, `egress_limit`, `rate_limited`, `cancelled`, `audit_unavailable`, an
  HTTP code of 400 or more, and any outcome a later batten adds. A secret lookup is a failure when it is not `resolved` and not
  a refusal (`secret_unavailable`, and any code a later batten adds). Nothing that went well is listed: `GET 200`, `GET 302`,
  `GET started` and `resolved` appear in neither `failures` nor `refusals`.
- **A call with no recorded end.** batten writes `started` before a call and an end row after it. A call with
  only the first row either crashed, or ran and could not write its end row: a change may then have been
  committed, and the row says so ("a change: it may have been committed"). `person`, `session` and `engagement`
  show such calls (`session` only counts them, since the host's rows carry no session), `failures` lists them,
  and each says how many there are in all. A call that began less than five minutes ago is left out, as it may
  still be running: a host operation is bounded at 30 seconds and a model call at 120 seconds with one attempt
  **[read]** (`HOST_TIMEOUT_SECONDS` in batten's deployment, `MODEL_SECONDS` in `databricks.py`), so after five minutes a
  call with no end row is not running. `engagement` cannot list a read that never finished: its `started` row holds only the
  document, since the engagement is added in the handler. `person` and `failures` list it. In a scheduled run a call and its outbound, secret and batch rows share one id (the scope's id is the run key), so an end row counts only when it is the same operation's.
- **`compare`**: what the table can say about itself. A turn that started and did not end, and a person and day
  on which the agent's tool calls or model calls that went through are not the host's. Model calls are paired one by one: the host's row has the model call id as its invocation, and the agent's entry names it.
  A difference is a lead and not a verdict: a call in progress or one that crossed midnight shows, and the host's rows for the
  screening of scheduled runs have no agent entry by design. Nothing is left out for that: each model row with no agent entry says
  whether the name is one the application runs as (`application`, the list of the `application` question) or a person. A
  `person` row is the real difference. It does not replace the completeness
  check of ADR-010: it compares tool calls by person and day and not by session, since the host's rows carry no session.
- **`application`**: the record says who a call was for, not whether that name is a person. The query tells them
  apart by a list of names (`system`, `watcher`). The name of the job identity on Databricks is not known
  until a scheduled run has been seen there: add it with `AUDIT_APPLICATION_ACTORS`, and read the second list
  of the answer, which shows every name. No scheduled job runs on Databricks yet, so on a workspace this list is
  expected to show only `system`.
- **Every question**: the window is `at`, the database's time, in UTC on a workspace. The host's own
  `locate_*` rows and the authorization decisions that were allowed are left out of the lists because every turn
  repeats them (in the deployment checklist's first run, 513 of 1,269 rows were batten's authorization rows; the
  348 were Quoin's engagement lookups, `held_engagement`, which the lists keep); they are in the table. A list longer
  than `AUDIT_LIMIT` says "N shown of M, cut by AUDIT_LIMIT"; a list that says only a number is whole.
- **Which answers rest on background entries** (the ones that can be lost without a trace): `tools` wholly;
  `session` and `workflow` mostly; `person` and `engagement` in part; `refusals` only for the "not admitted"
  refusal; `compare` compares them with the host's rows; `documents`, `failures`, `application` and `size`
  not at all.
- **Not answerable from the table**: which model endpoint answered (the alias is recorded, the endpoint is not);
  what the gateway recorded (batten sends the gateway the session id, the turn id and a `traceparent` with every
  model call, so the key to join on is there, **if the gateway keeps those tags** (not checked); nothing reads the gateway's side); a person's groups at the time; whether a turn
  has all its records (the completeness check of ADR-010 is not built).

## Open points of the record

ADR-010 and FEAT-004 leave the retention period and any reader besides the operator to the owner, before real client
records, and the loss of agent entries to a later decision. This page records what is true today (below, and "Who can
read it"); the owner's questions, each with a recommendation, are in the description of pull request 63. Nothing here
decides them.

## Retention, as it is today

This is a fact and not a policy. Batten leaves the period to the host's operator and has no command that
removes or expires a row (its postgres-services guide, on batten main, says of the audit record "There is no retention
command", and the table refuses a delete to every role). So a retention period needs the owner's choice and then a batten change that can apply it;
Quoin has none to write. The `retention` question above shows what a candidate period would reach.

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
batten 0.1.0a7, because Quoin's application cannot run batten's shared mode, which makes batten's own table
(its model has group roles) and because Quoin may not import batten's stores. A test reads the copied statements
against the text of batten's installed `postgres/audit.py`, `_migrate.py` and `_model.py` (no import), and
another fails when the pin moves. The test checks each answer; that nothing printed holds the question, a
document's text or an answer; that the connection cannot write; that the table refuses a change or a removal;
and, on frames written in batten's form for cases a local turn cannot make, the answers for a call with no end,
a model outage and a difference in `compare`. It does not check anything on a workspace.

## A lost agent entry stops the turn (local host only)

**Status**: the owner decided that an agent entry that cannot be written stops the turn, the same rule as the
host's rows. Built and **run locally only** (`tests/agent/test_audit_stop.py`, `tests/unit/test_audit_gate.py`).
This page's earlier statement that a lost agent entry is "logged and nothing more" is still true of batten
0.1.0a7 itself, and of a Databricks deployment (below); the local host no longer behaves that way.

Batten has no switch for it, so `src/novirhyza_quoin/audit.py` does it from what Quoin passes to batten's
agent runtime. A wrapper around the host's `capture` sees a failed write of an `agent:*` frame. The session is
refused model calls, tool calls and dispatches by the `authorize` hook, which batten asks before each, from the
moment the failure is seen: the turn ends with `model_denied` / `policy_denied`, and a new turn in that session is
refused the same way.
Reading the session stays allowed. The session stays stopped for the life of the process: its record has a hole,
and a later successful write does not close it. Other sessions run on.

What this does not cover:

- **The stop is not ordered against the next call.** Batten hands an agent entry to a background task (Quoin
  always sets `attributes`), which waits for the attributes hook (up to 2 s) and the previous write, then writes
  (up to 5 s). The wrapper learns of a failure only when that write returns, and nothing makes `authorize` wait for
  a write still in flight. A write that fails late, such as a database timeout, lets the turn go on through more
  model and tool calls until the failure is seen. The local test passes because its failure is instant. So the stop
  is "from when the failure is seen", not "before the next call". Closing it needs batten to let the application wait
  for a session's pending agent writes before `authorize` answers (a flush hook): batten request, item 504. Not built.

- **The entry whose write failed has already happened.** A tool that ran has run; the turn stops from
  the point the failure is seen (above). When the lost entry is a turn's last, nothing is left to stop in that turn, and the
  next turn of the session is the one refused.
- **Entries Tether's queue drops** (queue full, record too large, queue closed) never reach batten's write and
  never reach the wrapper. ADR-010 decision 2's loss lines at a clean stop are still the only sign of those. Closing
  that needs a change in Tether.
- **A restart** forgets which sessions were stopped (kept in memory).
- **Databricks.** There the runtime and its `capture` are batten's (`batten/hosting/databricks/_agents.py`
  passes its own log), and Quoin's `AgentOperator` takes the hooks but not the capture. The stop is not in force
  on a workspace until batten takes it, or lets the application pass a capture.
- Batten still counts the failed write and fails the host's close with `agent audit records were lost: failed=<n>`;
  that is unchanged.
