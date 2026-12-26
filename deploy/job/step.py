"""One database step of the runbook, run as a one-time serverless job.

The settings file is documented in the runbook, "Running a database step inside the workspace".
For `permissions approve`, `approve-release`, `reject`, `revoke` and `prune` the script itself adds
`--as user:<the job's run-as identity>`; a settings file cannot name anyone else, and the ledger key goes only to
`permissions`."""

from __future__ import annotations

import base64
import json
import platform
import secrets
import shutil
import subprocess
import sys
import urllib.parse
from pathlib import Path
from typing import Any, cast

PYTHON = "/tmp/v/bin/python"
WORK = Path("/tmp/w")
ROOT_CERTIFICATES = "/etc/ssl/certs/ca-certificates.crt"
DATABASE = "databricks_postgres"
PORT = 5432
CREDENTIAL = "BATTEN_PROVISION_DATABASE_URL"
KEYS = frozenset(
    {
        "volume",
        "endpoint",
        "host",
        "port",
        "database",
        "args",
        "script",
        "env",
        "credential",
        "scope",
        "ledger",
        "workspace_auth",
        "host_dsn",
        "host_login",
    }
)
RESERVED = ("PATH", "HOME")
APPROVING = (["approve"], ["approve-release"], ["reject"], ["revoke"], ["prune"])
WRONG_ARCHITECTURE = (
    "wrong architecture: this attempt runs on {}; the lock is for x86_64. Nothing was installed or run, "
    "and nothing repeats the job by itself: run the step again."
)


def refuse_unusable(settings: dict[str, Any]) -> None:
    """Stops on a settings file that holds a key this script does not read, or an `env` that would replace
    the child's own PATH, HOME or credential variable (or any `PYTHON*` variable), one that does not give exactly one of `args` and
    `script`, `ledger` with anything but a `permissions` command, and an `--a` or `--as` in `args`. Nothing is ignored."""
    unknown = sorted(set(settings) - KEYS)
    if unknown:
        sys.exit("settings: unknown key " + ", ".join(repr(key) for key in unknown))
    loud = sorted(k for k in settings.get("env", {}) if k.upper().startswith("PYTHON"))
    if loud:
        sys.exit(
            "settings: env may not set "
            + ", ".join(loud)
            + "; the child runs isolated and would ignore it, and a PYTHON* variable could load code"
        )
    reserved = (*RESERVED, settings.get("credential", CREDENTIAL))
    clash = sorted(set(settings.get("env", {})) & set(reserved))
    if clash:
        sys.exit(
            "settings: env may not set " + ", ".join(clash) + "; the script sets them"
        )
    if ("args" in settings) == ("script" in settings):
        sys.exit("settings: give exactly one of args and script")
    if settings.get("ledger") and (
        "args" not in settings or settings["args"][:1] != ["permissions"]
    ):
        sys.exit(
            "settings: ledger is for batten's own `permissions` command only (args starting with "
            "`permissions`); a script never gets the ledger key"
        )
    for item in settings.get("args", []):
        if item.split("=")[0] in ("--a", "--as"):
            sys.exit(
                "settings: no argument may be --a or --as (or an abbreviation of it): the step script "
                "puts the approver, the job's run-as identity, in itself"
            )


def with_approver(arguments: list[str], user: str) -> list[str]:
    """For the `permissions` commands that take an approver, `--as user:<the job's run-as identity>` goes in
    right after the command's name. The settings never mention the approver."""
    if arguments[:1] != ["permissions"] or arguments[1:2] not in APPROVING:
        return arguments
    if not user:
        sys.exit("settings: the job identity has no user name to approve as")
    return [*arguments[:2], "--as", f"user:{user}", *arguments[2:]]


def connection(settings: dict[str, Any], user: str, token: str) -> str:
    return "postgresql://{}:{}@{}:{}/{}?sslmode=verify-full&sslrootcert={}".format(
        urllib.parse.quote(user, safe=""),
        urllib.parse.quote(token, safe=""),
        settings["host"],
        settings.get("port", PORT),
        settings.get("database", DATABASE),
        ROOT_CERTIFICATES,
    )


def child_command(settings: dict[str, Any], user: str) -> list[str]:
    """The args form, which may hold the ledger key, runs isolated (`-I`: no `PYTHON*` variable, no user site,
    no script folder on the path; batten's start check wants the last of these). The script form never holds
    the key and keeps `-P`."""
    if "args" in settings:
        return [
            PYTHON,
            "-I",
            "-m",
            "batten.hosting.databricks",
            *with_approver(settings["args"], user),
        ]
    return [PYTHON, "-P", str(WORK / settings["script"])]


def child_environment(
    settings: dict[str, Any], dsn: str, extra: dict[str, str]
) -> dict[str, str]:
    """The child's whole environment: nothing of the job's own, so that its PYTHONPATH cannot reach the
    start check. `extra` holds the secrets read for this step."""
    return {
        "PATH": "/usr/bin:/bin",
        "HOME": "/tmp",
        settings.get("credential", CREDENTIAL): dsn,
        **settings.get("env", {}),
        **extra,
    }


def host_connection(settings: dict[str, Any], password: str) -> str:
    return (
        "host={} port={} dbname={} user={} password={} sslmode=verify-full sslrootcert={}"
    ).format(
        settings["host"],
        settings.get("port", PORT),
        settings.get("database", DATABASE),
        settings["host_login"],
        password,
        ROOT_CERTIFICATES,
    )


def build_venv(work: Path) -> None:
    subprocess.run(["python", "-m", "venv", "--without-pip", "/tmp/v"], check=True)
    done = subprocess.run(
        [
            "python",
            "-m",
            "pip",
            "--python",
            PYTHON,
            "install",
            "--no-cache-dir",
            "-q",
            "--find-links",
            str(work / "runtime"),
            "-r",
            "operator-requirements.txt",
        ],
        cwd=work,
        capture_output=True,
        text=True,
    )
    print("pip", done.returncode, done.stdout[-1500:], done.stderr[-1500:], flush=True)
    if done.returncode:
        sys.exit(1)


def secrets_for(client: Any, settings: dict[str, Any]) -> dict[str, str]:
    extra: dict[str, str] = {}
    if settings.get("workspace_auth"):
        sign_in = client.config.authenticate()["Authorization"].removeprefix("Bearer ")
        extra["DATABRICKS_HOST"] = client.config.host
        extra["DATABRICKS_TOKEN"] = sign_in
    if settings.get("ledger"):
        raw = client.secrets.get_secret(settings["scope"], "ledger-key").value
        extra["BATTEN_LEDGER_KEY"] = base64.b64decode(raw).decode()
    if settings.get("host_dsn"):
        raw = client.secrets.get_secret(settings["scope"], "database-url").value
        extra["HOST_DSN"] = base64.b64decode(raw).decode()
    if settings.get("host_login"):
        extra["NEW_PASSWORD"] = secrets.token_urlsafe(32)
        extra["HOST_LOGIN"] = settings["host_login"]
    return extra


# Batten's release approval prints a line for each of ~20 requests (~330 characters each) and
# the first line is the one that names a refusal, so keep far more than a screen.
OUTPUT_KEPT = 100_000


def kept(output: str) -> str:
    return output[-OUTPUT_KEPT:]


def main() -> None:
    machine = platform.machine()
    print("machine", machine, flush=True)
    if machine != "x86_64":
        print(WRONG_ARCHITECTURE.format(machine))
        sys.exit(3)
    from databricks.sdk import WorkspaceClient

    settings = json.loads(Path(sys.argv[1]).read_text())
    refuse_unusable(settings)
    if WORK.exists():
        shutil.rmtree(WORK)
    shutil.copytree(settings["volume"], WORK)
    client = WorkspaceClient()
    if not Path(PYTHON).exists():
        build_venv(WORK)
    credentials = cast(
        "dict[str, Any]",
        client.api_client.do(
            "POST",
            "/api/2.0/postgres/credentials",
            body={"endpoint": settings["endpoint"]},
        ),
    )
    token = credentials["token"]
    hidden = [token]
    extra = secrets_for(client, settings)
    password = extra.get("NEW_PASSWORD")
    hidden += [value for key, value in extra.items() if key != "HOST_LOGIN"]
    user = client.current_user.me().user_name
    environment = child_environment(
        settings, connection(settings, user or "", token), extra
    )
    command = child_command(settings, user or "")
    done = subprocess.run(
        command, cwd=WORK, env=environment, capture_output=True, text=True
    )
    output = done.stdout + "\n" + done.stderr
    for value in hidden:
        output = output.replace(value, "<hidden>")
    print(kept(output))
    print("exit", done.returncode)
    if done.returncode == 0 and password:
        client.secrets.put_secret(
            settings["scope"],
            "database-url",
            string_value=host_connection(settings, password),
        )
        print("database-url written")
    sys.exit(done.returncode)


if __name__ == "__main__":
    main()
