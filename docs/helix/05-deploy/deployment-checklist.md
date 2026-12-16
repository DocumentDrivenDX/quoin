---
ddx:
  id: quoin.deployment-checklist
  type: deployment-checklist
  activity: deploy
  authoring:
    home: repo
  links:
    - id: FEAT-018
      kind: informed_by
    - id: ADR-004
      kind: informed_by
    - id: ADR-005
      kind: informed_by
    - id: quoin.architecture
      kind: informed_by
    - id: quoin.runbook
      kind: informed_by
---

# Deployment checklist: the first deployment to a Databricks workspace

**Status**: Draft, 2026-12-15. **Not ready: Quoin cannot be deployed yet.** Batten's Databricks
hosts cannot serve Quoin's own operations until [dependency 1](#batten) merges, and nothing below has run on a
workspace for Quoin.

## Release

- **Component**: Quoin as one Databricks App that embeds the batten host, with fabricated data.
- **Version**: `novirhyza-quoin` 0.1.0a1, in a development workspace. This is not a release:
  [ADR-004](../02-design/adr/ADR-004-own-repository-and-distribution.md) keeps that for published
  batten wheels.
- **Steps**: the [runbook](runbook.md#first-deployment).
- **Smoke test**: `scripts/smoke_workspace.py`.

## Owner decisions

The owner settled D1, D2, D5, D6, D7 and D9 on 2026-12-15. No decision
holds up the first deployment now; the [dependencies](#dependencies) and the
[second sign-in](#what-the-second-test-person-does) do. D3, D4 and D8 are still needed for the other
two workflows.

| # | Decision | Recommendation | Until it is made |
|---|---|---|---|
| D1 | Which workflows does the first deployment carry? | **Settled 2026-12-15: engagement-qa only, as a milestone.** The goal stays all three workflows. The packaging is the same for one or three, so the others are added by configuration and the scheduled-job path | Nothing waits |
| D2 | Which model serving endpoint? | **Settled 2026-12-15: any development endpoint that supports tool calls and streaming. Chosen: `databricks-gpt-5-4-mini`**, which the platform provides. See [what was checked](#the-model-endpoint). Each person needs `CAN QUERY` on it, because interactive calls use the person's own token. The topic watch also needs it for the application's identity | Nothing waits |
| D3 | Which research provider? | One service that offers search, filings, a site map and page text from **one host name**, with a key in a header and terms that allow keeping the text. Batten reaches only hosts approved by exact name, so a provider that returns links alone is not enough. Quoin then writes the adapter behind `public_web.py` | No company research, no topic watch |
| D4 | Which mail provider, and from which sender address? | The organization's SMTP relay if the App can reach it, else a mail service with an HTTPS API. For the first run, send only to the two test people | No alerts; findings still show on the page |
| D5 | Which workspace, and who may create an App, a Lakebase project, a secret scope and a service principal there? | **Settled 2026-12-15: the development workspace of batten's live checks**, with a Lakebase project used by Quoin alone. The operator of those checks could create all of these there but a service principal. The App's own principal serves instead | Nothing waits |
| D6 | Who provisions the database, and who approves permission requests? | **Settled 2026-12-15: as in batten's live checks.** The operator's own login provisions and approves. It is not an administrator. The release names an invented author, as theirs did, so this deployment does not show that an author is kept from approving. A release for real use needs two people | Nothing waits |
| D7 | Who are the test people? | **Settled 2026-12-15: two identities that the owner owns**, with different access, so that a refusal can be shown on the workspace | The two-person checks wait for the [second sign-in](#what-the-second-test-person-does) |
| D8 | May an application ask whether another person is still admitted? (batten's question to its owner) | Yes, as a yes-or-no answer about a person already on the roster. [ADR-011](../02-design/adr/ADR-011-scheduled-work-uses-batten-drivers.md) requires it of each scheduled run | Every scheduled run is skipped |
| D9 | May the first deployment use batten wheels built from one pinned commit? | **Settled 2026-12-15: yes, in the development workspace only.** All four wheels come from the same commit, the one Quoin's `uv.lock` pins | Nothing waits |

### The model endpoint

Checked on 2026-12-15 from outside the workspace, with the operator's login. Quoin's entry point ran on
batten's local imitation of Lakebase, with fabricated records, and only its model calls went to the
workspace.

| Endpoint | Streamed turn with tool calls | Result |
|---|---|---|
| `databricks-gpt-5-4-mini` | Three turns: a tool without arguments, one with, and several in a row | **Passed, with citations.** The longest took four calls and about 2,100 tokens |
| `databricks-claude-haiku-5-5` | A tool with arguments; a tool without | The first passed. The second stops as `invalid_response`. For a tool without arguments the workspace streams an empty string, and Tether 0.3.2 and its main branch accept only JSON. With `{}` in its place the same turn passed. Use no Claude endpoint until Tether accepts it |
| `databricks-gemini-3-8-flash` | A tool without arguments | Stops as `invalid_response`; the cause was not looked for |
| `databricks-gpt-5-6-luna` | A tool without arguments | The endpoint refuses tools on this route |

- **`CAN QUERY`**: the operator has it. The second person's is checked when they sign in.
- **Spend limit**: the endpoint has none, and batten's checks did not set one on theirs. The limit is
  batten's own budget for the alias, which refuses calls above it. It is kept in the database,
  so a restart does not reset it. For the first deployment it is 100,000 tokens a day for everyone
  together. Checked with a limit of 15,000, which is less than one call reserves: the turn ended
  `budget_exhausted` and nothing was sent to the endpoint.

### What the second test person does

The owner does these with the second identity. Nothing else is needed from them.

1. Name an identity that can already sign in to the workspace. Only an administrator can add one, and
   the operator is not one.
2. Sign in once on the operator's machine, in a private browser window, for a few minutes:
   `databricks auth login --host <workspace> --profile person-two`. The operator then reads the
   identity's address and user id for the roster, checks `CAN QUERY` with one short call, and later gets
   the smoke test's token from this profile.
3. After the App is deployed, open its address once as that identity and accept the consent page.

After the checks the operator removes that profile with `databricks auth logout --profile person-two --delete`.

### What is created, and removed afterwards

`$NAME` starts with `quoin-test-`. Nothing that exists already is changed. Before creating anything,
list the Apps, Lakebase projects and secret scopes with that prefix. On 2026-12-15 there were none.

| Created | Removed with |
|---|---|
| The Lakebase project, with every schema, approval and audit record in it | `databricks postgres delete-project "projects/$NAME" --purge`. Without `--purge` it can still be restored |
| The App, its service principal, and the bundle's own state folder `.bundle/quoin` in the operator's workspace home | `databricks bundle destroy --var name="$NAME" --var source="$SRC"` |
| The secret scope, with two generated values | `databricks secrets delete-scope "$NAME"` |
| The App's source folder in the operator's workspace home | `databricks workspace delete "/Workspace/Users/<you>/$NAME" --recursive` |

Then list the prefix again in each place. Nothing may be left. Save the smoke test's output and what
is wanted of the audit record first, outside this repository.

## Dependencies

State on 2026-12-15, with batten main at `932e75c`. "QA" marks what a deployment of engagement-qa
alone needs; "Watch" is the topic watch.

### Batten

| # | What Quoin needs | batten record | State | Needed by |
|---|---|---|---|---|
| 1 | An application's own operations on the Databricks hosts, with the application's execution. It also exports `AgentOperator`, `DatabricksBindings` and `serving_alias` | PR 130; design in PR 127 (SD-012) | **Draft** | QA |
| 2 | UMF tables served on Databricks | PR 119 | Open | QA |
| 3 | Named platform functions accepted at install, for Lakebase | PR 125 | Open | QA |
| 4 | Batch access to tables. Dependency 1 builds on it. A read that a scheduled run and a page share needs one command, not two | PR 114, PR 128 | Open | QA: PR 114. Watch: both |
| 5 | Resource entitlements, their check at each agent gate, and both on Databricks | PR 111, PR 113, PR 132 | Open; PR 132 is a draft | QA: typed refusals and a session held to one engagement. Without them the row rules still decide, and the document tools serve only people with one engagement |
| 6 | Facts and attributes that read as the session's person | PR 131 | Open | QA |
| 7 | Attributes on every agent frame | PR 112 | Open | QA: a complete audit record |
| 8 | PostgreSQL wheel 18.7.0 | PR 115 | Open | QA, only to match Quoin's pin |
| 9 | A job with the application's own bindings | PR 126 | Open | Watch |
| 10 | Jobs on a release with its own operations | PR 133; design in PR 127 | **Draft**; builds on 1, 4, 9 and 11 | Watch |
| 11 | More than 30 seconds for a job | PR 124 | Open | Watch |
| 12 | Whether another person is still active | none | Waits for D8 | Watch |
| 13 | Streams that end on shutdown; decisions reused at read gates | PR 122, PR 116 | Open | None; they improve operation |
| 14 | Steadier tests | PR 123 | Open | None; batten's own CI |
| 15 | Published wheels: `novirhyza-batten`, `-local`, `-tether`, `-storage` | batten release | **Not on PyPI** | Quoin's first release, not the first deployment (D9) |
| 16 | A setting for how many entries one agent turn may have in the store. It is 1,000; a full company research turn reaches that | PR 142 | Open | Research |

### UMF, Tether and the platform

| What Quoin needs | State | Needed by |
|---|---|---|
| `umf-core`, `umf-access`, `umf-codegen` 0.10.20 | On PyPI; batten's pin moves in PR 125 | QA |
| `umf-migration-runtime` 0.10.20 | Attached to UMF's GitHub release, not on PyPI. The operator downloads it | QA |
| A UMF install on Lakebase (umf issue 201) | Issue open. The setting that answers it is in UMF 0.10.20, and no install has run on Lakebase with it | QA |
| UMF tables and pgvector in one Lakebase database | **Unproved.** Only the owner of pgvector's functions can close them, and nobody has checked who that is. If it is the platform, document search is left out of the first deployment | QA: document search |
| `novirhiza-tether` 0.3.2 | On PyPI | QA |
| Tether accepts a tool call whose arguments are an empty string | **Not reported to Tether yet.** The [endpoint chosen](#the-model-endpoint) does not need it | Only a Claude endpoint |
| `@tether/client`, `@tether/react`, `@tether/ui` | **Not on npm.** The page Quoin has does not use them; the later web application does | Quoin's first release (ADR-004) |
| `pgserver-pg18` 18.7.0 | On PyPI | QA |

### Quoin's own work

Each of these works on the local host and assumes it.

| What changes | Waits for | Needed by |
|---|---|---|
| The App's entry point: it opens batten's embedded host with Quoin's execution, hook, agent and page. Written for engagement-qa (`databricks.py`), against PR 132. With PR 131 merged in, it served the page, refusals and one agent turn on batten's local imitation of Lakebase. Company research and the topic watch need their parts bound too, and batten refuses to start a release that declares them without | batten 1 and 6 | QA |
| The `attributes` function answers from memory where it can. Batten describes every frame of a turn with it and runs its queries one at a time, so one lookup for each frame can run out of time and leave the attributes out. A session's engagement never changes once it is held, so `about.py` reads it once for each person and session and then remembers it. Written. Without batten 6 the App runs, and its audit record has no attributes | batten 6 | QA: a complete audit record |
| The release declares its entitlements and the engagement each operation is about. Written against PR 132, and batten's preparation script there accepts it. `--people` writes the entitlement rows for the people who will be installed, because the seeded rows name only the fabricated ones | batten 5 | QA: typed refusals |
| The search index has a step that fills it, with the roster's people as readers. Today only the local install does. Without it a search finds nothing; listing and reading documents still work | pgvector, above | QA: document search |
| The jobs' entry point: a script in Quoin's wheel that calls batten's `job_main(bindings)`. Its bindings include `jobs_api` and `jobs_task`, because a schedule starts another job, and on serverless they read `ledger-key` and `host-material` from the secret scope and set `BATTEN_LEDGER_KEY` and `BATTEN_HOST_MATERIAL`, with the App's values | batten 1, 9 and 10 | Watch |
| Scheduled runs use tables only through batten's batch access, in their hooks. In a job the execution's own table port refuses every call, so that no code can name a person and act as them. Written (`collect.py`, `records.py`) against PR 133, and tested on the local host. The four reads they share with people (`get_watch`, `get_finding`, `get_item`, `list_alerts`) stay single commands | batten 4 and 10 | Watch |
| Watch recipients and alert addresses come from the roster | Nothing | Watch |
| A real provider behind `public_web.py` | D3 | Research, Watch |

## Before Deploy

- **Plan reviewed**: read the deployment documents, the migration plan and the output of
  `databricks bundle validate`. The preparation script names each operation nobody may call; compare
  that list with the release.
- **Order of operations**: secrets, stores, tables, App, permission approvals, App again, then the
  jobs. The App never migrates, so a missing schema stops it.
- **Config is complete**: every name in the
  [settings table](runbook.md#settings) has a value. `BATTEN_HOST_MATERIAL` must be the same on every
  instance, or page cursors fail without a clear cause.
- **Access verified**: `lakebase-probe` passes as the provisioning identity. The runtime login
  owns no schema. Each test person has `CAN QUERY` on the endpoint. With the topic watch, the
  App's service principal can start the `run-watch` job and read the secret scope. Batten expects
  `CAN_MANAGE_RUN` to be enough to start it; nobody has checked that on a workspace.
- **The jobs' identity is complete** (topic watch only): the jobs run as the App's own service
  principal; that principal is in `identities.json` with the role `watch_runner`; and
  `tables-migrate --grant-batch` was run once for the App's login. Each is needed, and the release's
  `job: true` replaces none of them.
- **The jobs get both secrets** (topic watch only): the ledger key and the host material, with the
  App's values, from the secret scope and never as task parameters.
- **A new scheduled operation has a name the jobs accept**: lowercase letters, digits and hyphens
  only. Today's three pass, and a unit test checks it. A name with an underscore is refused.
- **The roster and the installed people agree**: the same people are in `identities.json` and
  `people.json`. The runbook has a [check](runbook.md#5-install-the-tables-waits). The release was
  written from that same `people.json`: a person it did not name is `not_entitled` everywhere.
- **Code that writes was read with the row rules beside it**: on Databricks the operation roles decide
  who reaches Quoin's code. Behind it, only UMF's row rules limit a table command, not a role.
- **Data**: fabricated only.

## Validation Gates

| Gate | Must pass before | Check |
|---|---|---|
| Build, types, tests, browser checks | Preparing the release | Quoin's CI on the release commit |
| Every dependency marked QA has landed, or its effect is accepted | Preparing the release | The tables above |
| A schedule can start a run (topic watch only) | Turning the schedules on | The daily job, started by hand, is followed by one `run-watch` run for each running daily watch |
| Documents are the reviewed ones | Deploying | The environment SHA-256 in `app.yaml` equals the one the preparation script printed |
| Schemas installed by the provisioning identity | Deploying | `tables-migrate` printed a head, and it is recorded |
| Every required permission approved | Letting people in | `permissions list --status pending` is empty |
| The deployed App works as a person | Letting people in | `scripts/smoke_workspace.py` ends with status 0 and no `not run` line |
| The audit record survives a restart | Letting people in | [Runbook, after the smoke test](runbook.md#8-check-it) |

## Rollout Stages

| Stage | Deploy action | Exit condition |
|---|---|---|
| 1. engagement-qa, two test people | The runbook, one App instance | All gates pass |
| 2. Company research | A release with the research operations; approve the provider's host | One brief is drafted from real public pages about a subject that is not a client |
| 3. Topic watch | A release with the jobs and the mail channel | One daily firing runs unattended, and an alert arrives once |

Each stage is a new release with its own approvals. Go on only when the stage before it holds.

## Rollback

**Path**: deploy the previous source directory again, with its own environment SHA-256. That works
while the database schema is the one that release expects. A schema change has no reverse
migration, so a release that changes the schema needs a fresh Lakebase branch to fall back on. For the
first deployment, rollback is to stop the App: there is no earlier version and no real data.

| Signal | Threshold | Immediate action |
|---|---|---|
| A person reads something the records do not allow | Once | [Stop the App](runbook.md#someone-saw-what-they-should-not) |
| The App does not start | After one corrected attempt | [The App does not start](runbook.md#the-app-does-not-start) |
| The smoke test reports `FAIL` | Any check | Do not let people in; find the check in the runbook |
| Readiness answers 503 | More than 5 minutes | [Readiness fails](runbook.md#readiness-fails) |
