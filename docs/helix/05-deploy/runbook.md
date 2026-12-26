---
ddx:
  id: quoin.runbook
  type: runbook
  activity: deploy
  authoring:
    home: repo
  links:
    - id: FEAT-018
      kind: informed_by
    - id: ADR-005
      kind: informed_by
    - id: ADR-011
      kind: informed_by
    - id: quoin.architecture
      kind: informed_by
---

# Runbook: Quoin on a Databricks workspace

**Status**: Draft, 2026-12-25. A rehearsal on the development workspace in mid-December ran steps 1 to 8 as written,
before batten's start check (ADR-024). A rehearsal on 2026-12-25 ran steps 1 to 8 with the check, on batten
commit f0aa0984, the head of batten pull request 296 (which adds `umf-codegen` and `umf-weft` to the App's lock)
before it was squash-merged as e41cd13d. The six lock files of f0aa0984 and e41cd13d are byte-identical, but the
two commits are not: the one batten change on the App's path between them (`HostedTables.open` calling
`observe_head`) behaves the same for an installation with a role per person, and the run was not repeated on
e41cd13d. It ran: stores, tables
and the batch role installed with the operator profile (ADR-025), 21 permission requests approved, the App
started and answered readiness and the first page, the fabricated records loaded and one engagement-qa
question was answered. The checks that need a second person did not run: the refused document and the other
people's sessions. The lock files at that commit have the digests of the proof run
(`databricks-apps.json` `sha256:47d1b991b40b81e46969b4e91cfdffe81d5601f2879ca07cdbc4a1771f3db31f`). Everything
the rehearsals created was deleted. A step marked **(waits)** cannot be done yet.

A second run on 2026-12-25, from the branch that adds step 7's script, used the same batten (`ffbec22c`) for a
per-person installation of Quoin's own release, with steps 1 to 8 as written and **step 7 done the committed way,
in two runs**, by `deploy/job/approve_release.py` through the step script (a stopgap since replaced by batten's command, step 7 above; the records below describe the step 7 of their own time). (An earlier run of the same day used
the first form of that script, which approved every pending request of the release in one run and took its
approver from the settings file; this record replaces that run's, and describes the code as it is.) The run took 30
minutes from the first resource to the start of the deletion, the restart included, which took about ten of them
this time. It ran: the role query, `stores-migrate`, `tables-migrate --install` and `--grant-batch`, each as a job
(where a job's first attempt failed, the platform repeated it on x86_64, as described below); the first start stopped
on `permission_pending`. Step 7: the list run approved nothing and printed 21 pending requests of the release and
the digest of their keys, which matched the table and which `LC_ALL=C sort | shasum -a 256` of the printed keys
reproduced by hand; a run with a wrong digest approved nothing and failed; the approving run, with the right count
and digest, approved the 21 and left none pending, the approver being the job identity. The App then reached
`RUNNING`, `/api/readiness` answered with `host` running, `audit` ready and `agent_store` open; the first page
loaded; `load_fabricated_records` read 11 records and 3 documents indexed. The smoke test, with one person's token,
gave 9 passed, 0 failed, 2 not run (the two that need a second person); the passed ones include the agent turn, in
which the model called a tool and answered a question of engagement-qa on the App. The App was then restarted
(`apps stop`, `apps start`) and the smoke test run again, with the same counts. The audit step of 8.4
(`deploy/job/audit.py`) counted 216 rows before the restart and 406 after it, with the first row's time unchanged,
so the rows from before the restart were still there. The deployed `app.yaml` has no `BATTEN_LAKEBASE_CA_FILE` or
`SSL_CERT_FILE`; that "no certificate setting" rests on the deployed file, because the platform does not show a
running App's environment. The log of the restarted App (34 lines) has no certificate, TLS or `database_unavailable`
line. Not shown: a second person (the refused document and the other person's sessions are still `not run`), that
the person who runs step 7 is not an author of the release (nothing checks it), and the shared person role
(Quoin's release cannot use it, see below). The installation and everything it created were deleted, the Lakebase
project included, and a listing found nothing left.
The run was made from commit aeb6ebc7; the commit after it adds only the refusal of control characters in request keys and a wording correction in the checklist, and no workspace run was made for it.
Since then the branch has taken in main with pull request 45, which changes the step script only by refusing a settings file that gives both or neither of `args` and `script`; every settings file of this run gave exactly one, and 45's changes to `login.py` and `extension_check.py` are not used by a per-person installation. No workspace run was made for the merge.

A fourth run on 2026-12-25, on the development workspace, rehearsed the updates of
[standing operations](standing-operations.md), on batten `ffbec22c` and a throwaway installation with a role per
person, fabricated data and engagement-qa only. The installation was built from main at `cb3f2be`, and followed this
runbook literally: steps 1 to 8 ran, 21 requests were approved (the same digests as in the earlier local
rehearsal), 9 smoke checks passed and 2 were not run (a second person); about 18 minutes from `bundle deploy` to the
loaded records, with debugging. Where the runbook was wrong: the bundle's own name collided with another
installation's state in the same workspace home (step 1, corrected above), and `sync` removes files (step 6,
corrected above). Then, each as one release built from a throwaway copy of the source, never committed:

- **Update A, code only** (`cb3f2be` with one string changed, wheel version raised): the release documents were
  byte-identical and `tables-prepare` gave the install's migration, so no table step. A wheel with the
  **same** version was not installed again by the platform and the start check refused it; with a raised
  version, and a wrong digest in `app.yaml` the deploy was refused (`environment approval digest differs`) while the
  previous deployment kept serving, and with the right digest it deployed in about 40 s. `sync` sent six files and
  deleted the old wheel. No approval was asked. Smoke 9 passed, 2 not run. Audit rows 216 to 458, nothing lost.
- **Update B, company research added** (main at `f65ed3a7`, which includes pull request 53; not a local merge; wheel
  version raised): 11 requests pending and the 21 earlier still approved; the approving run took 140 s; the App
  started; `propose_subject`, `confirm_subject` and `web_search` of company research returned the recorded
  answer. Smoke 9 passed, 2 not run. Row counts after: audit 688, nothing lost.
- **Update C, one nullable column** (`eng_note` on `Engagement`, wheel version raised): a Lakebase branch
  of the project was made first (5 s). The App was stopped, `tables-prepare` took 43 s, the plan printed the digest of
  the prepared migration and the install's head, the upgrade job took 93 s and printed a new head, and
  `--grant-batch` ran again (`exit 0`). The old release started on the new tables stopped with `installed model
  differs; startup never migrates`. The new release asked for **all 32** requests again; the approving run took 94 s;
  the deploy took 39 s; smoke 9 passed, 2 not run. The 2 engagements, 3 documents and 3 entitlements were there, the new
  column existed, audit rows had grown (878) with the first row unchanged. From stopping the App to the smoke test:
  about 20 minutes.
- **Not run:** the return to a Lakebase branch and the expiry of an approval: workspace work was stopped after
  Update C. The topic watch, a second person, and a table change that is not one nullable column were not part of
  the run either. The installation was not deleted by this run; the operator removes it at the next sign-in.

> **How the App installs (batten ADR-024).** Batten's Databricks host refuses to start unless every
> installed distribution is in its `databricks-apps` lock or is a wheel the deployment declares by hash.
> Quoin ships one `requirements.txt` that the preparation script writes: binary-only, hash-pinned, with
> Batten's four wheels and Quoin's own as `./wheels/<file>` lines. There is no `uv` project in the App and
> the file is never edited. Batten PyPI release 0.1.0a5 does not have this path; until 0.1.0a6, the four
> Batten wheels are built from batten at one commit (`$BATTEN_COMMIT`, step 2).
>
> **Databricks Apps runs Python 3.11, and so does Quoin.** There is one version and no 3.13 path:
> `requires-python` is `>=3.11,<3.12`, CI runs the unit and integration suites on 3.11, and the
> deploy files name 3.11.

## Service Summary

- **Service**: Quoin, one Databricks App. It embeds the batten host, which does sign-in checks,
  permissions, audit, the database and the agents.
- **Function**: answers questions about an engagement's documents, drafts company research, and
  follows a topic for a team.
- **If it is down**: people cannot use the page. Scheduled watches run as separate jobs and go on.
- **Owner and on-call**: the operator of the test deployment (decision D6 of the
  [checklist](deployment-checklist.md#owner-decisions)). There is no rotation.
- **Environments**: one development workspace, fabricated data.

## Who does what

| Role | Does | Must not |
|---|---|---|
| Operator | Prepares the release, creates the App, secrets and jobs. In the first deployment also provisions and approves (decision D6) | Approve permission requests for a release they wrote |
| Provisioning identity | Owns the database schemas and installs them. Used only for steps 4 and 5 | Be the App's login |
| Approver | Approves each permission request | Be an author of the release |
| App's service principal | Runs the App and the jobs, as a login that owns no schema | Create or change a schema |
| Test people | Sign in and run the smoke test | Share a token |

## First deployment

Run every step from one directory outside the Git checkout. Keep tokens and secrets out of files.
Lakebase is reachable only inside the workspace, so the commands of steps 4, 5 and 7 run there, as
[a one-time job](#running-a-database-step-inside-the-workspace).

```sh
export NAME=quoin-test-1                 # every resource; a test name starts with quoin-test-
export DATABRICKS_CONFIG_PROFILE=<profile>  # the development workspace, and no other
export SRC=/absolute/path/quoin-app      # the App's source directory
export BATTEN=/absolute/path/batten      # a checkout of batten at the commit below (ADR-024), for its wheels and scripts
export BATTEN_COMMIT=0f4595d02b9a890f8d51391adfb213292e68b5f6
git -C "$BATTEN" checkout "$BATTEN_COMMIT"   # batten main with 327 (approve-release), 329 (authors from the variable) and 336 (approve-release reads one listing; shortened options refused), after 318 and 296
export REL=/absolute/path/quoin-release  # the documents of steps 2, 3 and 5
mkdir -p "$SRC/deployment" "$SRC/wheels"
```

The files named `deploy/` are in this repository. Copy them and fill in the copies; never commit one
that is filled in.

### 1. Create the workspace resources

1. Copy `deploy/databricks.yml` to the directory that holds `$SRC`. Keep `$BATTEN` out of that directory:
   the bundle uploads everything in it. It describes a Lakebase project with
   PostgreSQL 18, and the App with the user API scope `model-serving`, its database and its two
   secrets. Choose the name with the variable `name`; the default is `quoin`.
   Batten's database roles have fixed names and are shared by every database of a branch, so no other
   batten application may use this project. The bundle's own name (`bundle: name:` at the top of the file) is a
   second name, which keeps its state under `.bundle/<that name>` in your workspace home: a second
   installation by the same person, or by one who shares the home, with the same bundle name finds the first one's
   state. Give each installation its own bundle name (the rehearsal of 2026-12-25 edited it to `quoin-<NAME>`).
2. The App needs the two secrets to exist first. Create the scope, then send each value straight to the
   workspace, so that it is never shown or saved:

   ```sh
   new() { python3 -c "import secrets,base64;print(base64.urlsafe_b64encode(secrets.token_bytes($1)).rstrip(b'=').decode(),end='')"; }
   databricks secrets create-scope "$NAME"
   new 32 | databricks secrets put-secret "$NAME" ledger-key
   new 64 | databricks secrets put-secret "$NAME" host-material
   ```

   Do this once. A new `ledger-key` makes every recorded approval unreadable.
3. Create the rest:

   ```sh
   databricks bundle validate --var name="$NAME" --var source="$SRC"
   databricks bundle deploy --var name="$NAME" --var source="$SRC"
   ```

   Note the App's exact HTTPS address and its service principal's application id. Adding the
   database as a resource gives that principal a database role, which is `<app role>` below.
   `databricks postgres list-roles projects/$NAME/branches/production` shows its name.
4. `CAN QUERY` on the chosen model endpoint for each test person, and for the App's service
   principal if the topic watch is included.

### 2. Build the release

1. Check out Quoin at the release commit, with its CI green. Development and CI use batten 0.1.0a5 from
   PyPI; the App runs wheels built from batten at `$BATTEN_COMMIT`. Both say 0.1.0a5 but the code differs,
   and it stays so until a batten release carries the same code.
   **Two tests are therefore not held at the pinned commit**: the test that compares `APPROVING` in `deploy/job/step.py`
   with the `permissions` subcommands whose parser requires `--as` is skipped in CI (0.1.0a5 has no `approve-release`), and
   `deploy/expected-requests/` is compared with 0.1.0a5's `permission_drafts`. Until the tests run at the pin, the run
   record below says the two checks were made by hand at the pinned commit. From the Quoin checkout, with `$BATTEN` at `$BATTEN_COMMIT`:

   ```sh
   PP=$(ls -d "$BATTEN"/packages/*/src | tr '\n' ':')
   PYTHONPATH=$PP uv run python -c "import batten.permissions as p; print(p.__file__)"   # must name $BATTEN, not a site-packages
   PYTHONPATH=$PP uv run pytest tests/unit/test_job_step.py -q          # must show no `skipped`
   PYTHONPATH=$PP uv run python scripts/expected_requests.py            # must print nothing
   ```

   Both also look like success when the path is wrong: with 0.1.0a5 the pytest run ends `39 passed, 1 skipped` (the
   test of `APPROVING` skips) and the script prints nothing. So read the first line, and look for `skipped`.
2. Build Quoin's wheel and batten's four from `$BATTEN` at `$BATTEN_COMMIT` (from 0.1.0a6 on, these four come
   from PyPI at the pinned release and this loop goes). Remove any wheel left from an earlier build first:
   the preparation refuses a directory that holds more than these five.

   ```sh
   rm -rf "$SRC/wheels" && mkdir "$SRC/wheels"
   uv build --wheel --out-dir "$SRC/wheels"
   for p in batten batten-local batten-tether batten-storage; do
     uv build --wheel "$BATTEN/packages/$p" --out-dir "$SRC/wheels"
   done
   rm -f "$SRC/wheels/.gitignore"
   ```

   `uv build` writes that `.gitignore`, and `databricks sync` obeys it: with the file there, step 6 leaves
   the wheels out without a word and the App fails with `Error installing packages`. The directory must
   hold exactly these five wheels: batten's own four and one application wheel.

3. Do not put a `pyproject.toml` or a `uv.lock` in `$SRC`. The App installs only the `requirements.txt` that
   the preparation script writes in step 3, with the hashes of these five wheels. Quoin's own `uv.lock`
   serves development and CI, and stays in the checkout.

4. Copy `deploy/people.example.json` to `$REL-people.json` and fill in the test people. It gives each one
   the database role of one of the fabricated people, and with it that person's engagements. In the
   example the first person reads one engagement, and the second is refused one of its documents.
   Step 5 installs these people. The release does not contain them. The second is named by the
   owner, and the filled-in file stays outside this repository.
5. Write the release documents. Name the other workflows here to add them:

   ```sh
   bun install --frozen-lockfile && bun run build
   uv run python -m novirhyza_quoin.release "$REL" --workflows engagement-qa \
     --fabricated --page web/dist
   cp -R "$REL/quoin.bab" "$REL/page" "$SRC/"
   ```

   It writes `quoin.bab` (the model, each operation and who may call it), `capabilities.json`, the page
   with only these workflows on it, and `jobs.json` when the topic watch is included. The topic watch also needs the mail channel, as
   `--notify FILE`. The operations are already in the bundle, so batten's `--operations` option is not
   needed, and neither is `--job-operation`: the release already writes `job: true` for the three
   scheduled operations.

   `--fabricated` adds one operation, which fills the empty tables in step 8. With company-research in
   the release it also makes the App answer research from recorded pages about invented companies,
   because no research provider is chosen: the entry point binds the recorded provider only for a
   release that declares that operation and whose public-web host is still the placeholder. Any other
   release that declares company-research or topic-watch is refused at start, and cannot be built while
   the host is the placeholder. Leave `--fabricated` out of any
   deployment that is to hold real records. Add `--no-document-search` to leave out the search and its
   store; people still list and read documents. The model in `quoin.bab` has no rows and names nobody.

### 3. Prepare and review the deployment documents

1. Copy `deploy/identities.example.json` to `$REL/identities.json`: each test person as `user:<email>`
   with their user and workspace ids, and the role `member`. Give one of them the role `loader` too;
   that person fills the tables in step 8. Give the role `access_admin` to whoever may
   [change who may read an engagement](#change-who-may-read-an-engagement). With scheduled jobs, add the App's own
   service principal: `principal` is `service-principal:<application id>`, `subject` is the
   application id alone, and it holds the role `watch_runner`. The release marks the three scheduled
   operations as jobs, and that is not enough: without the role the preparation is refused.
2. Copy `deploy/data-binding.json` to `$REL` and fill in the endpoint, host and database that the
   Lakebase project shows.
3. Run the preparation in an environment that holds the wheels of step 2 with the `authoring` extra
   of `novirhyza-batten-local`, on Python 3.11. Install the wheels by path and with no index for them:
   batten `main` still says 0.1.0a5, the number PyPI has, so a name would be satisfied by the wrong wheel.
   The dependencies come from the index; `--find-links` adds the local files only as candidates, so check
   afterwards that the installed `batten` is the local one:

   ```sh
   uv venv --python 3.11 "$REL/prep-venv"
   uv pip install --python "$REL/prep-venv/bin/python" \
     "$SRC"/wheels/novirhyza_batten-*.whl "$SRC"/wheels/novirhyza_batten_local-*.whl \
     "$SRC"/wheels/novirhyza_batten_tether-*.whl "$SRC"/wheels/novirhyza_batten_storage-*.whl \
     "$SRC"/wheels/novirhyza_quoin-*.whl "umf-codegen==0.10.24" "umf-access==0.10.24" "umf-weft>=0.4.57,<0.5"
   ```

   Then run the preparation with that interpreter:

   ```sh
   "$REL/prep-venv/bin/python" "$BATTEN/scripts/prepare_databricks_app.py" "$SRC/quoin.bab" "$SRC/deployment" \
     "$REL/identities.json" postgres:quoin --capabilities "$REL/capabilities.json" \
     --data-binding "$REL/data-binding.json" --embedded --wheels "$SRC/wheels" \
     --operator-install "$REL/operator-requirements.txt"
     # with jobs: --jobs "$REL/jobs.json"
   ```

`--operator-install` also writes `$REL/operator-requirements.txt`, the hash-pinned install file of batten's
`databricks-operator` profile (ADR-025): the App's lock plus `umf-codegen`, `umf-weft` and
`umf-migration-runtime`, with the hashes of Batten's four wheels. Quoin's own wheel is left out: the operator
check refuses it. It must be outside `$SRC`.

It prints the environment SHA-256 and names every operation that nobody may call. Read the documents
it wrote. Record the SHA-256; it goes into `app.yaml`, and the host refuses documents that differ.
It also writes `$SRC/requirements.txt` and declares its hash and the five wheels' names, versions and
hashes in `deployment/application.umf.json`. Ship that file unchanged. At start the host refuses an
installed distribution that is neither locked nor declared, a declared wheel with another hash, and an
install file other than the declared one. Run the preparation again after any change to a wheel.

4. Build the **operator venv**, which every database command of steps 4 to 7 runs in, on your Mac (Python 3.11)
   and, in the same form, in the workspace. Use `pip`, not `uv`: `uv` writes no archive hash into
   `direct_url.json`, so batten's own wheels would be refused. `umf-migration-runtime` is only an asset of
   UMF's GitHub release, so download it first and let pip find it by name:

   ```sh
   mkdir "$REL/runtime" && gh release download umf-v0.10.24 -R DocumentDrivenDX/umf \
     -p 'umf_migration_runtime-0.10.24-py3-none-any.whl' -D "$REL/runtime"
   python3.11 -m venv "$REL/operator"
   (cd "$SRC" && "$REL/operator/bin/python" -m pip install --find-links "$REL/runtime" \
     -r "$REL/operator-requirements.txt")
   ```

   There are two venvs because the two checks differ: the preparation venv above holds Quoin's wheel and the
   `authoring` extra, which the operator check refuses, and the operator venv holds exactly the operator lock,
   which the App's check refuses.

   The install file names the wheels as `./wheels/<file>`, so run pip from `$SRC`. The venv holds exactly the
   operator lock, and the operator check refuses it if anything else is installed (the application's own
   wheel included). Both targets are locked: macOS 14 or later on arm64, and Linux x86_64, with CPython 3.11.

5. **Name the authors of the release.** Decide, before the App first starts, who counts as an author: everyone who
   wrote or changed this release's documents, code or permission list, or who built it. **No author may approve the
   release's requests**; batten refuses it (`approval_self`). The authors are a required input of
   `scripts/prepare_app_yaml.py`, which writes `app.yaml` from the committed template (the committed files hold a
   marked placeholder that batten would take for an author who matches nobody, so the script always replaces it, and
   refuses to finish without the authors):

   ```sh
   python3 scripts/prepare_app_yaml.py deploy/app.yaml "$SRC/app.yaml" \
     --origin https://<the App's address> --digest <the SHA-256 the preparation printed> \
     --endpoint projects/$NAME/branches/production/endpoints/primary \
     --author user:<workspace user name> [--author user:<workspace user name> ...]
   ```

   The App and every job **refuse to start**, before anything is submitted, unless `BATTEN_MANIFEST_AUTHORS` holds one or more entries of that form (no space or control character, `<`, `>` or comma, at most 128 characters) or `quoin-settings.json` of the deployment folder says `"release_has_no_authors": true` with the authors line absent (`--no-authors --settings` writes both); both together are refused. That file is the one place for the statement on both entries: the App reads it from its `deployment/` folder, a job from the deployment folder it is given. A hand-edited line is checked the same way. Each entry is `user:` plus the workspace user name **exactly as the workspace reports it for that person**,
   letter case included: the person signs in, or you read it with `databricks current-user me` on their profile
   (`userName`), or in the workspace's user list. Batten at the pin (`0f4595d0`) compares the entries with letter case kept (from its pull request 338 it compares
   without case, and refuses an entry that is not `user:` in lower case plus a name without white space or control
   characters, at most 128 characters), and the step script builds `--as` from the name the same way, so **at the pin an
   author written with another spelling is not stopped**; the exact spelling is right under both.
   Quoin does not change the case. An empty list is possible only by saying so, with `--no-authors --settings "$SRC/deployment/quoin-settings.json"`, which writes the statement into that file (other
   keys kept), takes the authors line out of `app.yaml` and prints that the stop on self-approval is off for this
   release (a one-person rehearsal needs it); without either the script writes nothing. Given `--author` and `--settings`, it takes
   the statement out of the file. The local host and development runs do not need the variable; the check is Quoin's Databricks
   entries only. On the shared person role use `deploy/shared/app.yaml` as the template (it has no `--endpoint`).
   The authors are fixed when the App first submits this revision's requests, which is its first start: a list set
   later changes nothing for that revision, and a mistake needs a new release revision. Quoin passes batten no list
   of its own, so the variable is the only source (batten refuses to start when both are set and differ), and for
   scheduled jobs (step 9) the same value goes to each job as `--setting BATTEN_MANIFEST_AUTHORS=<the value of app.yaml>` of `job-definitions` (step 9); batten hands a job only the names of its own list, and this is one. The host logs a warning at start when the
   configured authors are not the ones recorded for its revision.

### 4. Provision the stores

As the provisioning identity, inside the workspace. Every command of this step and the next needs
`BATTEN_PROVISION_USER`, the identity's database role; `BATTEN_ENVIRONMENT_SHA256`, the digest of
step 3; and `BATTEN_POSTGRES_RESOURCE`, which is `postgres:quoin`.

```sh
python -P -m batten.hosting.databricks stores-migrate quoin.bab deployment --login <app role> \
  --login <approver's role> --platform-extension vector
```

Every operator command of steps 4 and 5 is written as `python -P -m batten.hosting.databricks`, run by the
interpreter of the operator venv of step 3 ([in the workspace](#running-a-database-step-inside-the-workspace)).
These commands check the `databricks-operator` profile, not the App's: an App environment is refused here and an
operator environment is refused by the App. The `-P` is required, and the `batten-databricks` script is refused
because its folder is then on `sys.path`.

`--platform-extension vector` accepts that every role of the database can run pgvector's functions. On
Lakebase the platform owns them, so nobody else can close them. They only compute on values the caller
already has. Give the option on every later run too. Leave it out when the release has no document
search: it is refused when nothing needs the extension.

The `<app role>` is the App's application id, which is also its role. The second `--login` lets the approver read the permission requests in step 7; without it their
command answers `store role membership missing`. `lakebase-probe` is not used here: it reads the
variables that only the running App has. Do not use `--provision`: it refuses a release with UMF tables, its `--check` and `--create-login-role`
included.

The stores come before the tables. The other order also works, but then no table upgrade is
possible until the accepted lists below are changed.

### 5. Install the tables

1. Copy `deploy/table-configuration.json` to `$REL`. It holds the schema and role names of Quoin's model
   and three lists of what the platform owns, which UMF otherwise refuses. Run these two queries in the
   database and put the reader role's real name in place of `databricks_reader_fill_in`. It ends
   in the database's own number, so read it every time. Check that the other two names exist, and keep each list in ascending
   order. The query shows more roles of the platform; they get no rights on the tables, so leave them out:

   ```sql
   SELECT rolname FROM pg_roles WHERE rolname LIKE 'databricks%';
   SELECT oid FROM pg_database WHERE datname = current_database();
   ```

   Remove `toleratedExtensions` when the release has no document search. **What this accepts:** the
   platform's superuser role can change or empty every table, the audit rows included, and its gateway
   and reader roles can read them.
2. Build the migration and its binding, **on your Mac**, with the operator venv of step 3. It reaches no
   database. It needs `BATTEN_ENVIRONMENT_SHA256` and `BATTEN_POSTGRES_RESOURCE`, as in step 4:

   ```sh
   "$REL/operator/bin/python" -P -m batten.hosting.databricks tables-prepare "$SRC/quoin.bab" "$SRC/deployment" \
     --configuration "$REL/table-configuration.json" \
     --prepared-migration "$REL/migration.json" --binding "$REL/binding.json"
   ```

   It prints `artifact-sha256`, `binding-sha256` and `approve-digest` for the install. Read
   `migration.json` first: `steps` is the SQL that will run, and `next.configuration` has the three lists.
3. `umf-migration-runtime` 0.10.24 is already in the operator venv; for the workspace job, copy the wheel
   downloaded in step 3 to the volume as well (the release `umf-v0.10.21` no longer exists). Copy
   `$REL-people.json` from step 2 of this page as `people.json`, unchanged.

**Everyone must be known now.** The first deployment has two named people, fixed by this install. A person
added later needs `tables-migrate --add-person` ([Routine Operations](#routine-operations)), which Quoin
has not rehearsed, so wait for the second person's address and user id. Admission by group waits for
Quoin to configure it ([FR-19](../01-frame/prd.md#subsystem-identity-personas-and-authorization)).

**The people here and in `identities.json` must be the same.** Someone on the roster who is not installed
can sign in, but every call that reads or writes a table is `unavailable`. This prints nothing when they
agree:

```sh
python3 - "$REL/identities.json" people.json <<'PY'
import json, sys
roster, tables = (json.load(open(name)) for name in sys.argv[1:])
named = {one["principal"] for one in roster["identityBindings"] if one["principal"].startswith("user:")}
for person in sorted(named ^ set(tables["people"])):
    print("only in one file:", person)
PY
```

```sh
python -P -m batten.hosting.databricks tables-migrate quoin.bab deployment --login <app role> \
  --prepared-migration migration.json --artifact-sha256 <sha> \
  --binding binding.json --binding-sha256 <sha> --approve-digest <plan digest> \
  --install --config people.json --config-sha256 <sha>
```

Take each hash from the reviewed files, not from the copy you are about to install. **Record the
`head` it prints**: the next upgrade needs it, and so does a retry after a lost answer
(`--expected-replay-head`).
A list that misses a name is refused with `external-authority-present` or `privilege-mismatch`, and
nothing is left behind.

Then let the App's login act as the batch role. Run this once, alone, after the install; repeating it is
safe:

```sh
python -P -m batten.hosting.databricks tables-migrate quoin.bab deployment --login <app role> --grant-batch
```

A release that declares entitlements or batch access to tables does not start without it. engagement-qa
declares both, because access records are written as the batch role. The loader of `--fabricated` and
the scheduled runs of the topic watch write as it too. The jobs use this same login, so one grant serves them and the App. No
install does this step for you.

### 6. Deploy the App

This step needs step 5: the App stops at start with `tables are not installed` until the tables are installed
and the batch role is granted. The batten wheels of step 2 must come from batten at `0f4595d02b9a890f8d51391adfb213292e68b5f6` (`$BATTEN_COMMIT`):
before batten pull request 296 the App's lock did not hold `umf-codegen`, and the App stopped at start with
`ModuleNotFoundError: No module named 'umf_codegen'`; before 318 an App needed `BATTEN_LAKEBASE_CA_FILE` to reach Lakebase.

Write `$SRC/app.yaml` with `scripts/prepare_app_yaml.py` (step 3, item 5; the other [settings](#settings) are in the template), then:

```sh
databricks sync "$SRC" "/Workspace/Users/<you>/$NAME" --full
databricks apps get "$NAME" -o json | jq -r .compute_status.state
databricks apps start "$NAME"            # only when that state is not ACTIVE
databricks apps deploy "$NAME" --source-code-path "/Workspace/Users/<you>/$NAME"
databricks apps logs "$NAME" --tail-lines 100
```

`$SRC` and the workspace folder must hold only the files of steps 2 and 3: no `pyproject.toml`, no `uv.lock`, and none of the scripts of the database steps (those live in a folder of their own). Start the App only when `$SRC` is complete. `apps start` deploys the bundle's source by itself, and a
source that cannot start leaves a pending deployment that blocks the next one. The first upload uses `--full`. A later `sync` without it sends only the changed files **and deletes the
files that are gone from `$SRC`**; read its `Action:` line ([standing operations, 2.1](standing-operations.md#21-only-quoin-changed)).
Exclude `.databricks`, the sync's state folder, from the comparison. Deploy the folder as
prepared: the host's check cannot detect code that ran at install time from another file (ADR-024,
decision 4), so compare the uploaded folder with `$SRC` before `apps deploy`.

**The first start is expected to fail.** The host records the permissions the release asks for and
refuses to run while one is pending.

### 7. Approve the permissions

Batten's `permissions approve-release` approves the pending requests of one release whose keys are on a list the
operator agreed to. **That list is committed in this repository**, one file for each set of workflows
(`deploy/expected-requests/`), in the format of `permissions check --manifest` (`{"requests": [{"key": ...}]}`),
and a unit test fails when a file differs from what the release declares. The control is "approve only what the
list holds": the list is reviewed with the release, not typed at the keyboard, and batten's command approves nothing
outside it.

1. **Choose the file.** Copy the file named for the workflows of the release, `engagement-qa.json`,
   `engagement-qa+topic-watch.json` and so on, with `.fabricated` before `.json` for a release built with
   `--fabricated`, to the volume as `expected-requests.json`. A release variant that has no committed list (one
   built with `--no-document-search`, for example) cannot go through step 7 until its list has been committed
   through review: generated by `scripts/expected_requests.py` and covered by its test. The key
   `egress/host/<resource>` is the research provider's host, given with `--resource`.
2. **Run the command through the step script**, as one job with these settings (the volume holds `quoin.bab`,
   `deployment/` and `expected-requests.json`):

   ```json
   {
     "volume": "/Volumes/<catalog>/<schema>/<volume>",
     "endpoint": "projects/<name>/branches/production/endpoints/primary",
     "host": "<endpoint host>",
     "scope": "<name>",
     "credential": "BATTEN_DATABASE_URL",
     "ledger": true,
     "env": {"BATTEN_ENVIRONMENT_SHA256": "<digest>", "BATTEN_POSTGRES_RESOURCE": "postgres:<name>"},
     "args": ["permissions", "approve-release", "quoin.bab", "deployment",
              "--expect", "expected-requests.json"]
   }
   ```

   Add `"--resource", "<provider host>"` when the list has `egress/host/<resource>`. Adding `"--dry-run"` first is an
   optional look with the same settings: it decides nothing and does not promise the real run. The command prints one
   JSON line for each pending request of the release, then a summary line; its exit status is the step's.
3. **What the command does in each case**, at batten `0f4595d0` (336 is in it), and what the operator does:

   | Case | The command | The operator |
   |---|---|---|
   | A pending request of the release is not on the list | The listed ones are approved; this one stays pending (`left`, `not_expected`); exit 1 | Stop. Find out why the release asks for it and the list does not. Never choose a wider list to make the failure go away: change the release or have the list changed through review |
   | A key on the list was not requested | The pending, listed requests are approved first; the key is printed as `not_requested`, counted in the summary's `not_requested`, and the exit is 1 (`complete` is false) | Stop. See the paragraph below the table |
   | A request changed while the command ran (someone else decided it) | `failed`, `approval_conflict`; exit 1 (when the approver had already decided it, `left`, `needs_second_approver`) | Read the ledger state, then run the step again; nothing is forced |
   | A key on the list was denied, revoked, expired or withdrawn | A line with its status and reason `ended`; exit 1 | Stop and find out why |
   | The approver is the requester or an author of the release | `failed`, `approval_self`; nothing after it is tried | Have someone who is not an author run the step |
   | A request that needs a second approver (a credential) | `left`, `needs_second_approver`; exit 1 | A second, different person runs the step |
   | An approval fails | The run stops there; what was approved stands, the rest are `not_attempted`; exit 1 | Read the code, fix the cause, run the step again |
   | The release has no request at all | Exit 1 | Start the App once (step 6), or check the documents are the deployed ones |
   | Everything on the list is approved already | Exit 0, counted as `already_approved` | Nothing to do. Running the step again is the normal way on after a second approver or a stopped attempt |
   | The documents are not the deployed ones, or the arguments are wrong | Refused, exit 2 | Fix the settings |

   **A `not_requested` or `not_expected` line means stop.** Either the list in the repository is wrong or the release is.
   Nothing on the volume is edited by hand to make the step pass: regenerate the list in the repository with
   `scripts/expected_requests.py` at the pinned batten and have it reviewed like any other change, then copy the
   reviewed file again. **Only the list for the fabricated `engagement-qa` release has been compared with what a real host
   requests** (two runs, 21 requests for 21 keys, nothing else); the first install of any other set is that comparison,
   and a line like these in it is a finding about the list, not an operator mistake.

4. **The approver is the job's run-as identity, and the settings decide nothing about it.** The step script itself puts
   `--as user:<that identity's user name>` right after the name of `approve`, `approve-release`, `reject`,
   `revoke` and `prune` (the subcommands whose parser requires `--as`; a test compares the list with batten's), and refuses a settings file that holds an argument `--a` or `--as` (or either with `=`), so that no
   abbreviation can choose another approver. The identity is the one who submits the job, or the `run_as` of the
   submit settings. The ledger key goes only to batten's `permissions` command (`ledger: true` is refused with
   `script`, and with any other command). Batten takes `--as` as given and refuses it only when it is the requester
   or one of the release's authors, so **the person who runs step 7 must not be an author of the release**: who
   counts as an author is [step 3](#3-prepare-and-review-the-deployment-documents), item 5. To approve one request
   by hand, with the same job form: `permissions list --status pending`, then `permissions approve -- <request id>`.

   The `args` child, the only one that holds the ledger key, runs isolated (`python -I`), so that no `PYTHON*`
   variable and no user site can load code into it; a settings `env` key that starts with `PYTHON` is refused. **Write
   access to the volume is the boundary:** whoever can write the volume controls the wheels and
   `operator-requirements.txt` the environment is built from, and these rules guard against a wrong settings file, not
   against that person.

What each group of requests is for. The keys are in the files, not here; a test fails when this column and the files
disagree about a group:

| Keys beginning | Why | For |
|---|---|---|
| `agent/session/`, `agent/tool/` | The agent and each of its tools | Every workflow |
| `model/alias/` (`assistant`; with the watch also `screening`, the model called as the application) | The model, called as the person | Every workflow |
| `vector/resource/` | Document search | engagement-qa, unless the release leaves the search out |
| `egress/host/` | Public pages, through the research provider | Research, watch |
| `jobs/run-as/` | Scheduled runs | Watch |
| `notify/channel/` | Mail about new findings | Watch |
| `people/read/` | Whether a watch's owner is still on the roster, asked by every scheduled run. The owner's decision on it (D8) is open; without it every run fails | Watch |
| `tables/batch/` for engagement-qa: the writes and reads of `BATCH_TABLES` in `access.py` | Who may read an engagement, when that changes | engagement-qa |
| `tables/batch/` for the watch | What a scheduled run reads and writes | Watch |
| `tables/batch/` (`add_engagement`, `add_document`) | The fabricated records | `--fabricated` only |

**How an approver tells a fabricated release.** A fabricated release has the requests marked `--fabricated`
only in the table above (`tables/batch/add_engagement` and `.../add_document`, the loader's writes). If
the release has company-research, its host request reads `egress/host/public-web.example`, the placeholder,
and its research answers are recorded pages about invented companies. Approve those only on a test
deployment. A release for real use has neither.

A request that names a secret needs two approvers. Approvals for outside hosts, credentials and
scheduled runs end after 90 days. Deploy the App again when none is pending.

### 8. Check it

This step needs steps 5 and 6: the page, the records and the smoke test need the installed tables and a running App. With one person only, the smoke test reports the two checks that need a second person as `not run`; the owner has said to
skip those checks for now, so that is the expected result of a first deployment.

1. Each test person opens the App once in a browser and consents to its scopes.
2. Fill the empty tables. The person with the role `loader` does this once, with their own token in
   `QUOIN_TOKEN`:

   ```sh
   APP=https://<the App's address>
   # the key must be a lowercase UUID (32 to 36 of a-f, 0-9 and "-"); any other text is `invalid_key`.
   # Keep one value for this call: the same key answers again without repeating the write.
   curl -sS "$APP/api/operations/load_fabricated_records" -H @- -H "origin: $APP" \
     -H 'content-type: application/json' \
     -d '{"inputs": {}, "phase": "invoke", "key": "<a UUID in lower case>"}' <<< "authorization: Bearer $QUOIN_TOKEN"
   ```

   It answers `succeeded` with the number of records and changes nothing when repeated. It writes as the
   batch role, and names as readers the people that step 5 installed.
3. Run the smoke test. Give the tokens through the environment only:

   ```sh
   QUOIN_TOKEN=$(databricks auth token --profile person-one | python3 -c 'import json,sys;print(json.load(sys.stdin)["access_token"])') \
   QUOIN_SECOND_TOKEN=$(databricks auth token --profile person-two | python3 -c 'import json,sys;print(json.load(sys.stdin)["access_token"])') \
     python3 scripts/smoke_workspace.py https://<the App's address>
   ```

   Each person signs in to their own profile. Person one has the first role of
   `deploy/people.example.json` and person two the second: the test expects person one to read a
   document that person two is refused. If they use different machines, each runs it alone and the two
   checks that need both are reported as `not run`; then try those by hand. The test starts one agent
   session and asks one question.
4. Restart the App. Run the test again, then check that the audit record kept both runs:

   ```sql
   SELECT at, operation, status FROM batten_store.audit_events ORDER BY seq DESC LIMIT 20;
   ```

   In the workspace, `deploy/job/audit.py` runs it as a step (`script`), and first prints the number of rows and the
   first row's time: the number grows and the time stays when the rows from before the restart are kept.

5. Keep the output out of this repository. It is operational data.
6. When a test deployment is no longer needed, remove
   [everything it created](deployment-checklist.md#what-is-created-and-removed-afterwards).

### 9. Create the scheduled jobs (topic watch only) **(waits)**

Quoin's scheduled operations have hooks, so batten's own job command refuses them. Each job starts
from Quoin's entry point, `novirhyza-quoin:novirhyza-quoin-job` (`jobs.py`), which calls batten's
`job_main` with the same bindings builder as the App. It is written and tested on the local host, not
yet on a workspace. It refuses plainly, before any run, when a setting or a secret is missing, or
while the research provider is not chosen (D3), because a run would be bound to a host that is
nobody's; the mail channel is D4.

**Whether scheduled runs may look a person up is not decided (D8).** Every scheduled run asks whether
its watch's owner is still admitted. The question batten answers (PRs 144 and 160, in the pin) tells a
job whether one person is on the roster the deployment was prepared with, plus invitations, and which
roles they hold. It gives no name or address and cannot list people, and it does not read live
workspace membership: "admitted" means "on the roster". The approval of `people/read/roster` in the
table of step 7 is the only switch, and it carries the owner's decision, which is still open. While it
is not approved every scheduled run fails, with batten's code (`owner_check_failed:permission_denied`
or `owner_check_failed:not_declared`, for example), and collects nothing, calls no model and sends
no alert; so **do not create or resume the schedules before it is approved.** Revoking it stops scheduled
work visibly in the same way, and never reads as "the owner left". A person who is not on the roster
(or whom batten says it can never answer for, `not_known`) is not a failure: the run is skipped as
`owner_not_active`, and as `owner_role_missing` when the owner is on the roster without the `member`
role. What a person sees depends on where the question was refused. At the first check, before anything is
kept, the run writes no `watch_runs` row: the page shows no run for that day, and the next run, which
is made as usual, shows a window that starts at the last run the page does have. At a recheck during a
run, or at an alert recipient, the run's row is already there with an empty `run_skipped`: the page
shows an ordinary run whose remaining sources were not attempted, and the alerts not yet sent stay
`waiting` for the next run. The page does not say that the run failed. The operator sees the failed run of `run-watch` in the workspace, with the status and code in its output,
and the audit record of the roster question.

**The settings file** is `quoin-settings.json` in the deployment folder, beside the other files the
job is given, and the operator can read it back. A stopgap, because batten 0.1.0a5 takes job settings
only for its own fixed names. Whether batten's start check accepts an extra file in that folder has
**not been checked on a workspace**:

```json
{"model_endpoint": "<serving endpoint>", "model_tokens": 100000,
 "secret_scope": "<the value of $NAME>"}
```

Write `secret_scope` from `$NAME`, the scope of step 2. It is required, and a file without it is refused. **The secret scope** holds the two real secrets, as
keys `ledger-key` and `host-material`. A job reads them when the compute has not set
`BATTEN_LEDGER_KEY` and `BATTEN_HOST_MATERIAL`.

A release with the topic watch binds `screening` as the application in the App process too, not only
in the job; only scheduled code calls it, and `assistant` stays the person's in both.

A release with the topic watch needs a mail channel file, given to the release writer as `--notify FILE`,
that names the channel `watch-alerts` with its templates; the writer refuses a file that does not, and
the host refuses to start without the channel. Which mail service stands behind it is decision D4. An
alert that is recorded and not sent within 14 days is marked `expired` and is never sent, so a later
channel does not send a backlog; the watch's alert counts show them.

**The jobs run as the App's own service principal**, and no other. The database has one runtime
login, the App's, and step 5 let that login act as the batch role.

1. Print the definitions, in the operator venv (`job-definitions` runs the operator check). There are three: `run-watch`, and the daily and weekly schedules that start
   it. `task.json` is the compute, with Quoin's and batten's wheels in its libraries or environment.

   ```sh
   python -P -m batten.hosting.databricks job-definitions "$SRC/quoin.bab" "$SRC/deployment" \
     --setting BATTEN_MANIFEST_AUTHORS=<the value in app.yaml, the same as the App's> \
     --task-template task.json --bundle-path <path> --deployment-path <path> \
     --entry-point novirhyza-quoin:novirhyza-quoin-job
   ```

   **Authors reach a job only this way.** A job refuses to start without them. Batten gives a job only the settings
   named on `--setting`, and `BATTEN_MANIFEST_AUTHORS` is one of its names. A release with no authors (`--no-authors`) passes no
   `--setting` for it; the job reads `"release_has_no_authors": true` from `quoin-settings.json` in the deployment folder
   (below), which `prepare_app_yaml.py --no-authors --settings` wrote. A job given both, or neither, refuses.

2. Create each one with `databricks jobs create --json @<file>`. Whoever does it needs
   `servicePrincipal.user` on the App's service principal, which the jobs run as. Pause both
   schedules in the workspace at once, until the check below has passed.
3. Let that principal start `run-watch`, because the two schedules start it once for each watch. It
   probably needs `CAN_MANAGE_RUN` on that job. **This has not been checked on a workspace.**

   ```sh
   databricks jobs update-permissions <run-watch job id> --json \
     '{"access_control_list": [{"service_principal_name": "<application id>", "permission_level": "CAN_MANAGE_RUN"}]}'
   ```

4. Give the principal `READ` on the secret scope. On serverless compute the entry point reads two
   secrets from there itself, `ledger-key` and `host-material`, and sets `BATTEN_LEDGER_KEY` and
   `BATTEN_HOST_MATERIAL` from them. Put `quoin-settings.json` in `$SRC/deployment` before the jobs run. Both must have the App's values. Neither can be a task
   parameter, because anyone who can see a job can read those, and batten refuses it.
5. Confirm one daily watch on the page, start the daily job by hand with
   `databricks jobs run-now <job id>`, and check that a `run-watch` run follows and that the page shows
   it. Only then, and only once `people/read/roster` is approved (step 7), resume the schedules: 06:00 UTC daily, and 06:00 UTC on Mondays for weekly watches.

## The shared person role

One database role serves every person, and the host signs each table call with who it is for (batten SD-035).
Nobody is added to the tables: the host admits a person on their first call, by the roster, an admitting group or
an invitation, and writes `people_seen` and one `identity:first_admission` audit row in the same transaction.
The database no longer separates people by role; the owner accepted that on 2026-12-21, and that the
platform's superuser role can read the signing key and so sign as anybody.

**Which release.** The model may use `owner`, `allow`, `deny`, `via` and `related` rules. UMF's first shared
release refuses group rules and `currentPrincipal`, so `tables-migrate --install` stops on a model that has them.
**Quoin's own model uses `currentPrincipal`**, so Quoin's release installs [per person](#first-deployment), until
UMF builds group rules for the shared role (batten SD-035 slice 7). Nothing converts one installation into the
other. This section is for a release that passes, and the stores binding it declares must list `audit` and
`identity`. For a release other than Quoin's, batten's `examples/shared-notes` is one, with its own README.

Quoin's own group rules are refused under the shared person role too, not only `currentPrincipal`: its model
says who may read an engagement by group, and the install would stop on those rules as well. Quoin's release
cannot use this role until UMF builds them.

Run the steps of [First deployment](#first-deployment) as written, except as listed here. The files are in
`deploy/shared/`.

| Step | On the shared person role |
|---|---|
| Set-up | Also `export LOGIN=quoin_host`: the one database login of the host, and the name of `identityHostLogin`. |
| 1 | Use `deploy/shared/databricks.yml`. The App has **no database resource**. Lakebase gives a login it makes for an App the `REPLICATION` attribute, which nobody can remove, and UMF refuses such a login as the host login (`identity-login-invalid`). Make four secrets before `bundle deploy`: `ledger-key` and `host-material` as in step 1, and `identity-key` and `database-url`, each with a placeholder (`printf pending \| databricks secrets put-secret "$NAME" identity-key`). Step 5 and A below replace them. |
| 1, after the deploy | Turn on password logins for the project, which are off by default: `databricks postgres update-project projects/$NAME spec.enable_pg_native_login --json '{"spec": {"enable_pg_native_login": true}}'`. Then do [A](#a-the-host-login), below. |
| 3 | Fill in `deploy/shared/data-binding.json` (it names no endpoint: the connection string is in the App's secret). The roster, `identities.json`, is as before and still names who may sign in. There is no `people.json`: use `deploy/shared/roles.json`, which is `{"people": {}, "memberships": {}}`. |
| 4 | `stores-migrate ... --login "$LOGIN"` in place of the App's application id. The stores' runtime login is the host login. |
| 5 | Use `deploy/shared/table-configuration.json`. The model's names come from the release, and `identityHostLogin` is `$LOGIN`. Skip the check that the roster and people agree, and the `people.json` copy. Install with `--config roles.json --identity-key-secret "$NAME/identity-key"`, and `--login "$LOGIN"`; `--grant-batch` is not needed, because the host login may act as the batch role. The install writes the key to the installation and to the secret in one transaction, and prints the key's id and a fingerprint, never the key. |
| 6 | Write `app.yaml` from `deploy/shared/app.yaml` with `scripts/prepare_app_yaml.py`; the template adds `BATTEN_IDENTITY_KEY` and `BATTEN_DATABASE_URL` and drops `ENDPOINT_NAME`. |
| 7 | As written: `permissions` runs no start check. A job of the deployment (step 9) needs the same two secrets. |
| 8 | Use the checks of [B](#b-check-it-with-two-people) in place of the smoke test's two-person checks. |

### A. The host login

As the provisioning identity, in a job, in the operator venv ([how](#running-a-database-step-inside-the-workspace)). The job does the whole of this and
prints none of it.

0. **Before anything else, check whether Lakebase records statements.** Verified on a throwaway Lakebase project
   (PostgreSQL 18.7) on 2026-12-25:

   - Lakebase preloads `pg_stat_statements`, and it records `ALTER ROLE ... PASSWORD` **with the password readable**
     whether or not the extension has been created in the database. So looking for the extension in `pg_extension`
     finds nothing while the statement is being recorded: that test is wrong and is not used.
   - No role an operator has can turn the tracking off, not even with `SET LOCAL`. The project owner can remove the
     record only by creating the extension and calling `pg_stat_statements_reset()`, which wipes every statistic of
     the project.
   - The server log does not get the statement (`log_statement` is `none`). Where `pgaudit.log` is not `none`
     (documented for workspaces with the compliance profile) the text goes to an audit table for good.

   The check is `extension_check.py` (the same settings as the login job, without `host_login`): it counts
   `pg_settings` rows named `pg_stat_statements.%`, and reads `pgaudit.log` (both readable by any role), and exits with an
   error naming each reason: the module is loaded, or `pgaudit.log` is not `none`. The login job prints a line in its
   output when the throwaway acknowledgment is used, so the run record shows that one was declared. `login.py` makes the same test first, and sets no password when it finds the module loaded; and it
   refuses **in every case** when `pgaudit.log` is anything but `none`: nothing acknowledges that.

   **A lasting installation stops here until the owner has decided** (a stored password, or the App signing in as
   itself). The check is not a protection: the statement is recorded anyway on Lakebase today, and the refusal only
   keeps the job from making a password that would be readable. The one exception is a **throwaway installation whose
   database project is deleted at the end of the run**: its settings file may carry, in `env`,
   `"QUOIN_THROWAWAY_INSTALLATION": "database-project-deleted-at-the-end"`, which is the only value accepted. Never
   set it for a deployment that stays up.
1. Create the login with nothing but `LOGIN`, and give it a long random password. `deploy/job/login.py` does
   this, and `deploy/job/step.py` (settings `"host_login": "<login>"`, `"script": "login.py"`) makes the password
   and writes the secret:

   ```python
   db.execute(sql.SQL("CREATE ROLE {} LOGIN NOREPLICATION NOSUPERUSER NOCREATEROLE NOCREATEDB NOBYPASSRLS")
              .format(sql.Identifier(login)))
   db.execute(sql.SQL("ALTER ROLE {} PASSWORD {}").format(sql.Identifier(login), sql.Literal(password)))
   ```

   **Lakebase accepts only a plaintext password here.** A SCRAM verifier made on the client is refused
   (`Neon only supports being given plaintext passwords`; found 2026-12-25). So the platform receives the password in
   plain text, and what its own logs keep cannot be ruled out from our side. Hence:

   - **Never set it by hand.** Not in the SQL editor, a notebook, a shell or `psql`: their histories keep the
     text. Only this job sets it, and the password is never a job parameter and never printed.
   - **A failed `ALTER ROLE` can be logged with its full text** (by default PostgreSQL logs a statement that fails,
     `log_min_error_statement = error`). After any failure of that step, rotate the password by running the job again.
   - If the secret write fails after `ALTER ROLE` succeeded, the App's secret is stale and its calls fail: run the
     job again, which sets a new password and writes the secret.
2. Write the whole connection string to the `database-url` secret: `host`, `port`, `dbname`, `user`, `password`,
   `sslmode=verify-full` and `sslrootcert=/etc/ssl/certs/ca-certificates.crt`, with
   `WorkspaceClient().secrets.put_secret`. Never print it. The file path stays after batten pull request 318: 318 changes
   only the connection batten builds for the Lakebase pin, and a connection string that names its own
   `sslrootcert` is left as it is.

Rotating the password is a short outage: calls answer `503` from `ALTER ROLE ... PASSWORD` until a new
deployment (about 27 seconds on the development workspace), because UMF names exactly one host login.

### The key and the job's sign-in

`--identity-key-secret` writes the secret with `WorkspaceClient()`, in the command's child process, which
cannot sign in by itself (see [the job's script](#running-a-database-step-inside-the-workspace)). Give the
child `DATABRICKS_HOST` and `DATABRICKS_TOKEN` for that command (the setting `"workspace_auth": true` of
`deploy/job/step.py`). `--add-key` with a secret writes it too, so it needs `workspace_auth` as well. The token is
the job identity's full token for as long as it lasts, not a narrower one; it is in the child's environment only,
and is masked in the job's output. **Run 2026-12-25:** without them the install stopped with
`identity_key_store_failed` and installed nothing; with them it passed, and the secret then held the key.

A key change is two commands as the provisioning identity (`--add-key`, then `--remove-key OLD_ID` after every
instance has restarted); a host reads the key only at start. See batten's hosting guide, "Install on the
shared person role".

### B. Check it with two people

**Skipped for now:** the owner has said "Skip the two-person checks for now", so a first deployment does not wait
for this section. The refused-document check was run on the local host with two fabricated people (stand-in token
verifier, made-up groups); on a workspace it is not run, and the other person's sessions check has not been run
anywhere.

Each test person opens the App once in a browser and consents. Then:

1. Person one adds a note or any record of their own and lists their records. Person two lists theirs. Neither
   sees the other's. `people_seen` holds one row for each, and the audit record one `identity:first_admission`
   for each:

   ```sql
   SELECT subject FROM batten_store.people_seen;
   SELECT count(*) FROM batten_store.audit_events WHERE operation = 'identity:first_admission';
   ```
2. A person on the roster who was never installed anywhere reads and writes at their first call, with no
   `--add-person`, no restart and no change of the database.
3. Remove person two from `identities.json`, prepare and deploy again (steps 3 and 6), and have them call again.
   They are refused. Where a group admits people, taking someone out of the group ends their access within
   60 seconds on every instance.
4. A different `BATTEN_IDENTITY_KEY` stops the start with `the identity key is not one of the installation's`,
   and none stops it with `BATTEN_IDENTITY_KEY required`. Neither the key nor the password appears in the App's
   log, the audit record, `app.yaml` or any answer.

**Run 2026-12-25** on the development workspace with one person, by the steps above, with batten `main` at `e41cd13d`
(wheels built from it) and UMF 0.10.24, for the release of batten's `examples/shared-notes`: 1 passed (a person never installed anywhere listed and added their own notes at
their first call, no `--add-person`, no restart, no change of the database; `people_seen` held one row and the audit
record one `identity:first_admission`, and neither a second call, a restart nor a redeploy wrote another); 3 passed
as a redeploy (a roster without the person was refused at its first call with `denied`, and the same roster with them
again showed their notes); 4 passed for a different key (the start stopped with `the identity key is not one of the
installation's`, as the last line of a traceback). **Not run:** a second person, so that two people see only their own
rows is unproven on a workspace (native tests only); a refusal for `expired` (clock skew); no key at all; a group
admitting people; invitations; batch work and jobs (`--grant-batch` was not needed for a release with none, and
that is not shown for one with some).

## Running a database step inside the workspace

The database commands that reach Lakebase run as one-time serverless jobs, in a venv built from
`operator-requirements.txt` (the operator profile of batten ADR-025). Found on 2026-12-24 and 2026-12-25:

- The commands run batten's start check against the `databricks-operator` lock. Serverless compute has hundreds
  of packages the lock does not list, so a command run in the job's own environment stops with
  `dependency_unapproved`; a venv that holds exactly the operator file passes.
- The lock is for CPython 3.11 on Linux x86_64 (and macOS arm64). Serverless **environment version 2** is that
  (3.11.10, x86_64). Version 3 is Python 3.12, which the lock refuses. A classic cluster would do, but the
  development workspace does not let this operator create one.
- A notebook does not work: the kernel crashed on Quoin's locked `protobuf` 7 in the first rehearsal.

1. Create a schema and a volume in a catalog you may write to, both named after `$NAME`. They are on the
   [list of what to remove](deployment-checklist.md#what-is-created-and-removed-afterwards). Copy to the
   volume: `operator-requirements.txt`, the `wheels/` folder (the five wheels; the application's is not
   installed there), the `umf_migration_runtime` wheel **in a folder of its own, `runtime/`** (copying it to a path ending in
   `runtime/` made a file of that name; the script finds it with `--find-links`), `quoin.bab`, `deployment/`, and for
   step 5 `migration.json`, `binding.json` and `people.json` (on the shared person role, `roles.json`). Also the
   files of `deploy/job/` and the settings files of the steps: the volume is what the job copies.
2. Put the script `deploy/job/step.py` (it is the script described here, run on 2026-12-25) in a workspace folder **of its own** (`/Workspace/Users/<you>/$NAME-steps`, not
   the App's source folder) with `databricks workspace import <path> --file step.py --format RAW`. The job
   runs it with the path of a JSON file on the volume that holds the step's settings ([the keys](#the-settings-of-a-step)).
   The script, in the job's own process:
   1. copies the whole `volume` folder to local disk, makes a venv without pip (`python -m venv --without-pip /tmp/v`;
      `ensurepip` fails on serverless) and installs `operator-requirements.txt` into it with the job's pip
      (`python -m pip --python /tmp/v/bin/python install --no-cache-dir --find-links <the copied folder> -r
      operator-requirements.txt`, run in the folder that holds `wheels/`);
   2. asks the workspace for a database credential with `WorkspaceClient().api_client.do("POST",
      "/api/2.0/postgres/credentials", body={"endpoint": <endpoint>})` and builds a connection string of
      the operator's own role from it, ending `?sslmode=verify-full&sslrootcert=/etc/ssl/certs/ca-certificates.crt`. With
      `sslrootcert=system` the connection fails (`root certificate file ... does not exist`, or with psycopg 3.3.10
      `certificate verify failed`);
   3. for step 7, reads the ledger key with `WorkspaceClient().secrets.get_secret(<scope>, "ledger-key")`
      (the value comes back base64-encoded);
   4. runs the command in a child process of the venv, `/tmp/v/bin/python -I -m
      batten.hosting.databricks <command> ...`, with the connection string in `BATTEN_PROVISION_DATABASE_URL`
      (steps 4 and 5; do not also set `BATTEN_PROVISION_USER`, which batten then refuses) or in
      `BATTEN_DATABASE_URL` (step 7; the setting `credential`), and `BATTEN_ENVIRONMENT_SHA256` and `BATTEN_POSTGRES_RESOURCE` for
      steps 4 and 5. A child process cannot sign in to the workspace by itself, which is why the job
      passes it the connection string and no more. **Give the child an environment of its own** (`PATH`, `HOME`
      and these variables): the job's own `PYTHONPATH` makes the start check refuse it with `dependency_unapproved:
      ... sys.path entry ... is not the standard library`. `-I` (isolated: it implies the `-P` that the start check requires, and ignores every `PYTHON*` variable and the user site) is used for `args`, and `-P` for `script`;

   **Never print the credential or the ledger key, and never put one in a job parameter.**
3. Run it with `databricks jobs submit --no-wait --json @step.json`:

   ```json
   {
     "run_name": "quoin-test-1-step",
     "tasks": [{
       "task_key": "step",
       "environment_key": "step",
       "max_retries": 0,
       "disable_auto_optimization": true,
       "spark_python_task": {
         "python_file": "/Workspace/Users/<you>/quoin-test-1-steps/step.py",
         "parameters": ["/Volumes/<catalog>/<schema>/<volume>/<step>.json"]
       }
     }],
     "environments": [{"environment_key": "step", "spec": {"environment_version": "2"}}]
   }
   ```

   The job installs nothing itself: `databricks-sdk` is already in the environment, and everything else
   comes from the venv.
   **Set both `max_retries: 0` and `disable_auto_optimization: true` on every job.** With the platform's defaults the
   first attempt landed on aarch64 compute in 21 of 21 runs, stopped at pip
   (`THESE PACKAGES DO NOT MATCH THE HASHES`, a `manylinux2014_aarch64` wheel), and the platform repeated it once on
   x86_64. With both settings every observed run (51 of 51) was on x86_64, but Databricks' documentation promises no
   architecture. With `max_retries: 0` alone the platform still repeated the job once, and the command line drops
   `max_retries: 0` unless the other setting is there. **Nothing repeats a job by itself any more**: a job has one
   attempt, and when it fails, the operator runs the step again.
4. Read the result with `databricks jobs get-run <run id>`, which gives the task run id, and
   `databricks jobs get-run-output <task run id>`; the command's own output is in `logs`, after the pip output. Use
   `--no-wait` and poll. The script itself checks the architecture first and stops on anything but x86_64 with
   `wrong architecture` and exit 3, before pip: nothing was installed or run, so run the step again. On 2026-12-16
   the first attempt of step 4 aborted with `SIGABRT`. If an attempt of `--install` aborts with `SIGABRT` (not the
   architecture stop, which comes before any database work), find out whether it installed before anything
   else: look for the schema `quoin_app`. Delete the run afterwards with `databricks jobs delete-run <run id>`.

The same job answers the queries of step 5 (the platform's role names and the database's number) when the
script runs a short `psycopg` query in the venv in place of the batten command (`script`: `roles.py`); `deploy/job/audit.py` runs the query of step 8.4 that way.

### The settings of a step

`deploy/job/step.py` reads one JSON file, the only form: its path is the job's one parameter. A key not named here
stops the script before anything runs, with the key's name in the message: nothing is ignored. So does an `env`
that sets `PATH`, `HOME` or the variable named by `credential`, which the script sets itself (or any `PYTHON*` variable); `ledger` with `script` or with any command but batten's `permissions`; and an `--a` or `--as` in `args`, which the script adds itself, as `user:<the job's run-as identity>`, to `permissions approve`, `approve-release`, `reject`, `revoke` and `prune`; and a `PYTHON*` name in `env`, which the isolated child would ignore.

**A settings file never holds a secret.** It sits on the volume and `env` is copied to the child as written. The
credential, the ledger key, the host login's connection string, the new password and the job's token are made
or read by the script at run time, from the keys below, and are never put in the file.

| Key | Required | What it does |
|---|---|---|
| `volume` | yes | A volume folder, copied whole to local disk. It must hold `operator-requirements.txt`, `runtime/` (the `umf_migration_runtime` wheel), `wheels/`, the release's `.bab`, `deployment/`, and every file the step names in `args` or `script` (`migration.json`, `binding.json`, `people.json` or `roles.json`, `login.py`, `roles.py`, `extension_check.py`) |
| `endpoint` | yes | The Lakebase endpoint, `projects/<name>/branches/production/endpoints/primary`: the `endpoint` of the release's `data-binding.json` where the binding pins it (per person); on the shared person role, from `databricks postgres list-endpoints` |
| `host` | yes | The endpoint's host: the `host` of `data-binding.json`, or the one `list-endpoints` shows |
| `port` | no | Default `5432`: the platform's, the same for every project |
| `database` | no | Default `databricks_postgres`: the platform's default database; set it if the project's differs |
| `args` | exactly one of the two | The arguments of `python -P -m batten.hosting.databricks`, e.g. `["stores-migrate", "release.bab", "deployment", "--login", "<login>"]` |
| `script` | exactly one of the two | A Python file of the volume, run in the venv instead (`login.py`, `roles.py`). Giving both, or neither, stops the script before anything runs |
| `env` | no | More variables for the child (never a secret; never `PATH`, `HOME` or the `credential` variable), e.g. `BATTEN_ENVIRONMENT_SHA256` and `BATTEN_POSTGRES_RESOURCE` for steps 4 and 5. `QUOIN_THROWAWAY_INSTALLATION` with the value `database-project-deleted-at-the-end` is read by `login.py` only, for a throwaway installation (see [A](#a-the-host-login)) |
| `credential` | no | The variable that gets the database connection string. Default `BATTEN_PROVISION_DATABASE_URL`; `BATTEN_DATABASE_URL` for step 7 |
| `scope` | with `ledger`, `host_dsn` or `host_login` | The secret scope of the deployment |
| `ledger` | no | `true` puts `<scope>/ledger-key` in `BATTEN_LEDGER_KEY` (step 7). Only with `args` starting `permissions`: a script never gets the key |
| `workspace_auth` | no | `true` gives the child `DATABRICKS_HOST` and `DATABRICKS_TOKEN`, the job identity's full token, masked in the output: needed for `--identity-key-secret` and `--add-key` with a secret |
| `host_dsn` | no | `true` puts `<scope>/database-url` in `HOST_DSN`, for a check script |
| `host_login` | no | A login name: the child gets `HOST_LOGIN` and a new `NEW_PASSWORD`, and on success the script writes `<scope>/database-url` with the login's connection string |

```json
{
  "volume": "/Volumes/<catalog>/<schema>/<volume>",
  "endpoint": "projects/<name>/branches/production/endpoints/primary",
  "host": "<endpoint host>",
  "scope": "<name>",
  "args": ["tables-migrate", "<release>.bab", "deployment", "--login", "<login>", "--grant-batch"],
  "env": {"BATTEN_ENVIRONMENT_SHA256": "<digest>", "BATTEN_POSTGRES_RESOURCE": "postgres:<name>"}
}
```

**Step 7** (`credential`, `ledger`, and the approver the script adds) is described in step 7 above.

## Settings

In `app.yaml`. A value marked *secret* comes from a resource of the App, never from the file.

| Name | Value |
|---|---|
| `BATTEN_POSTGRES_RESOURCE` | `postgres:quoin`, as given in step 3 |
| `BATTEN_APP_ORIGIN` | The App's exact HTTPS address |
| `BATTEN_ENVIRONMENT_SHA256` | The digest from step 3 |
| `BATTEN_IDENTITY_VERIFICATION` | `token` |
| `BATTEN_AUDIT_DIRECTORY` | `/tmp/batten-audit`. The lasting copy is in the database |
| `ENDPOINT_NAME` | The Lakebase endpoint |
| `QUOIN_MODEL_ENDPOINT` | The name of the model serving endpoint (decision D2). It must be in the App's own workspace |
| `QUOIN_MODEL_TOKENS` | How many tokens each alias may use in a day, input and output (Quoin has one alias for people, `assistant`, and one for scheduled work, `screening`, each with this ceiling). Batten keeps the count in the database and refuses more. Each call to `assistant` first reserves its input and 16,384 tokens of output (`screening` reserves 1,024), so a value below about 20,000 refuses every question |
| `BATTEN_LEDGER_KEY` | *Secret* `ledger-key` |
| `BATTEN_HOST_MATERIAL` | *Secret* `host-material` |
| `BATTEN_MANIFEST_AUTHORS` | The release's authors as `user:<workspace user name>`, comma-separated, who then cannot approve its requests. Written by `scripts/prepare_app_yaml.py` from a required input ([step 3](#3-prepare-and-review-the-deployment-documents), item 5); the file in this repository holds a marked placeholder, never an author |
| `release_has_no_authors` (key of `quoin-settings.json` in the deployment folder, not a variable) | Optional: `true`, written by `scripts/prepare_app_yaml.py --no-authors --settings`: the deliberate statement that the release has no authors, so nobody is stopped from approving its requests. Never together with `BATTEN_MANIFEST_AUTHORS`; read by the App and by every job |
| `BATTEN_DATABASE_CONNECTIONS` | Optional; at least 3 with agents |
| `BATTEN_IDENTITY_KEY` | Optional: only [on the shared person role](#the-shared-person-role). *Secret* `identity-key` |
| `BATTEN_DATABASE_URL` | Optional: only on the shared person role. *Secret* `database-url` |

Apps sets `DATABRICKS_HOST`, and `PGHOST`, `PGDATABASE` and `PGUSER` from the database resource. Leave `PGPASSWORD` and
`BATTEN_DATABASE_URL` unset in the App, except on the shared person role, which has no database resource.

## Operator Entry Points

| Situation | Look at first | First command |
|---|---|---|
| The App does not start | Its log | `databricks apps logs "$NAME" --tail-lines 200` |
| A person reports an error | `/api/readiness`, signed in | `scripts/smoke_workspace.py` with your own token |
| A question stops without an answer | `batten_store.audit_events` for that time | The query in step 8 |
| A watch found nothing | The watch's coverage on the page, then the job's run | `databricks jobs list-runs --job-id <id>` |

Do not use `/healthz` from outside. The Apps proxy answers it with 200 whatever state the host is in.

## Dependencies and Failure Boundaries

| Dependency | If it fails | Signal | Action |
|---|---|---|---|
| Lakebase | Nothing works; no call runs without its audit record | Readiness 503 | Check the project; the host reconnects |
| Workspace sign-in check | Nobody is admitted | `identity` not `token` in readiness | Wait for the workspace |
| Model endpoint | The agent stops; records and the page still work | Turn ends `model_unavailable` | Check the endpoint and the person's `CAN QUERY` |
| Research provider | Research stops; a watch marks its sources as failed | Tool error; coverage | Wait; the next run tries again |
| Mail provider | Alerts are late; findings are kept | Alert counts on the page | Check the channel and its limits |
| Job scheduler | Watches do not run | No run at 06:00 UTC | Start the job by hand |

## Alert Triage

No alerts are set up. Until they are, these are the symptoms people report.

| Symptom | Likely cause | Check | Stop and escalate when |
|---|---|---|---|
| Everyone gets `denied` | Wrong roles in `identities.json`, or an old digest | The preparation script's warnings | The documents are the reviewed ones |
| One person gets `unavailable` on everything that uses a table | On the roster, but not installed | The check in step 5 | They are in both |
| Every read by one operation is `unavailable`, or every change is `uncertain` | The App runs another version of Quoin than the bundle, so its code does not know the operation | The wheel's version and the release commit | They are the same |
| Any other change is `uncertain` | It may have been made | Look at the record before anyone repeats it | The record does not show which |
| One person gets `not_entitled` on every engagement | The fabricated records were loaded before they were installed, or never | Their rows in `quoin_app.entitlements` | They are there |
| Every question fails, and the page and records work | The endpoint's name is wrong, it does not support tool calls, or the day's tokens are used | `QUOIN_MODEL_ENDPOINT`, `QUOIN_MODEL_TOKENS`; the model frames of the audit record | The name is right and another tool-calling client works |
| One person's questions fail, others' work | No consent or no `CAN QUERY` | `/api/credentials` as that person. `unknown` there is normal | Both are in place |
| The page stops updating | The Apps proxy closes a stream after about five minutes. The page reconnects by itself, so this is something else | Reload, then readiness | A reload does not help |
| A page of results is refused as invalid | `BATTEN_HOST_MATERIAL` changed or differs between instances | The App's secret resource | It is the same everywhere |
| The daily job ends with `some_watches_not_started` | The principal may not start `run-watch`, or that job does not exist | Its permission, step 9 | It has `CAN_MANAGE_RUN` and the job exists |
| Every scheduled run fails with `owner_check_failed:<code>` | `people/read/roster` is not approved, was revoked, or the lookup is unavailable (decision D8) | The failed `run-watch` runs; `permissions list` | The approval is in place |
| Scheduled runs are skipped | The owner is off the roster (`owner_not_active`) or lacks `member` (`owner_role_missing`) | The skip reason in `quoin_app.watch_runs` | The owner is on the roster |

## Common Incident Procedures

### The App does not start

1. Read the log. The host names the reason.
2. Match it: a pending permission → step 7. A missing schema or a model that is not the release's →
   steps 4 and 5. `run tables-migrate --grant-batch` → the last command of step 5. A digest that differs → step 3, then correct `app.yaml`.
3. Do not change the deployment documents by hand. Prepare them again and review them again.

Recovered when readiness says `ready` and the smoke test passes.

### Readiness fails

1. Read which part is not ready: `host`, `audit`, `agent_store` or `identity`.
2. `audit` or `agent_store`: check that the Lakebase project runs and the App's login can connect.
3. Restart the App once. Turns that were running become `interrupted`, and people can continue them.

Escalate if it is still not ready after one restart.

### Someone saw what they should not

1. Stop the App: `databricks apps stop "$NAME"`. Pause its jobs in the workspace.
2. Do not delete or reinstall anything. The audit record and the rows are the evidence.
3. Save what the audit record says about that person and time, outside this repository.
4. Tell the owner. Start again only when the cause is known and a test shows it is closed.

### A token or secret was exposed

1. A person's token: that person ends their sessions in the workspace.
2. `host-material`: replace it and restart. Open result pages stop working; nothing is lost.
3. `ledger-key`: stop the App and ask batten first. Approvals made under the old key cannot be read
   with a new one.

## Rollback and Recovery

**Roll back** when a new release fails the smoke test or someone loses access they should have. **Hold**
when only one person is affected or a provider is down.

1. If the release did not change the schema, deploy the previous source directory, which has its own
   environment SHA-256. Run the smoke test.
2. If it did, the previous release refuses to start, and there is no reverse migration. Stop the App
   and correct the problem with a new release. Before any upgrade with data worth keeping, make a
   Lakebase branch to return to. Returning to one has not been tried.
3. Pause the jobs first if the release changed them; they read the same documents.

Recovered when readiness says `ready`, the smoke test ends with status 0, and one person confirms their
own records are there.

## Routine Operations

| Operation | When | How | Verify |
|---|---|---|---|
| Upgrade the tables | A release changes the model | Step 5, with three changes: `tables-prepare` also takes `--previous-model`, `--previous-migration` (the file of the last install or upgrade) and a new `--migration-id`; `tables-migrate --plan` gives the head; and `tables-migrate` takes `--expected-head <head>` in place of `--install` and its config. The commands are in batten's hosting guide, "Upgrade UMF tables" | It prints a new head; record it. Not rehearsed by Quoin |
| Remove a person | They may no longer use Quoin | Take them out of `identities.json`, then steps 3 and 6. They stay in the tables' list of people, so the check in step 5 then names them | They can no longer sign in |
| Add a person | They should use Quoin | Add them to `identities.json` (steps 3 and 6), then, as the identity that installed the tables, `tables-migrate --add-person <email> --user-id <workspace user id> --group <group>`, and restart the App: it reads the people when it starts. The command is in batten's hosting guide, "Add a person to installed tables". Someone only in `identities.json` can sign in, but every call that uses a table is `unavailable`. **On the [shared person role](#the-shared-person-role)** there is no such command (it refuses `shared_profile`): `identities.json` alone, steps 3 and 6 | It prints `added`; they can open their engagements. Not rehearsed by Quoin |
| Renew approvals | Before 90 days | `permissions list`, then step 7 | None pending |
| Withdraw a permission | It is no longer wanted | `permissions revoke <id> --as user:<email> --reason "..."` | The next call that needs it is refused |
| Look at the audit record's size | Monthly | Count the rows of `batten_store.audit_events` | Batten removes none |

### Change who may read an engagement

There is no page for this yet. Somebody with the role `access_admin`, and with an entitlement row
`manage` for that engagement, calls the operation with their own token in `QUOIN_TOKEN`. This keeps one
person away from one document until a given time:

```sh
curl -sS "$APP/api/operations/change_access" -H @- -H "origin: $APP" \
  -H 'content-type: application/json' -d '{"phase": "invoke", "key": "<uuidgen, in lower case>",
  "inputs": {"engagement_id": "<id>", "change": "add", "person": "user:<email>",
  "document_id": "<id>", "expires_at": "2027-01-31T17:00:00Z"}}' <<< "authorization: Bearer $QUOIN_TOKEN"
```

Leave out `document_id` for the whole engagement and `expires_at` for no end. `"change": "remove"` ends
an exclusion. Excluding another administrator from the whole engagement also ends their right to manage it.

- `succeeded` means that it is in force. `"subject_known": false` means that Quoin has no such person:
  check the spelling.
- After `uncertain` or `unavailable`, send the same call with the same key again.
- `own_access`: it is about you, or it would close the engagement to you. Somebody else must do it.
- `key_reused`: this key already belongs to another change. Make a new one.
- `team_not_known`: a deployment cannot list a group's members yet, so `"team"` in place of `"person"`
  works only on the local host.
- No operation writes a `manage` row. The fabricated loader gives them to the person installed as
  `quoin_lead`, and to nobody when no one is.

## Escalation and Communications

1. Quoin: an issue in this repository, with codes and ids only. No names, addresses or record text.
2. Batten, UMF or Tether: an issue in that repository, under the same rule.
3. Workspace, Lakebase or model endpoint: the workspace administrator.
4. A data incident: the owner, directly.

## References

- [Deployment checklist](deployment-checklist.md)
- [Standing operations](standing-operations.md): roles, updates, table upgrades, people, approvals, monitoring
- [Asking the audit record](audit-queries.md): the queries, what a row holds, and retention as it is
- [Architecture](../02-design/architecture.md#deployment)
- [ADR-005](../02-design/adr/ADR-005-embedded-on-databricks-prototype-on-local-postgresql.md) and
  [ADR-011](../02-design/adr/ADR-011-scheduled-work-uses-batten-drivers.md)
- batten's developer guide: `hosting.md`, `jobs.md`, `permission-requests.md`
- Monitoring: not designed yet
