---
ddx:
  id: quoin.standing-operations
  type: runbook
  activity: deploy
  authoring:
    home: repo
  links:
    - id: quoin.runbook
      kind: informed_by
    - id: quoin.deployment-checklist
      kind: informed_by
---

# Runbook: operating a Quoin deployment that stays up

**Status**: Draft, 2026-12-25. Written from the code and the [first-deployment runbook](runbook.md), not from a
run: nothing here has been executed on a workspace. It is written to be rehearsed in the next workspace sitting
by someone other than its author. Each step carries one of two marks:

- **[read]**: the command, name or behaviour is in this repository's code or runbook, and the line says where.
- **[unverified]**: not found in the code, or a command of the platform or of batten that was not run. Run it
  once, with `--help` first where it is a command, and correct this page afterwards.

A step with neither mark is plain work with no claim in it. Pending owner decisions stay open here: who is on call,
which research provider and mail channel, and whether a scheduled run may ask if its owner is still admitted.
Nothing below depends on them.

Every command uses the variables of the [first deployment](runbook.md#first-deployment): `NAME`, `SRC`, `REL`,
`BATTEN`, `BATTEN_COMMIT`, `DATABRICKS_CONFIG_PROFILE`. Keep one dated copy of each release's `$SRC` and `$REL` outside the Git
checkout (`~/quoin-releases/<date>-<commit>/`): going back to a release needs its own folder, with its own
digest. Nothing about a real workspace is written in this repository; keep addresses, ids and tokens in the
operator's own notes.

## 1. Roles

| Role | Who | Must be able to | Must not |
|---|---|---|---|
| Operator | One named person | Run `databricks` against the workspace; `CAN MANAGE` on the App **[unverified]**; deploy ([step 6](runbook.md#6-deploy-the-app)); submit the database jobs as the provisioning identity ([steps 4 and 5](runbook.md#4-provision-the-stores)); create the Lakebase branch of [section 3](#3-upgrading-the-tables) **[unverified]**; hold the release folders | Approve a request of a release they wrote |
| Approver | One named person who is **not** an author of the release | Run `permissions list`, `approve` and `revoke` ([step 7](runbook.md#7-approve-the-permissions)): a database role that step 4 gave a `--login` **[read]**: runbook step 4, and the ledger key, which is `READ` on the secret scope **[unverified]** | Be listed in `BATTEN_MANIFEST_AUTHORS` |
| Second approver | Another person, also not an author | The same as the approver | |
| On call | One named person; no rotation | Read the App's log (`databricks apps logs`), restart the App, and reach the operator | |

1. Write the names, and how to reach each, in the operator's own notes, outside this repository.
2. Give the release's real authors to `scripts/prepare_app_yaml.py` (`--author user:<workspace user name>`, once for
   each, the name exactly as the workspace reports it), which writes them into `app.yaml`
   ([runbook step 3](runbook.md#3-prepare-and-review-the-deployment-documents), item 5); never edit the line by
   hand. The App and the jobs refuse to start without the authors or the script's `--no-authors --settings` statement; a job gets the authors from `job-definitions --setting BATTEN_MANIFEST_AUTHORS=...`.
   The first deployment used an invented author, so nothing showed that an author is kept from approving; with real
   ones, check it once: have an author run `permissions approve` for a pending request and expect a refusal
   **[unverified]**.
3. **A request that names a secret needs two approvers** **[read]**: runbook step 7. How the second approval is
   given (the second approver runs `approve` on the same request id) **[unverified]**. Before a release that asks
   for one, name the second approver.
4. Each person who signs in also needs `CAN QUERY` on the model endpoint **[read]**: runbook step 1.4. The App's
   service principal needs it too once scheduled work exists. A job needs `servicePrincipal.user` on that
   principal for whoever creates it, `CAN_MANAGE_RUN` on `run-watch` for the principal, and `READ` on the secret
   scope **[read]**: runbook step 9, where the second is marked as never checked.

## 2. Updating the application

Every change of Quoin is a new wheel, and a new wheel is a new environment digest. The host refuses documents
whose digest differs from `BATTEN_ENVIRONMENT_SHA256`.

### 2.1 Only Quoin changed

1. Check out the release commit with its CI green. Whether the tables change is decided by one rule, and by
   nothing you can read in the diff: after the preparation (step 4 below), build the upgrade as in
   [section 3](#3-upgrading-the-tables), step 4, and read `steps` in `migration-next.json`. Empty means no table
   upgrade (what `tables-prepare` writes for an unchanged model is **[unverified]**: note it at the first
   rehearsal). Not empty means section 3, from its step 1, **before** step 9 below. The model's source is generated
   into `src/novirhyza_quoin/models/quoin.umf.json`, so a diff of `model.py` alone would miss it: do not use a diff
   as the rule.
2. Keep batten's four wheels. Replace only Quoin's, then build the new one:

   ```sh
   rm -f "$SRC"/wheels/novirhyza_quoin-*.whl
   uv build --wheel --out-dir "$SRC/wheels"; rm -f "$SRC/wheels/.gitignore"
   ls "$SRC/wheels"
   ```

   `ls` must list exactly five wheels: batten's four and one of Quoin's. Remove `.gitignore` as in runbook step 2: it
   makes `databricks sync` leave the wheels out without a word **[read]**: runbook step 2.
3. Write the release documents again (runbook step 2.5), copy `quoin.bab` and `page` into `$SRC`.
4. Prepare again (runbook step 3.3): install the new Quoin wheel into the preparation venv, run the preparation
   script, and record the digest it prints. `--operator-install` writes `operator-requirements.txt` again; it
   holds batten's wheels only, so it should be byte-for-byte the same as before **[unverified]**: compare it with the
   previous release's copy. The operator venv needs no rebuild when it is.
5. Put the digest into `$SRC/app.yaml`, as `BATTEN_ENVIRONMENT_SHA256`. Nothing else in the file changes.
6. Review the documents the preparation wrote, as at the first deployment. Compare them with the previous
   release's `$SRC/deployment` and read each line that differs: it must be the Quoin wheel's version and hash,
   and nothing more, unless the change meant more.
7. Upload and compare the folder with the source. The host cannot see code that ran at install time from another
   file, so this is the one check there is **[read]**: runbook step 6:

   ```sh
   WS=/Workspace/Users/<you>/$NAME
   databricks sync "$SRC" "$WS" --full
   databricks workspace export-dir "$WS" "$REL/uploaded" --overwrite
   diff -r "$SRC" "$REL/uploaded" && echo identical
   ```

   `export-dir` and the `diff` are **[unverified]**: `sync` ignores what `.gitignore` names and removes nothing, so a
   difference may be a file that is not meant to be there. List each one; deleting a stale file in the workspace
   folder is by hand. Do not deploy while a difference is unexplained.
8. Tell the people: a deploy restarts the App, and turns that were running become `interrupted`; people can
   continue them **[read]**: runbook, "Readiness fails". Choose a quiet hour.
9. Deploy:

   ```sh
   databricks apps deploy "$NAME" --source-code-path "$WS"
   databricks apps logs "$NAME" --tail-lines 100
   ```

10. If the log names a pending permission, the App stops by design **[read]**: runbook step 6. List what is pending and
    approve it as the approver, only what [the table in step 7](runbook.md#7-approve-the-permissions) lists; report
    anything else to the owner and approve nothing:

    ```sh
    python -P -m batten.hosting.databricks permissions list --status pending
    ```

    A new wheel usually asks for none; whether it does is **[unverified]**. Deploy again when none is pending.
11. Smoke test with the tokens of two people, as runbook step 8.3, and check readiness:
    `python3 scripts/check_ready.py https://<the App's address> --profile <profile>`. The release is done when
    readiness says `ready` and the smoke test ends with status 0.
12. If it fails, go back: [Rollback](runbook.md#rollback-and-recovery) says deploy the previous release's `$SRC` when
    the tables did not change. Keep the failed release's folder for the issue.

### 2.2 Batten changed

A new batten changes the host, the operator commands and perhaps UMF. It needs a batten release at a pinned
version, and the owner's word that this release is the one to deploy. Everything in 2.1 applies, and in addition:

1. Move batten's one `rev` in `pyproject.toml` (the four sources), `uv.lock` and the constraints the
   preparation uses together, as item 2 says; from a release on PyPI, the `==` pins instead. Never one alone **[read]**: AGENTS.md. This is a change to the repository with its own review.
2. Name the new batten commit as the one `rev` of the four sources in `pyproject.toml`, run `uv lock` and copy the constraints
   (the comment above them says how); `BATTEN_COMMIT` is read from there. Check it out in `$BATTEN` (the variables of the runbook's first
   deployment), then rebuild batten's four wheels from it as runbook step 2 does; from a release on PyPI, download them
   instead. They change, so `operator-requirements.txt` changes too. Never build them from any other commit than the
   one named, and write the commit in the release folder's notes.
3. Rebuild **both** venvs of runbook step 3 (preparation and operator), and copy the new `operator-requirements.txt`,
   `wheels/` and the runtime wheel to the step's volume again (runbook, "Running a database step inside the
   workspace"). The step job installs exactly the operator file.
4. Expect new permission requests more often than in 2.1: approve only what the runbook table lists.
5. Read batten's release notes for a table upgrade (UMF may ask for one) **[unverified]**: its hosting guide, "Upgrade UMF
   tables". If it does, run section 3 before the deploy.
6. Expect every digest to change. If batten has changed its start line (its design record SD-038), `app.yaml`'s `command`
   changes with it: that is a separate change, made by whoever owns the deployment steps, not here.

## 3. Upgrading the tables

**Never rehearsed: any table upgrade, and returning to a branch.** Both are marked below. The first time, do it on
a deployment that holds fabricated data only, and write down what was different.

1. Name the branch for the upgrade and note the release it protects:

   ```sh
   BRANCH=pre-upgrade-<date>
   databricks postgres create-branch "projects/$NAME" "$BRANCH" --help
   ```

   The creation of a Lakebase branch from `production` is **[unverified]**: read the help for the arguments (a
   source branch, and whether the branch expires: it must not, until the upgrade is accepted). Then create it, and list
   it: `databricks postgres list-branches "projects/$NAME"` **[unverified]**.
2. Stop the App, so that nothing writes while the branch is taken and the tables change:
   `databricks apps stop "$NAME"`. Pause scheduled jobs in the workspace if any exist. Keep it stopped until step 8.
3. Record the head of the last install or upgrade. It is in the operator's notes from then (runbook step 5: "Record
   the `head` it prints") **[read]**: runbook step 5. If it is not, `tables-migrate --plan` prints it **[read]**: runbook,
   Routine Operations.
4. Prepare the upgrade **on your Mac**, in the operator venv, with the previous model and migration. Give a
   new `--migration-id`; read the options with `--help` first, since the form of the previous-model file is not in
   this repository **[unverified]**:

   ```sh
   export BATTEN_ENVIRONMENT_SHA256=<the new digest> BATTEN_POSTGRES_RESOURCE=postgres:quoin
   "$REL/operator/bin/python" -P -m batten.hosting.databricks tables-prepare "$SRC/quoin.bab" "$SRC/deployment" \
     --configuration "$REL/table-configuration.json" \
     --previous-model <the previous model> --previous-migration "$REL/migration.json" --migration-id <new id> \
     --prepared-migration "$REL/migration-next.json" --binding "$REL/binding-next.json"
   ```

   The option names `--previous-model`, `--previous-migration`, `--migration-id` are **[read]**: runbook, Routine
   Operations. Read `migration-next.json`: `steps` is the SQL that will run. Stop here if it drops or empties a table
   that holds data worth keeping.
5. Copy `migration-next.json`, `binding-next.json` and the new `deployment/` to the step's volume.
6. Run, as the provisioning identity, in the workspace job ([how](runbook.md#running-a-database-step-inside-the-workspace)).
   First the plan, which prints the head; it must equal the one of step 3:

   ```sh
   python -P -m batten.hosting.databricks tables-migrate quoin.bab deployment --login <app role> \
     --prepared-migration migration-next.json --artifact-sha256 <sha> \
     --binding binding-next.json --binding-sha256 <sha> --plan
   ```

   Then the upgrade, with the same hashes taken from the reviewed files, not from the copies **[read]**: runbook step 5:

   ```sh
   python -P -m batten.hosting.databricks tables-migrate quoin.bab deployment --login <app role> \
     --prepared-migration migration-next.json --artifact-sha256 <sha> \
     --binding binding-next.json --binding-sha256 <sha> --approve-digest <plan digest> \
     --expected-head <the head of step 3>
   ```

   It prints a new head; **record it** and keep `migration-next.json` as the next `--previous-migration`. If an
   answer is lost, the retry takes `--expected-replay-head` **[read]**: runbook step 5. Whether `--plan` and `--approve-digest`
   are given together like this is **[unverified]**: batten's hosting guide has the exact form.
7. Run `--grant-batch` again, alone, as in runbook step 5: repeating it is safe **[read]**: runbook step 5. Whether an
   upgrade needs it is **[unverified]**.
8. Deploy the new release as in [section 2.1](#21-only-quoin-changed) from step 5 on, then start the App.

**Check afterwards**

1. The log shows no `tables are not installed`, and readiness says `ready` (`scripts/check_ready.py`).
2. The new head is the one the command printed and is recorded.
3. The smoke test passes with two people. Each of them still reads what they read before and the second is
   still refused the document they were refused. A person's rows that vanished means stop **[read]**: smoke test.
4. Row counts of the tables that held data are not smaller than before:

   ```sql
   SELECT count(*) FROM quoin_app.entitlements;
   SELECT count(*) FROM quoin_app.documents;
   SELECT count(*) FROM batten_store.audit_events;
   ```

   `quoin_app.entitlements` is named in runbook, Alert Triage. The other two names are **[read]**: `RECORDS` in `model.py`
   (`documents`) and the runbook's audit query. Take the same counts before step 2 and compare.
5. Keep the branch until the release has run for a day, then delete it **[unverified]**:
   `databricks postgres delete-branch "projects/$NAME/branches/$BRANCH"`.

**Going back to the branch.** Never tried; there is no reverse migration **[read]**: runbook, Rollback and Recovery. The
procedure below is what to try, in the order to try it, on a deployment with fabricated data first:

1. Stop the App and pause jobs.
2. Decide how Lakebase returns to a branch: restore `production` from `$BRANCH`, or point the App at the branch. Read the
   Lakebase documentation and `databricks postgres --help` for the commands **[unverified]**. Pointing the App at the branch
   changes `ENDPOINT_NAME` and the database resource, and batten's database roles are shared by every database of a
   branch, so the roles must also be right on the branch **[unverified]**.
3. Deploy the **previous** release's `$SRC` (its own digest), approve what is pending, run the smoke test.
4. Compare the row counts of the check above with those taken before the upgrade.
5. Record what happened on this page.

## 4. Adding and removing a person

On the first deployment the people are fixed by the install. A person added later takes five steps over two
privileged identities, a restart and a command Quoin has not run. `scripts/person.py` does the steps that can be
written down and prints each one before it runs it.

**Before you run it.** These cannot be done by the script, or are the owner's:

1. A workspace administrator adds the person to the workspace, and the operator reads their workspace **user id**
   (a number) from the administrator. The workspace id is already in `$REL/identities.json`, as the part after `@`
   of each `subject` **[read]**: `deploy/identities.example.json`. The user id is **[unverified]** to be the form the
   binding wants; compare it with an existing person's `subject`.
2. Decide the group. `--group` is passed to `tables-migrate --add-person` as given, and takes a name from the model's
   `groupRoles` **[read]**: `model.py`, and batten's hosting guide, "Add a person to installed tables": `harbor_team`
   or `meadow_team`, whose database roles are `quoin_<group>`. It is not a database role such as `quoin_analyst`. On
   a deployment it gives access to nothing (see [what the person can reach](#what-the-person-can-and-cannot-reach-afterwards)),
   so the choice changes nothing a person sees today.
3. Have the files of the first deployment in place: `$REL/identities.json`, `$REL/capabilities.json`,
   `$REL/data-binding.json`, `$REL/prep-venv`, the `$SRC` folder, `$BATTEN`, a volume and a step script as in
   [Running a database step inside the workspace](runbook.md#running-a-database-step-inside-the-workspace).

**Dry run first.** It prints every command and every change of a file, and runs or changes nothing, not even
a call to the workspace:

```sh
export NAME=<name> SRC=<..> REL=<..> BATTEN=<..> QUOIN_MODEL_ENDPOINT=<endpoint> DATABRICKS_CONFIG_PROFILE=<profile>
python3 scripts/person.py add --email <person> --user-id <id> --group <group> \
  --app-role <the App's application id> --volume /Volumes/<catalog>/<schema>/<volume>/<folder> \
  --workspace-path /Workspace/Users/<you>/$NAME --steps-path /Workspace/Users/<you>/$NAME-steps/step.py --dry-run
```

Read the output against the runbook. Add `--admin-profile <profile>` when a different profile may change the model
endpoint's permissions, `--role loader` or `--role access_admin` (repeat; the default is `member`) for the roles of
`identities.json`, `--jobs` when the release has scheduled jobs, `--workspace-id` when the roster does not show one.

**Run it** by leaving `--dry-run` out. The steps, in order:

| # | Step | Identity | Mark |
|---|---|---|---|
| 1 | `CAN_QUERY` on the model endpoint, by `databricks permissions update serving-endpoints <id>` | an administrator's profile | **[unverified]** |
| 2 | Add the person and their roles to `$REL/identities.json` | the operator, on their Mac | **[read]**: roster shape of `deploy/identities.example.json` |
| 3 | Prepare again; the script reads the new digest from the line of the output that names the environment SHA-256 | the operator | **[unverified]**: the output's format; if it cannot find one digest it stops and asks for `--digest` |
| 4 | Put the digest into `$SRC/app.yaml` | the operator | **[read]** |
| 5 | Copy `deployment/` to the volume | the operator | **[unverified]** |
| 6 | Submit the one-time job that runs `tables-migrate --add-person <email> --user-id <id> --group <group>` | the provisioning identity | **[unverified]**: never run |
| 7 | Remove `add-person.json` (it names the person) from the volume | the operator | **[unverified]** |
| 8 | Sync, compare with `$SRC`, deploy, print the log | the operator | as [2.1](#21-only-quoin-changed) |
| 9 | Print what is left by hand | | |

**The step script and its settings.** Step 6 runs `deploy/job/step.py`, set up as in
[Running a database step inside the workspace](runbook.md#running-a-database-step-inside-the-workspace). Its settings
are the one form of Quoin's in-workspace steps, documented key by key in the runbook's
[The settings of a step](runbook.md#the-settings-of-a-step). `person.py` writes that form and no other
(`add-person.json`, in the volume's folder) and submits the job with its path as the only parameter; the dry run prints
both. It takes `endpoint`, `host` and, when set, `database` from `settings` of `$REL/data-binding.json`, which is the
per-person binding, and writes `args` for `tables-migrate --add-person`, with `BATTEN_ENVIRONMENT_SHA256` and
`BATTEN_POSTGRES_RESOURCE` in `env`. The step script's default credential variable
(`BATTEN_PROVISION_DATABASE_URL`) is the one this step uses. The volume's folder must hold what the runbook lists,
and `person.py` refreshes only `deployment/` in it. The file holds no secret, but it holds the person's address: it
stays in the volume's folder after a failed run until the operator removes it
(`databricks fs rm dbfs:<volume folder>/add-person.json`), and step 7 removes it once the run has succeeded.

**Not covered: a shared-role installation.** The script reads the binding **before step 1**. If `data-binding.json` is
the shared person role binding (it has no `settings.endpoint` and `settings.host`), it stops at once, exit status 2,
with a message that says so, and has changed nothing. Adding a person on the shared person role has no command
(runbook, Routine Operations); this script does not cover it.

**Exit status.** 0: every step done (or a dry run complete). 1: a step failed. 2: the arguments, the environment or the
binding were refused before anything ran. **10: the run paused after step 6 and is not a success.** Anything that runs the
script must treat 10 as "not finished".

**The pause after step 6.** Step 6 submits the job with `--no-wait` and the script stops with status 10, because its result is
not known: the job has one attempt, and when the step stops on the wrong architecture (`wrong architecture`, exit 3) nothing was done and the step is run again.

1. The run id is in the output of `databricks jobs submit` above the message.
2. Read the result: `databricks jobs get-run <run id>` gives the task run id, then
   `databricks jobs get-run-output <task run id>`. The job has one attempt and nothing repeats it.
3. Success is one JSON line from `tables-migrate` whose `status` is `added`, `unchanged` or `repaired`.
4. State at the pause: the App is **not** redeployed, so nobody has new access in the App. The endpoint grant is made;
   `identities.json`, `app.yaml` and the volume's `deployment/` hold the new person.
5. After a success, continue with `--from-step 7`.
6. If the job did not succeed, **do not continue**. Read the error, fix it and run `--from-step 6 --digest <the
   BATTEN_ENVIRONMENT_SHA256 now in app.yaml>` again, or run `person.py remove` for that person to take the roster back
   (the endpoint grant stays until a workspace administrator removes it).

After a failure the script stops, prints which steps are done, and says which `--from-step` to use. Steps 2 and 4
can be repeated; the script then skips a roster entry that is already there. Repeating step 6 is harmless as far as batten goes: for a person already there it answers `unchanged` **[read]**: batten's
`_people.py`, `add_person`; the run itself, on a workspace, is **[unverified]**.

The script takes no secret as an argument or from a file. A token in the environment reaches only the commands
it belongs to, and the script replaces any value of such a variable, and anything shaped like a token, with
`***` in what it prints.

**By hand after it** (the script says so too):

1. The person opens the App once and consents to its scopes **[read]**: runbook step 8.1.
2. List pending permissions. Approve only what the runbook table lists; adding a person is not expected to
   ask for any **[unverified]**.
3. The person runs `python3 scripts/check_ready.py https://<the App's address> --profile <their profile>` once: `ready`.

**What the person can and cannot reach afterwards.**

Access to engagements comes only from entitlement rows **[read]**: `model.py`, `access.py`, `seed.py`. About today's
code, as a fact:

- `--add-person` can never give someone one of the fabricated seats. A person added later gets a database role of their own,
  `quoin_u<their user id>` (batten's hosting guide), and none of the four seats' names, `quoin_lead`, `quoin_analyst`,
  `quoin_reviewer` and `quoin_guest`, is ever theirs.
- On a deployment only the people named in `people.json` **at install** see anything, each holding one seat **[read]**:
  `fabricated.py` writes rows only for the seats the host's people list names, and `seed.py` holds the rows:

  | Seat | What it sees |
  |---|---|
  | `lead` | both engagements, all three documents, and `manage` on both |
  | `analyst` | the harbor engagement and its two documents; excluded from the meadow engagement |
  | `reviewer` | the harbor engagement's plan; refused its cost summary |
  | `guest` | nothing |

- A person added later reads nothing. Access can be allowed only to a team: `change_access` adds an allowance
  for a team and an exclusion for a person (`_Change.effect` in `access.py`), and the Databricks host knows no team
  (`team_not_known`). Running the loader again, with any key, does not help: its rows are for the seats only, each under
  its own key.
- What follows: everyone who is to read anything on a deployment must be in `people.json` before the install, and
  the two-person smoke test is met by one person in the seat `lead` or `analyst` and another in `reviewer`. Adding a
  person afterwards gives them sign-in, the page, readiness and the model, and no record. Whether Quoin should
  allow access for a single person is with the owner and not decided; nothing here assumes either answer.
- They also cannot load records (`loader`), change who may read (`access_admin` and a `manage` row) or approve a
  permission, unless given those roles; and they never see another person's own records.

**Removing a person**

```sh
python3 scripts/person.py remove --email <person> --dry-run
python3 scripts/person.py remove --email <person>
```

It takes them out of `identities.json` and every role, prepares, writes the digest, and deploys. They cannot
sign in afterwards. They stay in the tables' list of people, so the check of runbook step 5 names them; that is
expected. What stays, each one on purpose or for want of a command:

1. Their `CAN QUERY` on the model endpoint: a workspace administrator removes it.
2. Their entitlement rows. They cannot use them without signing in.
3. Their database role, `quoin_u<user id>` if `--add-person` made one, or their seat's role if they were installed.
   I found no batten command that removes a role **[unverified]**, and none is run here.
4. When the stores binding lists `identity` (the [shared person role](runbook.md#the-shared-person-role)), the pin of
   their login to their user id. It stays until `person-release` is run, as the provisioning identity, in the
   workspace job **[read]**: batten's `_person_cli.py`; the exact form is **[unverified]** against a workspace:

   ```sh
   python -P -m batten.hosting.databricks person-release quoin.bab deployment <their address>             # shows the pin
   python -P -m batten.hosting.databricks person-release quoin.bab deployment <their address> --user-id <id>  # deletes it
   ```

   Without releasing it, the same address cannot be bound to another user id later.

If they were the only holder of `loader` or `access_admin`, say so to the owner first.

## 5. The approval calendar

Approvals for outside hosts, credentials and scheduled runs end after 90 days **[read]**: runbook step 7. Those are the requests
`egress/host/*`, the credentials, and `jobs/run-as/*` of the table there.

1. At each approval, write the date, the request id and the date 90 days on in the operator's calendar, with two
   reminders: 14 days and 3 days before. This does not depend on any command.
2. To list what is approved and until when, in the operator venv, as the approver, with the ledger key and
   their own database URL as in runbook step 7:

   ```sh
   python -P -m batten.hosting.databricks permissions list
   ```

   `--status approved`, and whether the list shows an end date, are **[unverified]**: read `permissions list --help`.
   If no date is shown, the calendar of step 1 is the only record.
3. Renew **before** the date: the approver runs `permissions approve` for the renewed request as in
   step 7, and deploys again when none is pending **[read]**: runbook step 7. How a request is renewed rather than made
   anew (an expired approval comes back as pending, or must be approved again from `approved`) is **[unverified]**.
   Rehearse the renewal with a short-lived test approval if batten allows one.
4. What an expired approval looks like: the call that needed it is refused, and the first sign is a research or
   scheduled run that stops. Add its date to the monitoring of section 6.
5. To stop a permission that is no longer wanted: `permissions revoke <id> --as user:<email> --reason "..."`
   **[read]**: runbook, Routine Operations.

## 6. Monitoring, the minimum for a pilot

No alert exists in the platform for any of these. A person does each one, at the times the table gives. No
person's or principal's credential is stored for a monitor, so nothing here runs unattended with one.

| What | Where to look | A bad sign |
|---|---|---|
| Readiness, at set times and after every deploy | `scripts/check_ready.py`, run by the operator signed in as themself, from outside the workspace | Exit status 1 or 2, or a line that begins `NOT READY` |
| The App's log, on failure | `databricks apps logs "$NAME" --tail-lines 200` **[read]**: runbook | A stack trace at start; `tables are not installed`; a pending permission; `digest` mismatch |
| The daily token budget | A turn that ends `budget_exhausted` **[read]**: deployment checklist; the page, or the audit record | Any such turn before the end of the working day: the budget is too low or something loops |
| The approvals' expiry | The calendar of [section 5](#5-the-approval-calendar) | Fourteen days left and no renewal started |
| The audit record's size, monthly | `SELECT count(*) FROM batten_store.audit_events;` **[read]**: runbook, Routine Operations | A count that fell (batten removes none) **[read]** or that grows much faster than the month before |
| Each scheduled run, once scheduled work exists | `databricks jobs list-runs --job-id <id>` **[read]**: runbook, Operator Entry Points | No run at 06:00 UTC, a run that is not `SUCCESS`, or `some_watches_not_started` |

**The readiness check.**

1. It needs a signed-in person today: it asks `GET /api/readiness` and wants `ready`, the agent store `open` and the
   sign-in check `token` **[read]**: `scripts/smoke_workspace.py`. The operator runs it signed in as themself.
2. Never `/healthz`: the Apps proxy answers 200 whatever state the host is in **[read]**: runbook, Operator Entry Points.
3. Run it by hand, at the start and end of each working day and after every deploy:

   ```sh
   DATABRICKS_CONFIG_PROFILE=<your profile> python3 scripts/check_ready.py https://<the App's address>
   echo $?
   ```

   `0` and `ready status=200 host=running audit=ready agent_store=open identity=token` is good. The script fetches a fresh
   token for your own profile (`databricks auth token`) and never prints it. `QUOIN_TOKEN` is for a token you paste in by
   hand for one run; do not save one.
4. Nothing is scheduled with a kept credential: no cron line, no profile left on a server. Between runs a failure
   shows as a person's report (runbook, Alert Triage).
5. A bad answer: read the log, then [Readiness fails](runbook.md#readiness-fails). One restart; escalate if it persists.

**What changes when a readiness path needs no sign-in.** Batten's draft pull request 315 (design record SD-038) is
to add an unauthenticated `/readyz`. It is a draft behind a record the owner has not accepted, and is not in the
pinned release, so none of this applies yet. When a release with that path is the pinned one:

- `check_ready.py` asks that path with no token, a few lines of change in the script and its tests;
- the check can then run every few minutes from a scheduler outside the workspace, holding no credential;
- the daily and monthly lines of the table stay with a person.

## 7. What is not covered yet

- More than one App instance: one only, until it is tried.
- Secret rotation beyond the notes. A new `ledger-key` makes every recorded approval unreadable; `host-material` can be
  replaced with a restart; `identity-key` has its own two commands ([the shared person role](runbook.md#the-shared-person-role)).
- Restoring from a Lakebase branch, and every table upgrade: never run ([section 3](#3-upgrading-the-tables)).
- Adding a person: the script has not run against a workspace, and `--add-person` itself has never been rehearsed. Adding a person on a shared-role installation is not covered: the script stops before step 1 on its binding.
- Giving a person added after the install access to an engagement, and loading real records: no operation does it (section 4).
- Scheduled work: the jobs entry point and its runbook step, and the audit completeness check.
- Alerts of any kind from the platform, and a way to read the token budget without opening turns.
- The running cost of an App, a Lakebase project and the model's tokens.
- Who is on call, who approves, and the research and mail providers: owner decisions that are open.
