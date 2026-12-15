"""The deployment documents say what the local host runs, for one workflow or for all three."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest
import yaml
from batten.notify.memory import Outbox

from novirhyza_quoin import app, collect, release
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.host import demo_binding
from novirhyza_quoin.model import PATH, RUNNERS
from novirhyza_quoin.recorded import RecordedWeb
from novirhyza_quoin.search import binding

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"
RUNBOOK = DEPLOY.parent / "docs/helix/05-deploy/runbook.md"
MAIL = {"channels": {}}
EVERY = list(release.WORKFLOWS)


def read(folder: Path) -> tuple[dict, dict]:
    with zipfile.ZipFile(folder / "quoin.bab") as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        model = bundle.read(manifest["application"]["path"])
    assert model == PATH.read_bytes()
    assert manifest["application"]["sha256"] == hashlib.sha256(model).hexdigest()
    return manifest, json.loads((folder / "capabilities.json").read_text())


def test_all_three_workflows_are_the_local_application(tmp_path: Path) -> None:
    assets = tmp_path / "assets"
    assets.mkdir()
    local = app.application(
        assets, demo_binding(DemoModel()), binding(tmp_path), RecordedWeb(), Outbox()
    )
    release.write(tmp_path / "out", EVERY, MAIL)
    manifest, declared = read(tmp_path / "out")
    jobs = json.loads((tmp_path / "out/jobs.json").read_text())

    assert {
        (o["id"], o["mutation"], tuple(o.get("attributes", {}).items()))
        for o in manifest["operations"]
    } == {(o.id, o.mutation, o.attributes) for o in local.operations}
    assert len(manifest["operations"]) == len(local.operations)
    assert set(declared["hooks"]) == set(local.hooks)
    assert {
        **{k: v for k, v in declared.items() if k not in {"hooks", "stores"}},
        **{k: v for k, v in jobs.items() if k not in {"prefix", "resource"}},
    } == local.capability_settings


def test_people_and_scheduled_runs_share_no_operation(tmp_path: Path) -> None:
    release.write(tmp_path, EVERY, MAIL)
    manifest, _ = read(tmp_path)
    scheduled = {o["id"] for o in manifest["operations"] if o["roles"] == [RUNNERS]}
    assert scheduled == {o.id for o in collect.OPERATIONS}
    assert scheduled == {o["id"] for o in manifest["operations"] if o.get("job")}
    people = [o for o in manifest["operations"] if o["id"] not in scheduled]
    assert all(o["roles"] == [release.MEMBER] for o in people)


@pytest.mark.parametrize("name", EVERY)
def test_one_workflow_carries_only_its_own(name: str, tmp_path: Path) -> None:
    release.write(tmp_path, [name], MAIL if name == "topic-watch" else None)
    manifest, declared = read(tmp_path)
    operations = {o["id"] for o in manifest["operations"]}
    (agent,) = declared["agents"]["agents"]
    assert agent["id"] == name
    assert {tool["operation"] for tool in agent["tools"]} <= operations
    assert set(declared["hooks"]) <= operations
    assert (tmp_path / "jobs.json").exists() == (name == "topic-watch")
    assert ("channels" in declared) == (name == "topic-watch")
    assert ("connections" in declared) == (name != "engagement-qa")


def test_the_same_release_gives_the_same_bytes(tmp_path: Path) -> None:
    for folder in ("one", "two"):
        release.write(tmp_path / folder, ["engagement-qa"])
    one, two = ((tmp_path / f / "quoin.bab").read_bytes() for f in ("one", "two"))
    assert one == two


def test_refusals(tmp_path: Path) -> None:
    for chosen, notify in (
        ([], None),
        (["unknown"], None),
        (["topic-watch"], None),
        (["engagement-qa"], MAIL),
    ):
        with pytest.raises(ValueError):
            release.write(tmp_path / "new", chosen, notify)
    (tmp_path / "used").mkdir()
    (tmp_path / "used/notes.txt").touch()
    with pytest.raises(ValueError, match="not empty"):
        release.write(tmp_path / "used", ["engagement-qa"])


def test_the_app_gets_each_setting_of_the_runbook() -> None:
    settings = yaml.safe_load((DEPLOY / "app.yaml").read_text())["env"]
    bundle = yaml.safe_load((DEPLOY / "databricks.yml").read_text())
    (deployed,) = bundle["resources"]["apps"].values()
    given = {resource["name"] for resource in deployed["resources"]}
    assert {s["valueFrom"] for s in settings if "valueFrom" in s} <= given
    table = RUNBOOK.read_text().split("## Settings")[1].split("\n## ")[0]
    rows = [line for line in table.splitlines() if line.startswith("| `")]
    required = {row.split("`")[1] for row in rows if "Optional" not in row}
    assert {s["name"] for s in settings} == required


def test_example_people_have_a_role_the_release_grants() -> None:
    found = json.loads((DEPLOY / "identities.example.json").read_text())
    people = {one["principal"] for one in found["identityBindings"]}
    assert [role["role"] for role in found["roles"]] == [release.MEMBER]
    assert set(found["roles"][0]["principals"]) == people
