"""Add a person to a Quoin deployment, or remove one: the ordered steps of the runbook's
"Standing operations" part, run one after the other.

    NAME=... SRC=... REL=... BATTEN=... QUOIN_MODEL_ENDPOINT=... DATABRICKS_CONFIG_PROFILE=... \\
      python3 scripts/person.py add --email robin@example.org --user-id 1001 --group harbor_team \\
        --app-role <application id> --volume /Volumes/<catalog>/<schema>/<volume>/<name> \\
        --workspace-path /Workspace/Users/<you>/<name> --steps-path /Workspace/Users/<you>/<name>-steps/step.py \\
        --dry-run

`--dry-run` prints every command and every file change and does none of them, no workspace call
included. Without it each step is printed, then done; the first failure stops the run, says which
steps are done and which are left, and exits with a status other than 0. `--from-step N` continues
from step N. The script takes no secret: no argument or file holds one, a token in the environment
is only passed on to the commands it belongs to, and any value of such a variable (and any token
that looks like one) is replaced by `***` in what it prints. Standard library only. Nothing about a
workspace is in this file: every name comes from the arguments or the environment of the runbook.

The steps are the ones the runbook writes out by hand, so read it first. What this script could not
check, because it never ran against a workspace, is marked *unverified* in the runbook.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import subprocess
import sys
import tempfile
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import IO, Any

EMAIL = re.compile(r"[^@\s]+@[^@\s]+\.[^@\s]+")
NAME = re.compile(r"[A-Za-z0-9_.-]+")
DIGEST = re.compile(r"\b[0-9a-f]{64}\b")
SECRET_NAME = re.compile(r"TOKEN|SECRET|PASSWORD|PASSPHRASE|KEY|CREDENTIAL", re.I)
SECRET_VALUE = re.compile(r"\b(dapi[0-9a-f]{32}|gh[pousr]_[A-Za-z0-9]{36}|sk-[A-Za-z0-9]{20,})\b|(?i:bearer)\s+\S+")
DIGEST_SETTING = re.compile(r"(\{name: BATTEN_ENVIRONMENT_SHA256, value: \")([^\"]*)(\"\})")


class Failed(Exception):
    """A step did not complete. The text holds codes and names only."""


PAUSED = 10  # the exit status of a run that stopped on purpose after step 6, not a success


class Pause(Exception):
    """The run stops here on purpose and carries on with --from-step. The text says why."""


class Usage(Exception):
    """The arguments or the environment are wrong. Nothing was run."""


@dataclass(frozen=True)
class Settings:
    action: str  # "add" or "remove"
    email: str
    user_id: str | None
    group: str | None
    roles: tuple[str, ...]
    key: str
    workspace_id: str | None
    app_role: str | None
    name: str
    src: Path
    rel: Path
    batten: Path
    endpoint: str | None
    resource: str
    volume: str | None
    workspace_path: str
    steps_path: str | None
    admin_profile: str | None
    with_jobs: bool
    digest: str | None

    @property
    def principal(self) -> str:
        return f"user:{self.email}"


def settings(argv: Sequence[str], env: Mapping[str, str]) -> tuple[Settings, bool, int]:
    parser = argparse.ArgumentParser(
        prog="person.py",
        description="Add or remove a person on a Quoin deployment (runbook: Standing operations).",
    )
    parser.add_argument("action", choices=["add", "remove"])
    parser.add_argument("--email", required=True, help="the person's workspace address")
    parser.add_argument("--user-id", help="their workspace user id (add)")
    parser.add_argument("--group", help="the group of the tables' list of people (add)")
    parser.add_argument("--role", action="append", help="a role of identities.json; default: member. Repeat for more")
    parser.add_argument("--key", help="the binding's key; default: the part of the address before @")
    parser.add_argument("--workspace-id", help="default: the one the existing bindings share")
    parser.add_argument("--app-role", help="the App's application id, its database role (add)")
    parser.add_argument("--volume", help="the folder of the step's volume, /Volumes/... (add)")
    parser.add_argument("--workspace-path", default=env.get("WORKSPACE_PATH"), help="the App's folder in the workspace; or WORKSPACE_PATH")
    parser.add_argument("--steps-path", default=env.get("STEPS_PATH"), help="the workspace file of the database step; or STEPS_PATH (add)")
    parser.add_argument("--admin-profile", default=env.get("ADMIN_PROFILE"), help="the profile that may grant CAN QUERY; default: the operator's")
    parser.add_argument("--jobs", action="store_true", help="the release has scheduled jobs: prepare with jobs.json")
    parser.add_argument("--digest", help="the new environment SHA-256, when the preparation's output cannot be read")
    parser.add_argument("--from-step", type=int, default=1, help="continue from this step after a failure")
    parser.add_argument("--dry-run", action="store_true", help="print every command and change, do none")
    try:
        found = parser.parse_args(argv)
    except SystemExit as stop:
        if not stop.code:
            raise  # --help
        raise Usage("") from None  # argparse has printed the problem

    missing = [name for name in ("NAME", "SRC", "REL", "BATTEN") if not env.get(name)]
    add = found.action == "add"
    if add and not env.get("QUOIN_MODEL_ENDPOINT"):
        missing.append("QUOIN_MODEL_ENDPOINT")
    needs = {"--workspace-path": found.workspace_path}
    if add:
        needs |= {
            "--user-id": found.user_id, "--group": found.group, "--app-role": found.app_role,
            "--volume": found.volume, "--steps-path": found.steps_path,
        }
    missing += [flag for flag, value in needs.items() if not value]
    if missing:
        raise Usage("missing: " + ", ".join(missing))

    email = found.email.strip().lower()
    problems = []
    if not EMAIL.fullmatch(email):
        problems.append("--email is not an address")
    if add and not str(found.user_id).isdigit():
        problems.append("--user-id is not a number")
    if found.workspace_id is not None and not found.workspace_id.isdigit():
        problems.append("--workspace-id is not a number")
    for flag, value in (("--group", found.group), ("--key", found.key)):
        if value is not None and not NAME.fullmatch(value):
            problems.append(f"{flag} holds a character outside letters, digits, . _ -")
    roles = tuple(found.role or ["member"])
    problems += [f"--role {role!r} is not a role name" for role in roles if not NAME.fullmatch(role)]
    for flag, value in (("--volume", found.volume), ("--workspace-path", found.workspace_path), ("--steps-path", found.steps_path)):
        if value is not None and not value.startswith("/"):
            problems.append(f"{flag} must be an absolute path")
    if found.digest is not None and not DIGEST.fullmatch(found.digest):
        problems.append("--digest is not a SHA-256 in lower-case hex")
    if found.from_step < 1:
        problems.append("--from-step starts at 1")
    if problems:
        raise Usage("; ".join(problems))

    return (
        Settings(
            action=found.action, email=email, user_id=found.user_id, group=found.group, roles=roles,
            key=found.key or re.sub(r"[^a-z0-9_.-]", "-", email.split("@")[0]),
            workspace_id=found.workspace_id, app_role=found.app_role, name=env["NAME"],
            src=Path(env["SRC"]), rel=Path(env["REL"]), batten=Path(env["BATTEN"]),
            endpoint=env.get("QUOIN_MODEL_ENDPOINT"),
            resource=env.get("BATTEN_POSTGRES_RESOURCE", "postgres:quoin"),
            volume=found.volume, workspace_path=found.workspace_path, steps_path=found.steps_path,
            admin_profile=found.admin_profile, with_jobs=found.jobs, digest=found.digest,
        ),
        found.dry_run,
        found.from_step,
    )


Runner = Callable[[Sequence[str]], "subprocess.CompletedProcess[str]"]


def _run(argv: Sequence[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(argv, capture_output=True, text=True, check=False)


@dataclass
class Context:
    """What a step may do: print, run a command, edit a file. In a dry run none of them does."""

    config: Settings
    dry: bool
    out: IO[str]
    env: Mapping[str, str]
    runner: Runner = _run
    digest: str | None = None
    number: int = 0
    _scratch: tempfile.TemporaryDirectory[str] | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        self.digest = self.config.digest

    def workdir(self) -> Path:
        """A folder for files this run makes; it is removed when the run ends."""
        if self.dry:
            return Path("<temporary folder>")
        if self._scratch is None:
            self._scratch = tempfile.TemporaryDirectory(prefix="person-")
        return Path(self._scratch.name)

    def close(self) -> None:
        if self._scratch is not None:
            self._scratch.cleanup()

    def say(self, text: str) -> None:
        print(self.hide(text), file=self.out)

    def hide(self, text: str) -> str:
        for name, value in self.env.items():
            if SECRET_NAME.search(name) and len(value) >= 6:
                text = text.replace(value, "***")
        return SECRET_VALUE.sub("***", text)

    def run(self, argv: Sequence[str], *, show: bool = True, dry_value: str = "") -> str:
        """Print the command, run it, print what it said, and return its standard output."""
        self.say("  $ " + shlex.join(argv))
        if self.dry:
            return dry_value
        try:
            done = self.runner(argv)
        except OSError as error:
            raise Failed(f"{argv[0]} could not be run: {type(error).__name__}") from None
        for text in (done.stdout, done.stderr):
            if show and text and text.strip():
                self.say("    " + self.hide(text.rstrip()).replace("\n", "\n    "))
        if done.returncode != 0:
            raise Failed(f"{shlex.join(argv[:2])} ended with status {done.returncode}")
        return done.stdout

    def write(self, path: Path, text: str, note: str) -> None:
        """Replace a file whole, by renaming a finished copy over it."""
        self.say(f"  edit {path}: {note}")
        if self.dry:
            return
        temporary = path.with_name(path.name + ".new")
        temporary.write_text(text)
        temporary.replace(path)

    def profile(self, admin: bool = False) -> list[str]:
        return ["--profile", self.config.admin_profile] if admin and self.config.admin_profile else []


Step = tuple[str, Callable[[Context], None]]


def bindings_after(document: dict[str, Any], who: Settings) -> tuple[dict[str, Any], str]:
    """The roster after the change, and a line that says what changed. Raises Failed when the
    roster does not allow it. Nothing here touches a file."""
    roster = json.loads(json.dumps(document))
    bound = {one["principal"]: one for one in roster["identityBindings"]}
    held = [r["role"] for r in roster["roles"] if who.principal in r["principals"]]
    if who.action == "remove":
        if who.principal not in bound:
            raise Failed(f"{who.principal} is not in the roster")
        roster["identityBindings"] = [b for b in roster["identityBindings"] if b["principal"] != who.principal]
        for role in roster["roles"]:
            role["principals"] = [p for p in role["principals"] if p != who.principal]
        return roster, f"remove {who.principal} (roles held: {', '.join(held) or 'none'})"
    workspaces = {b["subject"].partition("@")[2] for b in roster["identityBindings"]} - {""}
    workspace = who.workspace_id or (workspaces.pop() if len(workspaces) == 1 else None)
    if workspace is None:
        raise Failed("the workspace id is unknown: give --workspace-id")
    subject = f"{who.user_id}@{workspace}"
    taken = {b["subject"]: b["principal"] for b in roster["identityBindings"]}
    if taken.get(subject, who.principal) != who.principal:
        raise Failed("that user id is already bound to somebody else")
    if who.principal in bound and bound[who.principal]["subject"] != subject:
        raise Failed(f"{who.principal} is in the roster with another user id")
    if who.principal not in bound:
        if who.key in {b.get("key") for b in roster["identityBindings"]}:
            raise Failed(f"the binding key {who.key!r} is already used: give --key")
        roster["identityBindings"].append({"principal": who.principal, "subject": subject, "key": who.key})
    by_name = {role["role"]: role for role in roster["roles"]}
    unknown = [name for name in who.roles if name not in by_name]
    if unknown:
        raise Failed("the roster has no role " + ", ".join(unknown))
    for name in who.roles:
        if who.principal not in by_name[name]["principals"]:
            by_name[name]["principals"].append(who.principal)
    return roster, f"add {who.principal} as {subject} with roles {', '.join(who.roles)}"


def change_roster(ctx: Context) -> None:
    who = ctx.config
    path = who.rel / "identities.json"
    if ctx.dry and not path.exists():
        ctx.say(f"  edit {path}: {who.action} {who.principal} (the file is not there to read in this dry run)")
        return
    try:
        roster, note = bindings_after(json.loads(path.read_text()), who)
    except (OSError, ValueError, KeyError, TypeError) as error:
        raise Failed(f"{path} cannot be read as a roster: {type(error).__name__}") from None
    ctx.write(path, json.dumps(roster, indent=2) + "\n", note)


def grant_query(ctx: Context) -> None:
    who = ctx.config
    found = ctx.run(
        ["databricks", "serving-endpoints", "get", str(who.endpoint), "-o", "json", *ctx.profile(True)],
        show=False, dry_value='{"id": "<endpoint id>"}',
    )
    try:
        endpoint_id = str(json.loads(found)["id"])
    except (ValueError, KeyError, TypeError):
        raise Failed("the endpoint's answer has no id") from None
    body = {"access_control_list": [{"user_name": who.email, "permission_level": "CAN_QUERY"}]}
    ctx.run(
        ["databricks", "permissions", "update", "serving-endpoints", endpoint_id,
         "--json", json.dumps(body), *ctx.profile(True)],
    )


def prepare(ctx: Context) -> None:
    who = ctx.config
    command = [
        str(who.rel / "prep-venv/bin/python"), str(who.batten / "scripts/prepare_databricks_app.py"),
        str(who.src / "quoin.bab"), str(who.src / "deployment"), str(who.rel / "identities.json"), who.resource,
        "--capabilities", str(who.rel / "capabilities.json"), "--data-binding", str(who.rel / "data-binding.json"),
        "--embedded", "--wheels", str(who.src / "wheels"), "--operator-install", str(who.rel / "operator-requirements.txt"),
    ]
    if who.with_jobs:
        command += ["--jobs", str(who.rel / "jobs.json")]
    printed = ctx.run(command, dry_value="")
    if ctx.dry:
        ctx.digest = ctx.digest or "<the new environment sha-256>"
        return
    lines = [line for line in printed.splitlines() if re.search(r"environment.*sha-?256", line, re.I)]
    found = {digest for line in lines for digest in DIGEST.findall(line)}
    if len(found) == 1:
        ctx.digest = found.pop()
    elif ctx.digest is None:
        raise Failed(
            "the environment SHA-256 is not in the output; read it there, then run again with "
            f"--from-step {ctx.number + 1} --digest <it>"
        )


def set_digest(ctx: Context) -> None:
    path = ctx.config.src / "app.yaml"
    if ctx.dry and not path.exists():
        ctx.say(f"  edit {path}: BATTEN_ENVIRONMENT_SHA256 becomes {ctx.digest or '<the new environment sha-256>'}")
        return
    try:
        text = path.read_text()
    except OSError as error:
        raise Failed(f"{path} cannot be read: {type(error).__name__}") from None
    if len(DIGEST_SETTING.findall(text)) != 1:
        raise Failed(f"{path} must hold exactly one BATTEN_ENVIRONMENT_SHA256 setting, written as in deploy/app.yaml")
    digest = ctx.digest
    if digest is None:
        raise Failed("no digest: run the preparation step, or give --digest")
    ctx.write(path, DIGEST_SETTING.sub(lambda m: m.group(1) + digest + m.group(3), text),
              f"BATTEN_ENVIRONMENT_SHA256 becomes {digest}")


def refresh_volume(ctx: Context) -> None:
    who = ctx.config
    ctx.run(["databricks", "fs", "cp", "-r", "--overwrite", str(who.src / "deployment"), f"dbfs:{who.volume}/deployment"])


def lakebase(ctx: Context) -> tuple[str, str, str | None]:
    """The endpoint, host and database of the release's data-binding.json (the per-person binding),
    which are what the step script needs to reach the database."""
    path = ctx.config.rel / "data-binding.json"
    if ctx.dry and not path.exists():
        return "<endpoint of data-binding.json>", "<host of data-binding.json>", None
    try:
        found = json.loads(path.read_text())["settings"]
    except (OSError, ValueError, KeyError, TypeError):
        raise Failed(f"{path} cannot be read as a binding with settings") from None
    if not isinstance(found, dict) or "endpoint" not in found or "host" not in found:
        raise Failed(
            f"{path} is the shared person role binding (it has no settings.endpoint and settings.host): "
            "adding a person on it is not covered"
        )
    return str(found["endpoint"]), str(found["host"]), found.get("database")


def add_person_job(ctx: Context) -> None:
    """Submit the one-time job that runs `tables-migrate --add-person` as the provisioning identity."""
    who = ctx.config
    endpoint, host, database = lakebase(ctx)
    if ctx.digest is None and not ctx.dry:
        raise Failed("no digest: give --digest, the BATTEN_ENVIRONMENT_SHA256 now in app.yaml")
    # The one settings form of deploy/job/step.py; the runbook's "The settings of a step" documents each key.
    settings_file: dict[str, Any] = {
        "volume": who.volume,
        "endpoint": endpoint,
        "host": host,
        **({"database": database} if database else {}),
        "env": {"BATTEN_ENVIRONMENT_SHA256": ctx.digest or "<the new environment sha-256>",
                "BATTEN_POSTGRES_RESOURCE": who.resource},
        "args": ["tables-migrate", "quoin.bab", "deployment", "--login", str(who.app_role),
                 "--add-person", who.email, "--user-id", str(who.user_id), "--group", str(who.group)],
    }
    submit = {
        "run_name": f"{who.name}-add-person",
        "tasks": [{
            "task_key": "step", "environment_key": "step",
            # One attempt, so that a failure is read once and never repeated on other compute; the step
            # script stops on any machine but x86_64 (exit 3), and the operator runs the step again.
            "max_retries": 0, "disable_auto_optimization": True,
            "spark_python_task": {"python_file": who.steps_path, "parameters": [f"{who.volume}/add-person.json"]},
        }],
        "environments": [{"environment_key": "step", "spec": {"environment_version": "2"}}],
    }
    directory = ctx.workdir()
    for name, content in (("add-person.json", settings_file), ("submit.json", submit)):
        ctx.say(f"  file {directory / name}:")
        ctx.say("    " + json.dumps(content, indent=2).replace("\n", "\n    "))
        if not ctx.dry:
            (directory / name).write_text(json.dumps(content))
    ctx.run(["databricks", "fs", "cp", "--overwrite", str(directory / "add-person.json"), f"dbfs:{who.volume}/add-person.json"])
    ctx.run(["databricks", "jobs", "submit", "--no-wait", "--json", f"@{directory / 'submit.json'}"])
    if not ctx.dry:
        raise Pause(
            "the job was submitted and its result is not known. The run id is in the output of `jobs submit` above.\n"
            "  - Read the result: `databricks jobs get-run <run id>` gives the task run id, then "
            "`databricks jobs get-run-output <task run id>`. The job has one attempt and nothing repeats it: "
            "on `wrong architecture` (exit 3) nothing was done, so run the step again with --from-step "
            f"{ctx.number} --digest <the one in app.yaml>.\n"
            "  - Success is one JSON line from tables-migrate whose status is added, unchanged or repaired.\n"
            "  - State now: the App is not redeployed, so nobody has new access in the App. The endpoint grant is made; "
            "identities.json, app.yaml and the volume's deployment folder hold the new person.\n"
            f"  - After a success, continue with --from-step {ctx.number + 1}.\n"
            "  - If the job did not succeed, do not continue: read the error, fix it and run --from-step "
            f"{ctx.number} --digest <the one in app.yaml> again, or run `person.py remove` to take the roster back."
        )


def clean_volume(ctx: Context) -> None:
    """The settings file holds the person's address; the run it served has succeeded."""
    ctx.run(["databricks", "fs", "rm", f"dbfs:{ctx.config.volume}/add-person.json"])


def deploy(ctx: Context) -> None:
    who = ctx.config
    uploaded = ctx.workdir() / "uploaded"
    ctx.run(["databricks", "sync", str(who.src), who.workspace_path, "--full"])
    ctx.run(["databricks", "workspace", "export-dir", who.workspace_path, str(uploaded)])
    ctx.run(["diff", "-r", str(who.src), str(uploaded)])
    ctx.run(["databricks", "apps", "deploy", who.name, "--source-code-path", who.workspace_path])
    ctx.run(["databricks", "apps", "logs", who.name, "--tail-lines", "50"])


def remaining(ctx: Context) -> None:
    who = ctx.config
    ctx.say("  Not done by this script:")
    if who.action == "add":
        ctx.say("  - they open the App once and consent to its scopes;")
        ctx.say("  - an approver lists pending permission requests (runbook, step 7) and approves only what the table there allows;")
        ctx.say("  - their access to an engagement comes only from entitlement rows: until someone writes them, they read nothing.")
    else:
        ctx.say("  - they stay in the tables' list of people, so the check in step 5 names them: that is expected;")
        ctx.say("  - their CAN QUERY on the model endpoint stays until a workspace administrator removes it;")
        ctx.say("  - their entitlement rows and their database role stay; they cannot use them without signing in;")
        ctx.say("  - on the shared person role, their login stays pinned to their user id until `person-release` is run as the provisioning identity.")


def plan(who: Settings) -> list[Step]:
    roster = ("change identities.json", change_roster)
    prep = ("prepare the deployment documents again", prepare)
    digest = ("put the new digest into app.yaml", set_digest)
    ship = ("sync the folder, compare it with the source, deploy", deploy)
    if who.action == "remove":
        return [roster, prep, digest, ship, ("what is left to do by hand", remaining)]
    return [
        ("grant CAN QUERY on the model endpoint (a workspace administrator's profile)", grant_query),
        roster, prep, digest,
        ("copy the new deployment folder to the volume", refresh_volume),
        ("run tables-migrate --add-person in the workspace", add_person_job),
        ("remove the settings file (it names the person) from the volume", clean_volume),
        ship, ("what is left to do by hand", remaining),
    ]


def execute(
    who: Settings, dry: bool, first: int, out: IO[str], env: Mapping[str, str], runner: Runner = _run
) -> int:
    ctx = Context(who, dry, out, env, runner)
    steps = plan(who)
    if who.action == "add":  # before any step changes anything
        try:
            lakebase(ctx)
        except Failed as error:
            raise Usage(f"{error}. Nothing was changed.") from None
    if first > len(steps):
        raise Usage(f"--from-step {first}: there are {len(steps)} steps")
    ctx.say(f"{who.action} {who.principal}: {len(steps)} steps" + (" (dry run: nothing is run or changed)" if dry else ""))
    try:
        for number, (title, step) in enumerate(steps, 1):
            if number < first:
                ctx.say(f"[{number}/{len(steps)}] {title}: skipped")
                continue
            ctx.say(f"[{number}/{len(steps)}] {title}")
            ctx.number = number
            try:
                step(ctx)
            except Pause as why:
                ctx.say(f"PAUSED after step {number} (exit status {PAUSED}, not a success): {why}")
                return PAUSED
            except Failed as error:
                ctx.say(f"FAILED at step {number}: {error}")
                ctx.say(f"steps 1 to {number - 1} are done; after fixing it, continue with --from-step {number}")
                if who.action == "add" and number > 1 and first <= 1:
                    ctx.say(f"{who.email}'s CAN_QUERY on the model endpoint (step 1) stays granted; to undo it, ask a workspace administrator")
                return 1
    finally:
        ctx.close()
    ctx.say("dry run complete: nothing was run" if dry else "done")
    return 0


def main(argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None) -> int:
    env = os.environ if env is None else env
    try:
        who, dry, first = settings(sys.argv[1:] if argv is None else argv, env)
        return execute(who, dry, first, sys.stdout, env)
    except Usage as error:
        if str(error):
            print(f"person.py: {error}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
