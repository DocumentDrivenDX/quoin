"""Step 7, in one job, in two runs: approve the pending permission requests of the release being installed.

A stopgap: batten (at ffbec22c) has `permissions approve <request>` for one request and no command for all
the pending requests of a release. The release's application id and revision are read from
`deployment/environment.umf.json`, which the preparation wrote.

**First run (the default).** It approves nothing. It prints every pending request of the release with its key
in sorted order, the count, and a digest: the SHA-256 of the sorted keys, each followed by a newline (by hand:
`LC_ALL=C sort keys.txt | shasum -a 256`). The operator compares the keys with the table of step 7. It also
lists the pending requests of other releases, which it never touches.

**Second run.** It approves only when the settings' `env` hold `EXPECT_COUNT` and `EXPECT_DIGEST` of the first
run and the requests it finds now give the same count and digest. If they differ it approves nothing, says what
differs and stops with an error. There is no way to approve without both values.

The approver is `APPROVER`, which the step script sets to the job identity: the person who runs the job.
The database connection and the ledger key are the step's own."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import unicodedata
from collections.abc import Callable
from pathlib import Path

Run = Callable[[list[str]], str]
ENVIRONMENT = "deployment/environment.umf.json"
NOTHING = (
    "nothing of the release is pending: the App has not submitted its requests (start it once), the release "
    "file is not the one that was deployed, or everything is approved already"
)


class Refused(Exception):
    """The run stops here, approving nothing more. The text holds keys, counts and digests only."""


def release(path: Path) -> tuple[str, str]:
    """The application id and the revision that batten puts on the release's requests."""
    document = json.loads(path.read_text())
    found = document["extensions"]["batten.environment"]["release"]
    application, revision = str(found["id"]), str(found["sha256"])
    if not application or not revision:
        raise Refused(f"{path}: the release has an empty id or an empty revision")
    return application, revision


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
    """The pending requests. A request whose key holds a control character (a newline would let two
    different sets give one digest and print as two lines) stops the run, before anything is printed or
    approved; the message names the request, not the key."""
    lines = run(["list", "--status", "pending"]).splitlines()
    requests = [json.loads(line) for line in lines if line.startswith("{")]
    for request in requests:
        if any(unicodedata.category(c) == "Cc" for c in request["key"]):
            raise Refused(
                f"request {request['request']}: its key holds a control character; nothing was listed or approved"
            )
    return requests


def digest(keys: list[str]) -> str:
    """SHA-256 of the sorted keys, each followed by a newline."""
    text = "".join(f"{key}\n" for key in sorted(keys))
    return hashlib.sha256(text.encode()).hexdigest()


def split(
    requests: list[dict[str, str]], application: str, revision: str
) -> tuple[list[dict[str, str]], list[str]]:
    """The release's pending requests, by key and then id, and the other releases' as `application key`."""
    mine = [
        r
        for r in requests
        if r["application"] == application and r["revision"] == revision
    ]
    mine.sort(key=lambda r: (r["key"], r["request"]))
    left = [
        f"{r['application']} {r['key']}"
        for r in requests
        if r["application"] != application or r["revision"] != revision
    ]
    return mine, sorted(left)


def list_release(run: Run, application: str, revision: str) -> list[str]:
    """First run: prints what is pending and approves nothing. Returns the release's keys."""
    mine, left = split(pending(run), application, revision)
    keys = [r["key"] for r in mine]
    for key in keys:
        print("pending", key)
    for name in left:
        print("left pending (not this release):", name)
    print(f"{len(keys)} pending request(s) of {application}; digest {digest(keys)}")
    if keys:
        print(
            "Compare the keys with the table of step 7. To approve exactly these, set in `env`: "
            f'"EXPECT_COUNT": "{len(keys)}", "EXPECT_DIGEST": "{digest(keys)}"'
        )
    else:
        print(NOTHING)
    return keys


def approve_release(
    run: Run,
    application: str,
    revision: str,
    approver: str,
    count: int,
    expected: str,
) -> tuple[list[str], list[str]]:
    """Second run: approves the release's pending requests if they are the ones the first run listed.

    Returns the keys approved and the other releases' pending requests. An approval that fails raises; the
    ones before it stand and the ones after it are not tried."""
    mine, left = split(pending(run), application, revision)
    keys = [r["key"] for r in mine]
    if not keys:
        raise Refused(NOTHING)
    if len(keys) != count or digest(keys) != expected:
        raise Refused(
            f"approved nothing: the first run listed {count} request(s) with digest {expected}; "
            f"there are now {len(keys)} with digest {digest(keys)}. Run the listing again and compare."
        )
    approved: list[str] = []
    for request in mine:
        run(["approve", "--as", approver, "--note", "step 7", "--", request["request"]])
        print("approved", request["key"], flush=True)
        approved.append(request["key"])
    return approved, left


def unsettled(run: Run, application: str, revision: str) -> list[str]:
    """The keys of the release's requests that are still pending."""
    mine, _ = split(pending(run), application, revision)
    return [r["key"] for r in mine]


def settled(run: Run, application: str, revision: str) -> None:
    """Raises if a request of the release is still pending after the approvals: usually a request that
    needs a second approver."""
    still = unsettled(run, application, revision)
    if still:
        raise Refused(
            f"{len(still)} request(s) of the release are still pending after one approval; "
            "a request that names a secret needs a second approver: " + ", ".join(still)
        )


def expectation(environment: dict[str, str]) -> tuple[int, str] | None:
    """`(count, digest)` from the settings, `None` for the listing. One without the other is refused."""
    count, expected = environment.get("EXPECT_COUNT"), environment.get("EXPECT_DIGEST")
    if count is None and expected is None:
        return None
    if not count or not expected or not count.isdigit():
        raise Refused(
            "EXPECT_COUNT (a number) and EXPECT_DIGEST must both be set to approve, or neither to list"
        )
    return int(count), expected


def main() -> None:
    try:
        application, revision = release(Path(ENVIRONMENT))
        approver = os.environ.get("APPROVER", "")
        wanted = expectation(dict(os.environ))
        if wanted is None:
            list_release(command, application, revision)
            return
        if not approver:
            raise Refused("the step script gave no approver")
        approved, left = approve_release(
            command, application, revision, approver, *wanted
        )
        print(f"approved {len(approved)} request(s) of {application}")
        for name in left:
            print("left pending (not this release):", name)
        settled(command, application, revision)
    except Refused as refusal:
        sys.exit(str(refusal))


if __name__ == "__main__":
    main()
