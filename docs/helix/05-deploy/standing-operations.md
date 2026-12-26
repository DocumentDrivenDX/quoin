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

**Status**: Draft, 2026-12-25. Sections 2 and 3 were rehearsed on 2026-12-25, locally and on a throwaway installation of the
development workspace (fabricated data, one person; the [runbook's status](runbook.md) names the releases); the rest
was written from the code and the [first-deployment runbook](runbook.md); section 5 (approvals that expire) was
read from batten's code and run on the local host against batten's permission ledger, with a clock moved forward;
it was not run on the workspace. With one person, every check that needs a
second person is **not run on the workspace**: the owner has said "Skip the two-person checks for now" for the
deployment itself. The document checks were **run on the local host** with two fabricated people (the refused document,
a document that is read, an unknown document), with a stand-in token verifier and made-up groups; the check that
one person cannot see the other's sessions was **not run** anywhere. Each step carries
one of these marks:

- **[run on the dev workspace, 2026-12-25]**: done on the development workspace, as the line says. Where the line says
  what was different, the page has been corrected to it.
- **[run on the local host]**: done on a local PostgreSQL, not on the workspace (an earlier rehearsal, the same
  day).
- **[read]**: the command, name or behaviour is in this repository's code or runbook, or in batten's code at the
  pinned commit, and the line says where. Nothing was run.
- **[unverified]** or **not run**: not found in the code, or a command of the platform or of batten that was
  not run anywhere. Run it once, with `--help` first where it is a command, and correct this page afterwards.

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

1. Check out the release commit with its CI green. Raise the version of Quoin's wheel (step 2). Whether the tables
   change is decided after the preparation, by step 4 below, and by nothing you can read in a diff: the model's
   source is generated into `src/novirhyza_quoin/models/quoin.umf.json`, so a diff of `model.py` alone would miss it.
   If step 4 says the tables change, stop and read [section 3](#3-upgrading-the-tables), **including its box
   "Read before step 1"**: the upgrade cannot be undone, every approval of the release is asked again, and the App is
   down until they are given.
2. Keep batten's four wheels. Replace only Quoin's, then build the new one:

   ```sh
   rm -f "$SRC"/wheels/novirhyza_quoin-*.whl
   uv build --wheel --out-dir "$SRC/wheels"; rm -f "$SRC/wheels/.gitignore"
   ls "$SRC/wheels"
   ```

   `ls` must list exactly five wheels: batten's four and one of Quoin's. Remove `.gitignore` as in runbook step 2: it
   makes `databricks sync` leave the wheels out without a word **[read]**: runbook step 2.

   **Raise the version of Quoin's wheel (`version` in `pyproject.toml`) for every release, even for a one-word
   change.** The Apps platform keeps its Python environment between deploys, and a wheel with the version it
   already has is not installed again: the start check then stops with `dependency_unapproved: ... was not
   installed from the declared wheel`, and the old deployment keeps serving **[run on the dev workspace, 2026-12-25]**.
   The same code with a new version installed and started.
3. Write the release documents again (runbook step 2.5), copy `quoin.bab` and `page` into `$SRC`.
4. Prepare again (runbook step 3.3): install the new Quoin wheel into the preparation venv, run the preparation
   script, and record the digest it prints. `--operator-install` writes `operator-requirements.txt` again; it
   holds batten's wheels only, so it is byte-for-byte the same as before (`cmp` with the previous release's copy):
   **[run on the local host]** for a code-only release, and **[run on the dev workspace, 2026-12-25]** for a code-only
   release, a workflow added and a nullable column added. The operator venv needs no rebuild when it is.

   **Which update is it?** Decide here, with the new `quoin.bab` and the previous release's:

   - *The model is unchanged* when `application.umf.json` has the same sha256 in the two bundles
     (`unzip -p quoin.bab application.umf.json | shasum -a 256`) **[run on the local host]** and
     **[run on the dev workspace, 2026-12-25]** (the model was the same for a code-only release and for company research
     added). Then the tables need nothing. As a second check, `tables-prepare` in the form of the install (runbook
     step 3, without `--previous-model`) writes a migration and a binding that are `cmp`-identical to the install's, with
     the same approve-digest **[run on the local host]** (code-only release) and **[run on the dev workspace,
     2026-12-25]** (code-only release, and company research added). Do not run `tables-migrate` for it: `--install`
     is refused (`table installation already exists`) and `--plan` with an unchanged model is refused
     **[run on the local host]**. Go on to step 5.
   - *The model changed:* [section 3](#3-upgrading-the-tables), before step 9. Every request of the release is
     pending again.
   - *The release adds a workflow with a store component the installed one lacks* (the topic watch adds `notify`;
     company research and engagement-qa add none): run `stores-migrate` first, before the deploy, with the same
     logins and `--platform-extension vector` as at the install (runbook step 5, as a workspace job). Without it the
     App stops with `store migration required: notify`; it took 11 s locally **[run on the local host]**. The topic
     watch also needs the App's service principal in `identities.json`, with the role `watch_runner` (without it:
     `unsupported jobs binding`), and the `--notify` file **[run on the local host]**. Not run on the workspace.
5. Put the digest into `$SRC/app.yaml`, as `BATTEN_ENVIRONMENT_SHA256`. Nothing else in the file changes.
6. Review the documents the preparation wrote, as at the first deployment. Compare them with the previous
   release's `$SRC/deployment` and read each line that differs: it must be the Quoin wheel's version and hash,
   and nothing more, unless the change meant more.
7. Upload, and compare the folder with the source. The host cannot see code that ran at install time from another
   file, so this is the one check there is **[read]**: runbook step 6:

   ```sh
   WS=/Workspace/Users/<you>/$NAME
   databricks sync "$SRC" "$WS"
   databricks workspace export-dir "$WS" "$REL/uploaded" --overwrite
   diff -r -x .databricks "$SRC" "$REL/uploaded" && echo identical
   ```

   What `sync` does **[run on the dev workspace, 2026-12-25]**: without `--full` it sends only the files that changed
   since its last run from `$SRC` (for a code-only release: `app.yaml`, the three files of `deployment/`,
   `requirements.txt` and the new Quoin wheel, six files) and **deletes from the workspace the files that are gone
   from `$SRC`** (the old Quoin wheel). `--full` sends every file again (eleven files at the install **[run on the dev workspace, 2026-12-25]**), and is the choice for
   the first upload or when the state is in doubt. Read the `Action:` line it prints: it names every file it will put
   and delete. `sync` keeps its state in `$SRC/.databricks`, which is why the `diff` excludes it. The runbook's
   earlier statement that `sync` removes nothing was wrong. A difference left after the `diff` is a file that is not
   meant to be there; list each one, and do not deploy while one is unexplained.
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

    A code-only release asks for none: 0 pending on the local host **[run on the local host]**, and on the workspace
    the list said "0 pending request(s) ... nothing of the release is pending" and the deploy succeeded
    **[run on the dev workspace, 2026-12-25]**. A release that adds a workflow asks for that
    workflow's requests and no others: the earlier ones stay approved, because the model (the revision) did not
    change (11 new for company research, after 21; 29 more for the topic watch **[run on the local host]**) **[run on the dev workspace, 2026-12-25]** for the 11. A deploy that finds one
    pending fails with `permission_pending` and the previous deployment keeps serving. Approve with runbook step 7's
    two runs (the approving run took 92 s at the install, 140 s for the 11 of company research, 94 s for 32 after the table
    upgrade **[run on the dev workspace, 2026-12-25]**), then deploy again.
11. Run the **smoke test**, with the tokens of two people, as runbook step 8.3, and check readiness:
    `python3 scripts/check_ready.py https://<the App's address> --profile <profile>`. Readiness alone is not enough:
    after a table upgrade a running old App still says `ready` while every table call fails (section 3). The
    release is done when the smoke test ends with status 0. Its agent turn is one model question, which the
    workspace's daily budget shares with everyone. With one person's token it gave 9 passed and 2 not run after each
    update **[run on the dev workspace, 2026-12-25]**. The two-person checks (the refused document and the other person's
    sessions) are **not run on the workspace**, as the owner said to skip them for now. The refused-document check
    was **[run on the local host]** with two fabricated people, identical after the code-only update, after each
    workflow added, after the nullable column and after the physical restore; the other person's sessions check
    was **not run** anywhere. After the code-only update the
    records, the audit rows and the permission events were all still there, and one engagement-qa question was
    answered on the hosted path **[run on the dev workspace, 2026-12-25]**.
12. If it fails, go back: [Rollback](runbook.md#rollback-and-recovery) says deploy the previous release's `$SRC` when
    the tables did not change. Keep the failed release's folder for the issue.

### 2.2 Batten changed

A new batten changes the host, the operator commands and perhaps UMF. It needs a batten release at a pinned
version, and the owner's word that this release is the one to deploy. Everything in 2.1 applies, and in addition:

1. Move every `==` pin of batten together in `pyproject.toml` and `uv.lock`, and in the constraints the
   preparation uses. Never one alone **[read]**: AGENTS.md. This is a change to the repository with its own review.
2. Name the new batten commit in `BATTEN_COMMIT` and check it out in `$BATTEN` (the variables of the runbook's first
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

> **Read before step 1.** Three facts, which come too late if first met in the steps:
>
> 1. **There is no reverse migration** **[read]**: runbook, Rollback and Recovery. The only way back is the Lakebase
>    branch taken in step 1, and **returning to a branch has never been run** (not on the workspace, not locally;
>    the CLI of 2026-12-25 has no restore command). A logical dump and restore does not give a working installation
>    **[run on the local host]**. See "Going back to the branch", below.
> 2. **Every approval of the release is asked again**, not only new ones: a table change changes the model, which is the
>    revision of every request. 32 of 32 on the workspace for engagement-qa and company research; 61 of 61 locally with
>    the topic watch **[run on the dev workspace, 2026-12-25]**, **[run on the local host]**. Some may need two
>    approvers, or a person who is not an author of the release (credential requests; not exercised).
> 3. **The App is down from step 2 until an approver has approved all of them** (step 8). The approving run took
>    94 s for 32 on the workspace; locally one at a time took 56 s for 61. Book the approver and a quiet hour before
>    step 2.

**Rehearsed on 2026-12-25** on a throwaway installation of the workspace, for one nullable column added to one table
**[run on the dev workspace, 2026-12-25]**, and on a local PostgreSQL before that **[run on the local host]**. Not rehearsed:
a column that is not nullable, a dropped or renamed one, and a table with a great many rows.

**Stop the App before the tables are upgraded.** An old App that is still running when the tables change keeps
saying `ready` while every call that touches a table fails with 503 `unavailable`, and a person is refused fail-closed,
not "denied" **[run on the local host]**. The owner has accepted that `/api/readiness` will also cover the installed
tables (batten pull request 332, in its checks on 2026-12-25); an App left running after an upgrade then answers
not ready, from the batten release that carries it, which this page's pin does not yet include **[not run]**. Until
then, and still after, the order is the protection: stop the App first, and run the smoke test after.

1. Name the branch for the upgrade and note the release it protects. The command needs a lifetime, `--ttl` or
   `--no-expiry`. The rehearsal ran it with `--ttl 2d` **[run on the dev workspace, 2026-12-25]**: created in 5 s,
   from `production`, ready at once, with its own compute endpoint, and the roles and the database of `production` as
   they were (listed with `list-roles`, `list-endpoints`, `list-databases`):

   ```sh
   BRANCH=pre-upgrade-<date>
   databricks postgres create-branch "projects/$NAME" "$BRANCH" --ttl 2d \
     --json '{"spec": {"source_branch": "projects/'"$NAME"'/branches/production"}}'
   databricks postgres list-branches "projects/$NAME"
   ```

   The branch must not expire before the upgrade is accepted, so give a `--ttl` longer than that, or `--no-expiry`
   in its place; `--no-expiry` is in the command's help and was **not run**.

   Note the time: what is written after it is not on the branch.
2. Stop the App, so that nothing writes while the branch is taken and the tables change:
   `databricks apps stop "$NAME"`. Pause scheduled jobs in the workspace if any exist. Keep it stopped until step 8.
   Take the counts of the check below now.
3. Record the head of the last install or upgrade. It is in the operator's notes from then (runbook step 5: "Record
   the `head` it prints") **[read]**: runbook step 5. If it is not, `tables-migrate --plan` prints it **[read]**: runbook,
   Routine Operations.
4. Prepare the upgrade **on your Mac**, in the operator venv, with the previous model and migration. Give a
   new `--migration-id`. The previous model is the `application.umf.json` of the release that is installed
   (`unzip -p <old release>/quoin.bab application.umf.json`) **[run on the dev workspace, 2026-12-25]**:

   ```sh
   export BATTEN_ENVIRONMENT_SHA256=<the new digest> BATTEN_POSTGRES_RESOURCE=postgres:quoin
   "$REL/operator/bin/python" -P -m batten.hosting.databricks tables-prepare "$SRC/quoin.bab" "$SRC/deployment" \
     --configuration "$REL/table-configuration.json" \
     --previous-model <the previous model> --previous-migration "$REL/migration.json" --migration-id <new id> \
     --prepared-migration "$REL/migration-next.json" --binding "$REL/binding-next.json"
   ```

   It took 43 s on the Mac and printed the artifact and binding hashes and the approve-digest
   **[run on the dev workspace, 2026-12-25]**. Read `migration-next.json`: the **last** entry of `plans` is the upgrade, and
   its `steps` is the SQL that will run (for the rehearsal one step, `ALTER TABLE ... ADD COLUMN ... text`; the
   earlier plans are the install's). Stop here if it drops or empties a table that holds data worth keeping.
   A new field goes **last** in the model's `elements`, in the record's members and in the table's columns; one put
   among the others is refused **[run on the local host]**: batten's guide, "Upgrade UMF tables".
5. Copy `migration-next.json`, `binding-next.json`, the new `deployment/`, the new `quoin.bab` and the new
   `wheels/` to the step's volume (the step job reads them from there; the old ones are replaced). For the plan
   also make the two model files, copy them, and a `plan.json`:

   ```sh
   unzip -p <old release>/quoin.bab application.umf.json > prev-model.umf.json
   unzip -p "$SRC/quoin.bab" application.umf.json > new.umf.json
   echo '{"model": "new.umf.json"}' > plan.json
   ```
6. Run, as the provisioning identity, in the workspace job ([how](runbook.md#running-a-database-step-inside-the-workspace)).
   First the plan, which prints the digest and the head; the digest must equal the approve-digest that
   `tables-prepare` printed and the head the one of step 3. The plan is **not** given the prepared migration (it
   refuses it: "a prepared plan takes the artifact and its digest only") **[run on the dev workspace, 2026-12-25]**:

   ```sh
   python -P -m batten.hosting.databricks tables-migrate quoin.bab deployment --login <app role> \
     --plan --previous-model prev-model.umf.json --migration-id <new id> --config plan.json
   ```

   Then the upgrade, with the same hashes taken from the reviewed files, not from the copies **[read]**: runbook step 5:

   ```sh
   python -P -m batten.hosting.databricks tables-migrate quoin.bab deployment --login <app role> \
     --prepared-migration migration-next.json --artifact-sha256 <sha> \
     --binding binding-next.json --binding-sha256 <sha> --approve-digest <plan digest> \
     --expected-head <the head of step 3>
   ```

   It prints a new head as `{"head": ...}`; **record it** and keep `migration-next.json` as the next
   `--previous-migration`. The job took 93 s **[run on the dev workspace, 2026-12-25]**. If an answer is lost, the retry takes
   `--expected-replay-head` **[read]**: runbook step 5. `--plan` is run on its own, and `--approve-digest` is given to
   the upgrade with the prepared files (the two are not given together). A step job reports `FAILED` with
   `error: SystemExit: 0` when it succeeded: the result is the `exit 0` line of its output
   (runbook, "Running a database step inside the workspace").
7. Run `--grant-batch` again, alone, as in runbook step 5: repeating it is safe, and it ended `exit 0`
   (the job took 125 s) **[run on the dev workspace, 2026-12-25]**. Whether an upgrade needs it is not known: the rehearsal's
   column needed nothing the batch role lacked.
8. Put the new digest in `$SRC/app.yaml`, upload as in [section 2.1](#21-only-quoin-changed) step 7, **start the
   App, and deploy**: `apps deploy` refuses a stopped App ("Start the app compute to deploy the app"), and the start
   took 2 min 15 s at the install and 173 s after the upgrade, which includes the upload **[run on the dev workspace,
   2026-12-25]**. The start runs the **old** deployment against the new tables: it stops with
   `installed model differs; startup never migrates` and the App shows `UNAVAILABLE`. That is the protection, not a
   fault **[run on the dev workspace, 2026-12-25]**. Then deploy: it fails with `permission_pending`, and **every** request of
   the release is pending again, 32 of 32 (a table change is a change of the model, the revision, and the approvals do
   not carry: the host asks for them without `carry`). List and approve with runbook step 7's two runs; the approving
   run took 94 s for the 32. Deploy again: 39 s. The smoke test then gave 9 passed, 2 not run
   **[run on the dev workspace, 2026-12-25]**. The approvals of the old release stay in the ledger.

**Check afterwards**

1. The log shows no `tables are not installed`, and readiness says `ready` (`scripts/check_ready.py`). Readiness is
   not the proof: see the smoke test below.
2. The new head is the one the command printed and is recorded.
3. The **smoke test** passes (not readiness alone; with one person it gave 9 passed and 2 not run).
   The refused-document check: **[run on the local host]** with two fabricated people (stand-in token verifier,
   made-up groups), and **not run on the workspace** (skipped for now at the owner's word). The other person's
   sessions check was **not run** anywhere. Each of them still reads what
   they read before and the second is still refused the document they were refused. A person's rows that vanished means stop **[read]**: smoke test.
4. Row counts of the tables that held data are not smaller than before:

   ```sql
   SELECT count(*) FROM quoin_app.entitlements;
   SELECT count(*) FROM quoin_app.documents;
   SELECT count(*) FROM batten_store.audit_events;
   ```

   `quoin_app.entitlements` is named in runbook, Alert Triage. The other two names are **[read]**: `RECORDS` in `model.py`
   (`documents`) and the runbook's audit query. Take the same counts before step 2 and compare. After the rehearsal's
   upgrade no row was lost, the new column existed on both engagements, and the audit rows had only grown, the first
   one unchanged **[run on the dev workspace, 2026-12-25]**. The whole rehearsal, from stopping the App to the smoke test,
   took 20 minutes.
5. Keep the branch until the release has run for a day, then delete it:
   `databricks postgres delete-branch "projects/$NAME/branches/$BRANCH"` (given by exact name).

**Going back to the branch** is **not run**: workspace work was stopped after the table upgrade, so the return was
not tried, on the workspace or on the local host (a branch cannot be had locally). What is known:

- There is **no reverse migration** **[read]**: runbook, Rollback and Recovery.
- `databricks postgres` (the CLI of 2026-12-25) has `create-branch`, `get-branch`, `list-branches`, `update-branch`
  (it sets the default branch and protection) and `delete-branch`, and **no command that restores `production` from a
  branch** **[run on the dev workspace, 2026-12-25]** (`--help`). The branch has its own compute endpoint, with its own
  host name, and the roles of `production` as of the moment it was taken: the App's login, the user, and batten's
  `NO_LOGIN` roles **[run on the dev workspace, 2026-12-25]** (`list-roles`, `list-endpoints`, `list-databases` of the branch).
- On a local PostgreSQL, a logical dump restored after the upgrade failed with `head-view-catalog-mismatch`, and a
  physical copy taken with the server stopped worked, with the previous App starting and the checks identical
  **[run on the local host]**. A branch is the physical kind.
- Writes made after the branch was taken are not on it. Counts taken before the upgrade tell what a return loses.

What to try, in this order, on a throwaway installation first **[not run]**:

1. Stop the App and pause jobs.
2. Point the App at the branch: change `ENDPOINT_NAME` in `app.yaml` to `projects/$NAME/branches/$BRANCH/endpoints/primary`,
   and the App's database resource (`branch` and `database` in the bundle) to the branch, and deploy the bundle
   again. Whether the platform lets an existing App change that resource, and whether the App's login can connect to
   the branch, were not shown.
3. Deploy the **previous** release's `$SRC` (its own digest and its Quoin wheel, with the version it had), approve what
   is pending (none is, if the branch was taken after the last approval), run the smoke test.
4. Compare the row counts of the check above with those taken before the upgrade.
5. Record what happened on this page. If it does not work, the operator's way back is a restore from a physical
   copy the operator holds, or going forward with a repaired release; do not run a logical restore.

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

## 5. Approvals that expire after 90 days

**Which requests, and after how long** **[read]**: batten at the pinned commit, `permissions/_policy.py`,
`DEFAULT_RULES`. A request has a risk, and the risk sets the lifetime:

| Risk | Lifetime | Approvers | In Quoin, for example |
|---|---|---|---|
| `external` | 90 days | 1 | `egress/host/<host>` (the public-web host of company research) |
| `standing` | 90 days | 1 | the scheduled runs, `jobs/run-as/*` |
| `credential` | 90 days | 2 | the credentials a release asks for |
| `routine`, `data` | none | 1 (`data`: also its owner) | tools, sessions, `model/alias/*`: they never expire |

The runbook's step 7 table says which keys a release asks for. A release without the topic watch and with a
fabricated research host has exactly one expiring request, `egress/host/public-web.example`, and none that needs two
approvers. The end date is set when the last approver approves: the earlier of 90 days on and the `--expires` time
the approver gave **[read]**: `permissions/_ledger.py`, `_lifetime`; `--expires` is an option of `permissions approve`
(`_permissions_cli.py`).

**What is seen when one has expired** **[run on the local host]** for the ledger (status, end date, what is pending,
the code) and **[read]** for the App and the person (see "What was run" below):

- A person: the call that needs the permission is refused with the code `permission_expired`
  (`capabilities/_permissions.py`). The chat turn that used that tool shows an error; the other tools and the other
  workflows go on. They need a sentence from the operator, not from a rerun.
- The operator: `permissions list` gives the request the status `expired`, and the end date of its grant; the App
  **does not start** (a restart or a deploy stops with `permission_expired: <the key>`, as it does with
  `permission_pending`), so an expiry that falls unnoticed breaks the next deploy, not only the one call.
  `permissions list --status pending` does **not** list it.

**How it is renewed.** An expired request keeps its id, which is a hash of the application, the model's digest
(through its sha256), the key and the parameters. It does not become pending again: submitting the release again
adds nothing, and approving it is refused with `approval_conflict` **[run on the local host]**. Only a **new request
id** is pending: a new model digest (any release that changes the model, section 3) asks again for every request, and
the new approvals get a new end date, 90 days on or the `--expires` time **[run on the local host]**. The operator
venv's `permissions` has the commands `list`, `approve`, `reject`, `approve-release`, `revoke`, `check`, `orphans` and `prune`, and no
command that renews in place **[run on the local host]**: `permissions --help` of batten 0.1.0a6 built at the pinned
commit. So the way to renew is a release that changes the model, or batten adding a command; and nothing renews on
its own. Because a model change asks for everything again (section 3), the 90 days are a reason to plan a release,
not a small step.

**A calendar line the operator can use**, set at every approval of a request with a lifetime
(the date the approver ran the command, plus 90 days):

> Quoin `<NAME>`: approval `<request id>` (`<key>`) ends `<date + 90 days>`. Renewal needs a release. Plan it for
> `<date + 60 days>`; reminders 30, 14 and 3 days before.

1. At each approval of an `external`, `standing` or `credential` request, write the date, the request id, the key
   and the end date in the operator's calendar with the reminders above. This does not depend on any command.
2. List what is approved and until when, in the operator venv, as the approver, with the ledger key and their own
   database URL as in runbook step 7: `python -P -m batten.hosting.databricks permissions list`. Each row carries `status`
   (`approved`, `expired`, `revoked`, `pending`) and `valid_until`, the end date of the grant **[read]**:
   `_permissions_cli.py`, `row`. `--status expired` filters. That the command prints them was not run.
3. When one has expired: the call fails with `permission_expired`; add that code to the monitoring of section 6.
4. To stop a permission that is no longer wanted: `permissions revoke <id> --as user:<email> --reason "..."`
   **[read]**: runbook, Routine Operations. A revoked one is refused with `permission_revoked`.

**What was run.** On the local host, 2026-12-25, with batten's own permission ledger (the code the host and the
`permissions` command call), an in-memory store and a clock that was moved forward, in the operator venv built from
the pinned commit: an `external` request approved with `expires_at` five minutes ahead showed `valid_until` five
minutes on and, six minutes later, the status `expired`; the `routine` request beside it stayed `approved`; the
operator's pending list was empty; the start check's code for that key was `permission_expired`; submitting the
same release again added no pending request; approving the expired one gave `approval_conflict`; a new revision
(a new digest) gave two pending requests; approved without `--expires`, the `external` one got `valid_until` 90 days on
and was `expired` 91 days later. That is `permissions approve --expires` in effect, not the command itself against
a database. **Not run:** the command against a database, an App refusing a live call or a start with
`permission_expired`, and the sign of an expiry in the chat page. Those are read, not run, and the App's refusal
can be shown on the local host with the stand-ins of the local rehearsal; no workspace is needed.

## 6. Monitoring, the minimum for a pilot

No alert exists in the platform for any of these. A person does each one, at the times the table gives. No
person's or principal's credential is stored for a monitor, so nothing here runs unattended with one.

| What | Where to look | A bad sign |
|---|---|---|
| Readiness, at set times and after every deploy | `scripts/check_ready.py`, run by the operator signed in as themself, from outside the workspace | Exit status 1 or 2, or a line that begins `NOT READY` |
| The App's log, on failure | `databricks apps logs "$NAME" --tail-lines 200` **[read]**: runbook | A stack trace at start; `tables are not installed`; a pending permission; `digest` mismatch |
| The daily token budget | A turn that ends `budget_exhausted` **[read]**: deployment checklist; the page, or the audit record | Any such turn before the end of the working day: the budget is too low or something loops |
| The approvals' expiry | The calendar of [section 5](#5-approvals-that-expire-after-90-days) | Fourteen days left and no renewal started |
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
- Restoring from a Lakebase branch: never run. Table upgrades: one added nullable column was run, on the workspace and on
  the local host; a column that is not nullable, a dropped or renamed one, and a large table never were ([section 3](#3-upgrading-the-tables)).
- Adding a person: the script has not run against a workspace, and `--add-person` itself has never been rehearsed. Adding a person on a shared-role installation is not covered: the script stops before step 1 on its binding.
- Giving a person added after the install access to an engagement, and loading real records: no operation does it (section 4).
- Scheduled work: the jobs entry point and its runbook step, and the audit completeness check.
- Alerts of any kind from the platform, and a way to read the token budget without opening turns.
- The running cost of an App, a Lakebase project and the model's tokens.
- Who is on call, who approves, and the research and mail providers: owner decisions that are open.
