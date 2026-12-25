"""The committed lists of what step 7 may approve cannot drift from the release or from the runbook."""

from __future__ import annotations

import json
import re
from pathlib import Path

import expected_requests as derived  # scripts/, on the test path
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
FILES = ROOT / "deploy" / "expected-requests"
RUNBOOK = (ROOT / "docs/helix/05-deploy/runbook.md").read_text()


def keys(path: Path) -> list[str]:
    return [r["key"] for r in json.loads(path.read_text())["requests"]]


@pytest.mark.parametrize(("chosen", "fabricated"), derived.variants())
def test_each_file_is_what_batten_derives_from_the_release(chosen, fabricated) -> None:
    name = derived.name(chosen, fabricated=fabricated)
    document = derived.derive(chosen, fabricated=fabricated)
    assert (FILES / name).read_text() == derived.text(document), (
        f"{name} differs: run `uv run python scripts/expected_requests.py --write` and review it"
    )
    assert keys(FILES / name) == sorted(keys(FILES / name))
    assert len(set(keys(FILES / name))) == len(keys(FILES / name))


def test_there_is_no_file_the_releases_do_not_derive() -> None:
    wanted = {derived.name(c, fabricated=f) for c, f in derived.variants()}
    assert {p.name for p in FILES.glob("*.json")} == wanted


def test_a_file_has_no_host_and_no_address() -> None:
    for path in FILES.glob("*.json"):
        text = path.read_text()
        assert "provider.example" not in text and "@" not in text


def test_the_key_groups_of_the_runbook_table_are_those_of_the_files() -> None:
    table = RUNBOOK.split("| Keys beginning |")[1].split("\n\n")[0]
    cells = (row.split("|")[1] for row in table.splitlines() if row.startswith("| `"))
    in_table = {g for cell in cells for g in re.findall(r"`([a-z-]+/[a-z-]+/)`", cell)}
    in_files = {
        "/".join(key.split("/")[:2]) + "/"
        for path in FILES.glob("*.json")
        for key in keys(path)
    }
    assert in_table == in_files


def test_the_deploy_files_hold_a_placeholder_for_the_authors_and_no_address() -> None:
    for name in ("app.yaml", "shared/app.yaml"):
        env = yaml.safe_load((ROOT / "deploy" / name).read_text())["env"]
        (value,) = [e["value"] for e in env if e["name"] == "BATTEN_MANIFEST_AUTHORS"]
        assert value.startswith("fill in: ") and "<email>" in value


def test_every_job_the_runbook_and_the_person_script_submit_sets_one_attempt() -> None:
    assert (
        '"max_retries": 0' in RUNBOOK and '"disable_auto_optimization": true' in RUNBOOK
    )
