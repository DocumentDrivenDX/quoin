"""Step 7, in one job: approve every pending permission request of the release being installed.

A stopgap: batten (at ffbec22c) has `permissions approve <request>` for one request and no command for all
the pending requests of a release. This script lists the pending requests, approves those whose application
and revision are the release's (the `release` of `deployment/environment.umf.json`, which the preparation
wrote), prints each one it approves, and leaves every other pending request untouched and lists it at the end.

Run it with the step script's `script` key. The approver is the environment variable `APPROVER`
(`user:<email>`); the database connection and the ledger key are the step's own."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path

Run = Callable[[list[str]], str]
ENVIRONMENT = "deployment/environment.umf.json"


def release(path: Path) -> tuple[str, str]:
    """The application id and the revision that batten puts on the release's requests."""
    document = json.loads(path.read_text())
    found = document["extensions"]["batten.environment"]["release"]
    return str(found["id"]), str(found["sha256"])


def command(arguments: list[str]) -> str:
    done = subprocess.run(
        [
            sys.executable,
            "-P",
            "-m",
            "batten.hosting.databricks",
            "permissions",
            *arguments,
        ],
        capture_output=True,
        text=True,
        env=os.environ,
    )
    if done.returncode:
        raise RuntimeError(
            f"permissions {arguments[0]} refused: {done.stderr.strip()[-300:]}"
        )
    return done.stdout


def pending(run: Run) -> list[dict[str, str]]:
    lines = run(["list", "--status", "pending"]).splitlines()
    return [json.loads(line) for line in lines if line.startswith("{")]


def approve_release(
    run: Run, application: str, revision: str, approver: str
) -> tuple[list[str], list[str]]:
    """Approves the release's pending requests. Returns the keys approved and the keys left."""
    approved: list[str] = []
    left: list[str] = []
    for request in pending(run):
        if request["application"] == application and request["revision"] == revision:
            run(["approve", request["request"], "--as", approver, "--note", "step 7"])
            print("approved", request["key"], flush=True)
            approved.append(request["key"])
        else:
            left.append(f"{request['application']} {request['key']}")
    return approved, left


def main() -> None:
    application, revision = release(Path(ENVIRONMENT))
    approved, left = approve_release(
        command, application, revision, os.environ["APPROVER"]
    )
    print(f"approved {len(approved)} request(s) of {application}")
    for name in left:
        print("left pending (not this release):", name)
    still = [
        r
        for r in pending(command)
        if r["application"] == application and r["revision"] == revision
    ]
    if still:
        sys.exit(f"{len(still)} request(s) of the release are still pending")


if __name__ == "__main__":
    main()
