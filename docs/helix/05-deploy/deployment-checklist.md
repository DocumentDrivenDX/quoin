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

**Status**: Draft, 2026-12-25. Steps 1 to 8 of the runbook ran on the development workspace with one test person, on
batten commit f0aa0984 (the head of batten pull request 296 before its squash merge as e41cd13d; their six lock
files are byte-identical, the run was not repeated on e41cd13d): the App started, readiness and the first page
answered, and one engagement-qa question was answered. What remains is the [second sign-in](#what-the-second-test-person-does) and the recorded run with
both people. A run on 2026-12-25 on batten at ffbec22c (pull request 318) started the App with no certificate
setting and read rows; steps 1 to 6 ran as written, step 7 by a loop script that is not committed, run by the operator who ran the job. A second run the same day did step 7 with the first form of the committed `deploy/job/approve_release.py`, and a third run did it in two runs (a listing that approves nothing, then an approval that needs its count and digest), ran the smoke test with one person's token (9 passed, 0 failed, 2 not run, the agent turn with a tool call among the passed), and found the audit rows from before an App restart still there; "no certificate setting" rests on the deployed file, as the platform does not show a running App's environment. A fourth run the same day rehearsed three updates (code only, a workflow added, a nullable column added) on a throwaway installation; the return to a Lakebase branch and the expiry of an approval were not run ([runbook status](runbook.md)). A second person is still not shown ([runbook status](runbook.md)). [A rehearsal](#what-the-rehearsal-found) on 2026-12-16 ran the runbook on the workspace, before batten's start check.

## Release

- **Component**: Quoin as one Databricks App that embeds the batten host, with fabricated data.
- **Version**: `novirhyza-quoin` 0.1.0a1, in a development workspace. This is not a release:
  [ADR-004](../02-design/adr/ADR-004-own-repository-and-distribution.md) keeps that for a release.
- **Steps**: the [runbook](runbook.md#first-deployment).
- **Smoke test**: `scripts/smoke_workspace.py`.

## Owner decisions

The owner settled D1, D2, D5, D6, D7 and D9 on 2026-12-15, and D10 on 2026-12-25. No decision
holds up the first deployment now; the
[second sign-in](#what-the-second-test-person-does) does. D3, D4 and D8 are still needed for the other
two workflows.

| # | Decision | Recommendation | Until it is made |
|---|---|---|---|
| D1 | Which workflows does the first deployment carry? | **Settled 2026-12-15: engagement-qa only, as a milestone.** The goal stays all three workflows. The packaging is the same for one or three, so the others are added by configuration and the scheduled-job path | Nothing waits |
| D2 | Which model serving endpoint? | **Settled 2026-12-15: any development endpoint that supports tool calls and streaming. Chosen: `databricks-gpt-5-4-mini`**, which the platform provides. See [what was checked](#the-model-endpoint). Each person needs `CAN QUERY` on it, because interactive calls use the person's own token. The topic watch also needs it for the application's identity | Nothing waits |
| D3 | Which research provider? | One service that offers search, filings, a site map and page text from **one host name**, with a key in a header and terms that allow keeping the text. Batten reaches only hosts approved by exact name, so a provider that returns links alone is not enough. Quoin then writes the adapter behind `public_web.py` | No company research, no topic watch |
| D4 | Which mail provider, and from which sender address? | The organization's SMTP relay if the App can reach it, else a mail service with an HTTPS API. For the first run, send only to the two test people | No alerts; findings still show on the page |
| D5 | Which workspace, and who may create an App, a Lakebase project, a secret scope and a service principal there? | **Settled 2026-12-15: the development workspace of batten's live checks**, with a Lakebase project used by Quoin alone. The operator of those checks could create all of these there but a service principal. The App's own principal serves instead | Nothing waits |
| D6 | Who provisions the database, and who approves permission requests? | **Settled 2026-12-15: as in batten's live checks.** The operator's own login provisions and approves. It is not an administrator. The release names an invented author, as theirs did, so this deployment does not show that an author is kept from approving. A release for real use needs two people | Nothing waits |
| D7 | Who are the test people? | **Settled 2026-12-15: the operator, and a second person, named by the owner**, with different access, so that a refusal can be shown on the workspace. They are fixed at install, and the data is invented. Admission by group stays a requirement and waits (FR-19) | The two-person checks wait for the [second sign-in](#what-the-second-test-person-does) |
| D8 | May an application ask whether another person is still admitted? (batten's question to its owner) | Yes, as a yes-or-no answer about a person already on the roster. [ADR-011](../02-design/adr/ADR-011-scheduled-work-uses-batten-drivers.md) requires it of each scheduled run | Every scheduled run fails, so the schedule is not created or resumed |
| D9 | May the first deployment use batten wheels not yet released? | **Settled 2026-12-15: yes, in the development workspace only.** Superseded 2026-12-24: development and CI use the published 0.1.0a5 (`uv.lock` pins it with hashes); the App installs wheels built from batten `main` and declared by hash (ADR-024). Superseded 2026-12-26: development, CI and the App all use the published batten release (0.1.0a7 since 2026-12-28) | Nothing waits |
| D10 | What is the audit record, who reads it, and how long is it kept? | **Settled 2026-12-25: the owner accepted the amended [ADR-010](../02-design/adr/ADR-010-audit-semantics-declared-into-batten-observe.md).** The record is batten's append-only table, and a failed capture refuses the call. For this deployment nothing is deleted, and only the operator reads it, through the reviewed queries run as a job step, deleting the run afterwards. A retention period and wider reading are decided before real client records | Nothing waits for this deployment; real client records wait |

### The model endpoint

Checked on 2026-12-15 from outside the workspace, with the operator's login. Quoin's entry point ran on
batten's local imitation of Lakebase, with fabricated records, and only its model calls went to the
workspace.

| Endpoint | Streamed turn with tool calls | Result |
|---|---|---|
| `databricks-gpt-5-4-mini` | Three turns: a tool without arguments, one with, and several in a row | **Passed, with citations.** The longest took four calls and about 2,100 tokens |
| `databricks-claude-haiku-5-5` | A tool with arguments; a tool without | The first passed. The second stops as `invalid_response`. For a tool without arguments the workspace streams an empty string, and Tether 0.3.2 accepted only JSON. Tether 0.4.0 reads an empty string as no arguments. The endpoint has not been tried again with it |
| `databricks-gemini-3-8-flash` | A tool without arguments | Stops as `invalid_response`; the cause was not looked for |
| `databricks-gpt-5-6-luna` | A tool without arguments | The endpoint refuses tools on this route |

- **`CAN QUERY`**: the operator has it. The second person's is checked when they sign in.
- **Spend limit**: the endpoint has none, and batten's checks did not set one on theirs. The limit is
  batten's own budget for the alias, which refuses calls above it. It is kept in the database,
  so a restart does not reset it. For the first deployment it is 100,000 tokens a day for everyone
  together. Checked with a limit of 15,000, which is less than one call reserves: the turn ended
  `budget_exhausted` and nothing was sent to the endpoint.

### What the second test person does

**Skipped for now.** The owner has said "Skip the two-person checks for now": the first deployment is done and
checked with one person, and nothing in it waits for a second sign-in. The two checks that need a second person
(the refused document and the other person's sessions) are not run on the workspace. The refused-document check
was run on the local host with two fabricated people, a stand-in token verifier and made-up groups; the other
person's sessions check has not been run anywhere. What follows is what to do when the
owner lifts that.

The second person, named by the owner, signs in themselves, at a time the owner arranges. The operator
does not contact them, and no name or address goes into this repository.

1. Before that, the owner says whether they can already sign in to the workspace. Only an administrator
   can add them, and the operator is not one.
2. They sign in on their own machine: `databricks auth login --host <workspace> --profile person-two`.
   They give the operator what the roster needs, the address and user id that
   `databricks current-user me --profile person-two` shows, and confirm `CAN QUERY` with one short call.
3. After the App is deployed, they open its address once and accept the consent page.
4. They run the smoke test with their own token. On separate machines the two checks that need both
   people are `not run`, so each is tried by hand at the same sitting: they ask for the document that
   only the first person may read, and for the first person's session. Nobody passes on a token.

Afterwards they remove the profile with `databricks auth logout --profile person-two --delete`.

### What is created, and removed afterwards

`$NAME` starts with `quoin-test-`. Nothing that exists already is changed. Before creating anything,
list the Apps, Lakebase projects and secret scopes with that prefix. On 2026-12-15 there were none.

| Created | Removed with |
|---|---|
| The Lakebase project, with every schema, approval and audit record in it | `databricks postgres delete-project "projects/$NAME" --purge`. Without `--purge` it can still be restored |
| The App, its service principal, and the bundle's own state folder `.bundle/quoin` in the operator's workspace home | `databricks bundle destroy --var name="$NAME" --var source="$SRC"` |
| The schema and volume that carry files to the database jobs, named after `$NAME` | `databricks volumes delete <catalog>.<schema>.<volume>`, then `databricks schemas delete <catalog>.<schema>` |
| The workspace folder of the database steps' script, `$NAME-steps` | `databricks workspace delete "/Workspace/Users/<you>/$NAME-steps" --recursive` |
| The runs of the database jobs | `databricks jobs delete-run <run id>` for each |
| The secret scope, with two generated values | `databricks secrets delete-scope "$NAME"` |
| The App's source folder in the operator's workspace home | `databricks workspace delete "/Workspace/Users/<you>/$NAME" --recursive` |

Then list the prefix again in each place. Nothing may be left. Save the smoke test's output and what
is wanted of the audit record first, outside this repository.

## What the rehearsal found

On 2026-12-15 a rehearsal deployed engagement-qa to the development workspace, with unmerged batten
branches and temporary changes, and then deleted everything. Sign-in, an answer with
citations, a refused document and an audit record that survives a restart all worked.

| Found | What it means | State |
|---|---|---|
| The table install ended with `outcome-privilege-mismatch`. The platform grants on each new table to its own roles, and UMF accepted named functions but not those grants | The platform's roles keep rights on the tables ([what that accepts](runbook.md#5-install-the-tables)) | Solved in UMF 0.10.21: `deploy/table-configuration.json` names them |
| `stores-migrate` refused pgvector: the platform owns the extension's functions, so nobody else can close them | Every database role can run those functions | Solved: `--platform-extension vector` accepts it. Document search is back in the first release |
| A prepared migration may not carry rows | The fabricated rows cannot come with the model | The deployed model has none, and [an operation](#quoins-own-work) loads them |
| A prepared migration may not have a step that runs outside a transaction | Nothing for Quoin. Its model declares no index, and every step of its plan runs in a transaction. Batten's document store has a plain index on words and none on vectors | Checked against the plan |
| The App did not install from `requirements.txt` on the platform's Python 3.11 | Quoin needed 3.13. Since 2026-12-24 Quoin runs on 3.11 (`requires-python`, the ruff target, CI), the version Databricks Apps runs. The App installs the `requirements.txt` that batten's preparation writes (ADR-024); there is no uv project in the App | `deploy/app.yaml` |
| About five turns wrote 1,269 audit rows | 348 of them were Quoin looking up the session's engagement for every frame. Now it asks once a turn while none is held, and once in all when one is. 513 are batten's own authorization rows | Quoin's part is done |

On 2026-12-16 a second rehearsal followed the runbook on the workspace, on batten main with nothing
changed, and then deleted everything. It had one real person and an invented second one.

| Checked | Result |
|---|---|
| Stores, then tables, then `--grant-batch`; the first and the last also a second time | Passed, with pgvector and the tables in one database. The App's login owns no schema |
| Permissions | 12 requests, all in the runbook's table. The first start was refused until they were approved |
| Fabricated records, loaded twice | 15 records and 2 indexed documents each time |
| Reading and search | The person's one engagement is listed and searched. A document of another engagement and an unknown one are both `not_entitled` |
| The agent | Cited answers, with and without search. Asked for another engagement's document, the tool was refused |
| After a restart | The smoke test passed again, and the audit record had kept the rows from before |

| Found | What it means | State |
|---|---|---|
| A question that read two short documents took 47 seconds; one with a search took 63 | Batten checked the session's engagement at every gate, and each check ran `locate_engagement` as a full call of about 0.2 seconds, one after another. It made 2,764 of 4,343 audit rows in six turns. The test asked for the turn's state every second, which added some | Changed in batten, and in the pin since (dependency 13). On local PostgreSQL behind a relay that adds 1.83 ms to each round trip, as in batten SD-030, a question that searched and read one document took 13 seconds and 5,680 round trips on the old pin, and 4.2 seconds and 1,886 from batten `023b9e0b` on; the current pin measured the same round trips. The third question in the same session took 29 to 36 seconds and 13,100 round trips, and now 5.5 seconds and 2,340: each question in a session still adds about 230. The time on a workspace has not been measured again |
| A database command in a child process cannot sign in | The runbook's recipe was wrong | Corrected |
| Nobody can be added to the tables after the install | The second person must be known before step 3 | In the runbook |

**Not checked:** the checks that need a second real person, the page in a signed-in browser, and any
scheduled job.

## Resources of each operation

Batten compares a tool call with the session's resources only when the operation declares one (batten
PR 146). Checked for every operation of the three workflows:

| Operations | Tied to the session by |
|---|---|
| `list_documents`, `search_documents`, `read_document`, `hold_engagement` | The engagement each declares. A document is first looked up to find its engagement |
| `list_engagements` | Nothing: it lists what the person may read, across engagements. So the agent has it only in a session that holds no engagement, which the page never starts |
| Company research and topic watch tools | No engagement; these records belong to their owner. `about.py` refuses a subject or watch that is not the session's own. `propose_subject` creates one |
| `load_fabricated_records` and the scheduled operations | Not tools. They need their own role and write as the batch role |

A unit test fails when a tool is added that is tied to nothing. Quoin's own route starts each session
about one engagement with batten's `start_session`, and batten refuses a call about another one as
`outside_scope`. It also stops the session when the person loses that engagement: a new turn and a
tool call at once, and a running turn at its first gate one second or more later. The audit record's
`engagement` attribute comes from a row that a person can add to a session of their own, so it can name
an engagement the session was not started about. That opens no document; see the known limit in
[ADR-006](../02-design/adr/ADR-006-engagement-entitlements-and-access-table.md).

## Dependencies

State on 2026-12-18. "QA" marks what a deployment of engagement-qa alone needs; "Watch" is the topic
watch. "In the pin" means that the batten release in `pyproject.toml` has it.

### Batten

| # | What Quoin needs | batten record | State | Needed by |
|---|---|---|---|---|
| 1 | An application's own operations on the Databricks hosts, with the application's execution | PR 130 (SD-012) | In the pin | QA |
| 2 | UMF tables on Databricks, with a command that prepares their install and lists for what Lakebase owns | PR 119, PR 125, PR 165 | In the pin. Rehearsed by batten on Lakebase with empty tables and no App | QA |
| 3 | pgvector beside UMF tables in one Lakebase database | batten hosting guide, "Install UMF tables" | In the pin. Rehearsed as above | Document search |
| 4 | Batch access to tables | PR 114, PR 128 | In the pin | QA, for access records and the loader. Watch |
| 5 | Resource entitlements, and their check at each agent gate, on Databricks too | PR 111, PR 113, PR 132 | In the pin | QA |
| 6 | Facts and attributes that read as the session's person | PR 131 | In the pin | QA |
| 7 | Jobs on a release with its own operations, with the application's bindings and more than 30 seconds | PR 124, PR 126, PR 133 | In the pin | Watch |
| 8 | A setting for how many entries one agent turn may have in the store | PR 142 | In the pin: 2,000 by default, 100 to 10,000 when the agent binding sets `client_limits.max_lookup_entries`, which the embedded host reaches through `AgentOperator`. `databricks.py` sets 2,000 for a release with company-research and keeps 1,000 otherwise | Research |
| 9 | Whether another person is still admitted | PR 144, PR 160 | In the pin. The question tells a job whether one person is on the roster the deployment was prepared with (and invitations, not live workspace membership), and which roles they hold; no name or address, and no way to list people. Quoin's jobs ask through one place (`collect.Admission`), every time. The approval of the roster lookup is the only switch and carries D8: while it is not approved every run fails with batten's code, and revoking it stops scheduled work visibly. The entry point, `jobs.py`, is written and tested on the local host, not on a workspace | Watch. Not QA: it has no scheduled run |
| 10 | Table upgrades on Databricks | PR 161, for the upgrade files | In the pin. Not rehearsed by Quoin | The second release. Not the first: it installs |
| 11 | Published wheels: `novirhyza-batten`, `-local`, `-tether`, `-storage` | batten release | **On PyPI at 0.1.0a7** (not `-lintel`, which Quoin does not use and which cannot install until `lintel-api` 0.1.0a8 is published); Quoin pins 0.1.0a7 from there since 2026-12-28 (0.1.0a6 from 2026-12-26, 0.1.0a5 from 2026-12-24) | Nothing waits |
| 12 | Admission by group (FR-19), and people added after the install | SD-022 (proposed), PR 193, PR 198, PR 204, PR 205 | In the pin, also for a release that declares agents and serves UMF tables, as Quoin's does. With UMF tables a group admits only the people the operator has added, one at a time, with `tables-migrate --add-person`, and the host reads them when it starts. The start is refused unless the stores binding lists audit and identity. Not configured or rehearsed by Quoin; not run on a workspace | Not the first deployment: its two people are fixed at install |
| 13 | Fewer database round trips in a turn: an allowed answer about the session's engagement used again for less than one second in a running turn; no liveness query on a store connection used in the last five seconds; one recorded check for one read-back of a session, with Tether 0.4.1 | PR 169, PR 171, PR 180, PR 195 | In the pin. Not run on a workspace | QA: a question takes less time |
| 14 | Batten's start check for the module lock and the declared application wheel (ADR-023, ADR-024; batten PR 298) | batten `main`; **in 0.1.0a6 on PyPI** (not in 0.1.0a5) | **In batten `main`; Quoin deploys on it.** The `databricks-apps` lock holds the Tether serving closure, the host admits batten's four wheels and one application wheel declared by hash, and the preparation writes the hash-pinned `requirements.txt`. Quoin passes `--wheels`, downloads the four batten wheels from PyPI (0.1.0a7), and has no `deploy/pyproject.toml`. Rehearsed on the development workspace 2026-12-24: start check passed, an undeclared package was refused | Everything on Databricks. **Done 2026-12-26:** the pins moved to 0.1.0a6 (the `constraint-dependencies` needed no change, as 0.1.0a6 changed no version) and to 0.1.0a7 on 2026-12-28 (no change either) and the runbook (step 2) downloads the four wheels from PyPI into `wheels/`; `--wheels` takes all five from that directory |

### UMF, Tether and the platform

| What Quoin needs | State | Needed by |
|---|---|---|
| `umf-core`, `umf-access`, `umf-codegen` 0.10.24 | On PyPI; in the pin | QA |
| `umf-migration-runtime` 0.10.24 | Attached to UMF's GitHub release `umf-v0.10.24` (`umf-v0.10.21` is gone), not on PyPI. The operator downloads it. Batten's operator profile locks it (ADR-025); the operator venv of [step 3](runbook.md#3-prepare-and-review-the-deployment-documents) installs it | QA |
| Shared roles: one role owns the person side of the tables, and a person is known by a signed identity | Resumed by the owner on 2026-12-21 (batten SD-035). Built and released in UMF 0.10.24 and served by batten's Databricks host; run once on the development workspace with one person. The runbook has [its steps](runbook.md#the-shared-person-role); they have not been run. **Quoin's own model uses `currentPrincipal`, which the first shared release refuses**, so Quoin installs per person until UMF has group rules for it (batten SD-035 slice 7) | Not the first deployment of Quoin; a release without group rules |
| `novirhiza-tether` 0.4.2 | On PyPI; in the pin | QA |
| Tether accepts a tool call whose arguments are an empty string | Since Tether 0.4.0. The [endpoint chosen](#the-model-endpoint) does not need it | Only a Claude endpoint |
| `@tether/client`, `@tether/react`, `@tether/ui` | **Not on npm.** The page Quoin has does not use them; the later web application does | Quoin's first release (ADR-004) |
| `pgserver-pg18` 18.7.0 | On PyPI | QA |

### Quoin's own work

Each of these works on the local host and assumes it.

| What changes | Waits for | Needed by |
|---|---|---|
| The App's entry point: it opens batten's embedded host with Quoin's execution, hook, agent and page. Binds engagement-qa and, when the release declares it, company-research, which needs a research provider's transport: batten does not start a release that declares the public-web connection unbound, so `databricks.py` refuses such a release at start in words, and `release.py` will not build one while the provider host is the placeholder (except `--fabricated`, for a test deployment, whose entry point binds the fabricated provider with the public-only address policy; a real release with no provider configured is refused at start). Engagement-qa alone is unaffected. It served the page, refusals and one agent turn on batten's local imitation of Lakebase. The topic watch needs its parts bound too (mail channel, jobs entry point), and batten refuses to start a release that declares them without | Nothing | QA |
| The `attributes` function answers from memory where it can. Batten describes every frame of a turn with it and runs its queries one at a time, so one lookup for each frame can run out of time and leave the attributes out. A session's engagement never changes once it is held, so `about.py` reads it once for each person and session and then remembers it. Written | Nothing | QA: a complete audit record |
| The release declares its entitlements and the engagement each operation is about. Written, and batten's preparation script accepts it. The deployed model has no rows | Nothing | QA: typed refusals |
| The fabricated records are loaded by an operation, `load_fabricated_records`, which only a release written with `--fabricated` has. It needs the role `loader` and two approvals beyond those of engagement-qa, writes as the batch role, gives the rows to the people who are installed, and can be repeated. Written and tested on the local host and on batten's local imitation of Lakebase | Nothing | QA: something to ask about |
| The same operation fills the search index when the release has document search. The index names no reader; the row rules decide | Nothing | Document search |
| Who may read an engagement can change while the App runs (`access.py`): an operation for the role `access_admin`, and one that writes a person's own access records when they open the page. They add twelve approvals to engagement-qa, and new table commands. An exclusion works. A team is refused, because the host cannot list a group's members. Tested on the local host, not on a workspace | Batten's directory, for teams. A first `manage` row in a deployment with real records has no way in yet | QA, for exclusions |
| The session is pinned to its engagement with batten's `start_session` (`sessions.py`). Written, and tested on the local host | Nothing | QA |
| The jobs' entry point (`jobs.py`, script `novirhyza-quoin-job`): calls batten's `job_main(bindings)` with the App's own bindings builder (`databricks.bindings`) plus `jobs_api`, a task binding that makes no definitions, and the secrets for the mail channel. It refuses plainly when a setting or a secret is missing, and when the research host is still the placeholder. The ledger key and host material come from the environment or from the secret scope (`ledger-key`, `host-material`); the other settings come from `quoin-settings.json` in the deployment folder. Written and tested on the local host, not on a workspace | D3, D4 and batten 9 | Watch |
| Scheduled runs use tables only through batten's batch access, in their hooks. In a job the execution's own table port refuses every call, so that no code can name a person and act as them. Written (`collect.py`, `records.py`), and tested on the local host. The four reads they share with people (`get_watch`, `get_finding`, `get_item`, `list_alerts`) stay single commands | Nothing | Watch |
| Watch recipients and alert addresses come from the roster | Nothing | Watch |
| A real provider behind `public_web.py` | D3 | Research, Watch |

## Before Deploy

- **Plan reviewed**: read the deployment documents, the migration plan and the output of
  `databricks bundle validate`. The preparation script names each operation nobody may call; compare
  that list with the release.
- **Order of operations**: secrets, stores, tables, App, permission approvals, App again, the
  fabricated records, then the jobs. The App never migrates, so a missing schema stops it.
- **Config is complete**: every name in the
  [settings table](runbook.md#settings) has a value. `BATTEN_HOST_MATERIAL` must be the same on every
  instance, or page cursors fail without a clear cause.
- **Access verified**: `stores-migrate` connected as the provisioning identity. The runtime login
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
  `people.json`. The runbook has a [check](runbook.md#5-install-the-tables). They are installed
  before the fabricated records are loaded: a person who was not is `not_entitled` everywhere.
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
| The deployed App works as a person | Letting people in | `scripts/smoke_workspace.py` ends with status 0 and no `not run` line, or the two checks that need both people were tried by hand |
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
