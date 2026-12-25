"""Step 7, in one job: batten's `permissions approve-release`, run so that a release that asks for anything
off the committed list, or fails to ask for something on it, approves nothing.

Batten's command approves the pending requests of the release whose keys are in `--expect`, leaves the others
pending (`not_expected`) and exits 1; and it reports an expected key the release never asked for
(`not_requested`) without failing. So this script first runs it with `--dry-run` and goes on only when every
pending request of the release would be approved and every expected key is pending or approved already. It
then runs the real command and passes on its output and its exit status.

The settings give the volume's files (`quoin.bab`, `deployment/`, `expected-requests.json`, a copy of one file
of `deploy/expected-requests/`) and, in `env`, `BATTEN_ENVIRONMENT_SHA256`, `BATTEN_POSTGRES_RESOURCE` and
`RESOURCE` (the research provider's host, for the `<resource>` key; leave it out when the list has none).
The approver is `APPROVER`, which the step script sets to the identity that runs the job."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections.abc import Callable

Run = Callable[[list[str]], tuple[int, str, str]]
BUNDLE, DEPLOYMENT, EXPECT = "quoin.bab", "deployment", "expected-requests.json"


def command(arguments: list[str]) -> tuple[int, str, str]:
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
    return done.returncode, done.stdout, done.stderr


def arguments(approver: str, resource: str, *, dry_run: bool) -> list[str]:
    return [
        "approve-release",
        BUNDLE,
        DEPLOYMENT,
        "--as",
        approver,
        "--expect",
        EXPECT,
        *(["--resource", resource] if resource else []),
        *(["--dry-run"] if dry_run else ["--note", "step 7"]),
    ]


def lines(output: str) -> list[dict[str, object]]:
    return [json.loads(line) for line in output.splitlines() if line.startswith("{")]


def problems(found: list[dict[str, object]]) -> list[str]:
    """What stops the real run, from a dry run's lines: one text for each, naming the key."""
    summary = found[-1] if found and found[-1].get("summary") else {}
    out: list[str] = []
    if not summary.get("found"):
        out.append(
            "nothing of the release is pending: start the App once, or this is not its release"
        )
    for item in found:
        if item.get("summary"):
            continue
        status, reason = item.get("status"), item.get("reason", "")
        if status == "would_approve" or reason == "needs_second_approver":
            continue
        if status == "not_requested":
            out.append(f"expected but not requested: {item['key']}")
        elif reason == "not_expected":
            out.append(f"requested but not on the list: {item['key']}")
        else:
            out.append(f"{item['key']}: {status} {reason}".rstrip())
    return out


def approve(run: Run, approver: str, resource: str) -> int:
    """The exit status of the step. Prints the dry run's refusals, or the real run's lines."""
    code, out, err = run(arguments(approver, resource, dry_run=True))
    if code == 2:
        print("permissions refused:", err.strip()[-300:])
        return 2
    stopped = problems(lines(out))
    if stopped:
        print("approved nothing; the dry run found:")
        for text in stopped:
            print(" ", text)
        return 1
    code, out, err = run(arguments(approver, resource, dry_run=False))
    print(out, end="")
    if err.strip():
        print(err.strip()[-300:])
    return code


def main() -> None:
    approver = os.environ.get("APPROVER", "")
    if not approver:
        sys.exit("the step script gave no approver")
    sys.exit(approve(command, approver, os.environ.get("RESOURCE", "")))


if __name__ == "__main__":
    main()
