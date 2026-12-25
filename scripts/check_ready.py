"""Ask a deployed Quoin whether it is ready, as a person who is signed in. For a monitor that runs
every few minutes from outside the workspace (runbook, "Standing operations").

    DATABRICKS_CONFIG_PROFILE=<profile> python3 scripts/check_ready.py https://the-app-host
    QUOIN_TOKEN=... python3 scripts/check_ready.py https://the-app-host

It prints one line and exits 0 when the answer is `ready` (host running, audit ready, agent store
open, sign-in check `token`), 1 when the App answers that it is not, answers anything else, or does
not answer, and 2 when it could not ask (no token, a wrong address). Never `/healthz`: the Apps
proxy answers that with 200 whatever state the host is in. The token is one person's own: given in
`QUOIN_TOKEN`, or fetched with `databricks auth token` for the profile; it is never printed, and a
token lasts about an hour, so give the profile to a monitor that runs for longer. Standard library
only; it asks with the code of `scripts/smoke_workspace.py`.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from collections.abc import Callable, Mapping, Sequence

from smoke_workspace import App, Failed

FIELDS = ("host", "audit", "agent_store", "identity")
EXPECTED = {"agent_store": "open", "identity": "token"}
Fetch = Callable[[str], str]


class NoToken(Exception):
    """The check could not ask: no token was found."""


def profile_token(profile: str) -> str:
    done = subprocess.run(
        ["databricks", "auth", "token", "--profile", profile], capture_output=True, text=True, check=False
    )
    try:
        return str(json.loads(done.stdout)["access_token"])
    except (ValueError, KeyError, TypeError):
        raise NoToken(f"no token from the profile (databricks ended with status {done.returncode})") from None


def token(env: Mapping[str, str], profile: str | None, fetch: Fetch = profile_token) -> str:
    if env.get("QUOIN_TOKEN"):
        return env["QUOIN_TOKEN"]
    wanted = profile or env.get("DATABRICKS_CONFIG_PROFILE")
    if not wanted:
        raise NoToken("neither QUOIN_TOKEN nor a profile is given")
    return fetch(wanted)


def check(app: App) -> tuple[bool, str]:
    """Whether the App is ready, and one line of codes that say how it is."""
    try:
        answer = app.ask("GET", "readiness")
    except Failed as error:
        return False, f"NOT READY {error}"
    told = " ".join(f"{name}={answer.get(name)}" for name in FIELDS)
    good = (
        answer.status == 200
        and answer.get("ready") is True
        and all(answer.get(name) == value for name, value in EXPECTED.items())
    )
    return good, f"{'ready' if good else 'NOT READY'} status={answer.status} {told}"


def main(
    argv: Sequence[str] | None = None, env: Mapping[str, str] | None = None, fetch: Fetch = profile_token
) -> int:
    env = os.environ if env is None else env
    parser = argparse.ArgumentParser(description="Ask a deployed Quoin whether it is ready.")
    parser.add_argument("url", help="the App's address, for example https://quoin.example")
    parser.add_argument("--profile", help="a Databricks profile to fetch the token with; default DATABRICKS_CONFIG_PROFILE")
    found = parser.parse_args(sys.argv[1:] if argv is None else argv)
    try:
        bearer = token(env, found.profile, fetch)
        app = App(found.url, {"authorization": f"Bearer {bearer}"})
    except NoToken as error:
        print(f"check_ready: {error}", file=sys.stderr)
        return 2
    except SystemExit as error:  # App refuses an address that is not https
        print(f"check_ready: {error}", file=sys.stderr)
        return 2
    good, line = check(app)
    print(line)
    return 0 if good else 1


if __name__ == "__main__":
    sys.exit(main())
