"""The permission requests a release asks for, derived from what it declares, for `deploy/expected-requests/`.

    uv run python scripts/expected_requests.py           # prints the files that differ
    uv run python scripts/expected_requests.py --write   # rewrites them

Step 7 of the runbook gives one of those files to batten's `permissions approve-release --expect`. The files
are committed and reviewed; a unit test fails when one differs from what this derives, so the list and the
release cannot drift apart. The research provider's host is a `<resource>` placeholder, filled by
`--resource` at approval."""

from __future__ import annotations

import json
import sys
import tempfile
from itertools import combinations
from pathlib import Path

from batten.capabilities import permission_drafts

from novirhyza_quoin import alerts, public_web, release

FOLDER = Path(__file__).resolve().parents[1] / "deploy" / "expected-requests"
PROVIDER = "provider.example"  # a name for the derivation only; the real host comes with --resource
MAIL = {
    "channels": {alerts.CHANNEL: {"templates": {alerts.TEMPLATE: {}}, "backend": {}}}
}


def sets() -> list[tuple[str, ...]]:
    """Every set of workflows a release can hold."""
    names = list(release.WORKFLOWS)
    return [c for n in range(1, len(names) + 1) for c in combinations(names, n)]


def name(chosen: tuple[str, ...], *, fabricated: bool) -> str:
    return "+".join(chosen) + (".fabricated" if fabricated else "") + ".json"


def variants() -> list[tuple[tuple[str, ...], bool]]:
    """The fabricated records belong to engagement-qa, so only its sets have the second file."""
    found: list[tuple[tuple[str, ...], bool]] = []
    for chosen in sets():
        found.append((chosen, False))
        if "engagement-qa" in chosen:
            found.append((chosen, True))
    return found


def derive(
    chosen: tuple[str, ...], *, fabricated: bool
) -> dict[str, list[dict[str, str]]]:
    """Batten's own list of the requests for the release's declared settings, sorted by key."""
    public_web.HOST, saved = PROVIDER, public_web.HOST
    try:
        with tempfile.TemporaryDirectory() as tmp:
            notify = MAIL if "topic-watch" in chosen else None
            release.write(Path(tmp) / "r", chosen, notify, loads=fabricated)
            folder = Path(tmp) / "r"
            settings = json.loads((folder / "capabilities.json").read_text())
            if (
                folder / "jobs.json"
            ).exists():  # the preparation binds the jobs file's declarations
                declared = json.loads((folder / "jobs.json").read_text())
                settings |= {
                    k: declared[k] for k in ("jobs", "schedules") if k in declared
                }
    finally:
        public_web.HOST = saved
    keys = sorted(d.key for d in permission_drafts(settings))
    host = f"egress/host/{PROVIDER}"
    return {
        "requests": [
            {"key": "egress/host/<resource>" if k == host else k} for k in keys
        ]
    }


def text(document: dict[str, list[dict[str, str]]]) -> str:
    return json.dumps(document, indent=2) + "\n"


def main() -> None:
    write = "--write" in sys.argv
    wanted = {
        name(c, fabricated=f): text(derive(c, fabricated=f)) for c, f in variants()
    }
    for file, content in wanted.items():
        path = FOLDER / file
        if path.exists() and path.read_text() == content:
            continue
        print(("wrote " if write else "differs: ") + file)
        if write:
            FOLDER.mkdir(exist_ok=True)
            path.write_text(content)
    for path in FOLDER.glob("*.json"):
        if path.name not in wanted:
            print("not derived:", path.name)


if __name__ == "__main__":
    main()
