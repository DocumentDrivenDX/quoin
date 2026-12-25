"""One database step of the runbook, run as a one-time serverless job.

The settings file is documented in the runbook, "Running a database step inside the workspace".
In `args`, the element `{approver}` after `--as` becomes `user:<the job identity's user name>`; a settings file
cannot name anyone else."""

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
APPROVER = "{approver}"
WRONG_ARCHITECTURE = (
    "wrong architecture: this attempt runs on {}; the lock is for x86_64. Nothing was installed or run, "
    "and nothing repeats the job by itself: run the step again."
)


def refuse_unusable(settings: dict[str, Any]) -> None:
    """Stops on a settings file that holds a key this script does not read, or an `env` that would replace
    the child's own PATH, HOME or credential variable, one that does not give exactly one of `args` and
    `script`, and an `--as` in `args` that is not followed by `{approver}`. Nothing is ignored."""
    unknown = sorted(set(settings) - KEYS)
    if unknown:
        sys.exit("settings: unknown key " + ", ".join(repr(key) for key in unknown))
    reserved = (*RESERVED, settings.get("credential", CREDENTIAL))
    clash = sorted(set(settings.get("env", {})) & set(reserved))
    if clash:
        sys.exit(
            "settings: env may not set " + ", ".join(clash) + "; the script sets them"
        )
    if ("args" in settings) == ("script" in settings):
        sys.exit("settings: give exactly one of args and script")
    given = settings.get("args", [])
    for place, item in enumerate(given):
        if item.split("=")[0] == "--as" and (
            item != "--as" or given[place + 1 : place + 2] != [APPROVER]
        ):
            sys.exit(
                f"settings: --as takes only {APPROVER}, the identity that runs the job"
            )


def with_approver(arguments: list[str], user: str) -> list[str]:
    """`{approver}` becomes `user:<the job identity's user name>`: the one way to say who approves."""
    if not user and APPROVER in arguments:
        sys.exit("settings: the job identity has no user name to approve as")
    return [f"user:{user}" if item == APPROVER else item for item in arguments]


def connection(settings: dict[str, Any], user: str, token: str) -> str:
    return "postgresql://{}:{}@{}:{}/{}?sslmode=verify-full&sslrootcert={}".format(
        urllib.parse.quote(user, safe=""),
        urllib.parse.quote(token, safe=""),
        settings["host"],
        settings.get("port", PORT),
        settings.get("database", DATABASE),
        ROOT_CERTIFICATES,
    )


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
    if "args" in settings:
        command = [
            PYTHON,
            "-P",
            "-m",
            "batten.hosting.databricks",
            *with_approver(settings["args"], user or ""),
        ]
    else:
        command = [PYTHON, "-P", str(WORK / settings["script"])]
    done = subprocess.run(
        command, cwd=WORK, env=environment, capture_output=True, text=True
    )
    output = done.stdout + "\n" + done.stderr
    for value in hidden:
        output = output.replace(value, "<hidden>")
    print(output[-6000:])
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
