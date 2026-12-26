"""The deployment documents say what the local host runs, for one workflow or for all three."""

from __future__ import annotations

import hashlib
import json
import zipfile
from pathlib import Path

import pytest
import yaml
from batten.contracts import Resource
from batten.notify.memory import Outbox
from turns import MAIL

from novirhyza_quoin import (
    access,
    alerts,
    app,
    collect,
    databricks,
    fabricated,
    public_web,
    release,
    research,
    watch,
    workflows,
)
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.host import demo_binding
from novirhyza_quoin.model import DATABASE, NATIVE_PEOPLE, deployed
from novirhyza_quoin.recorded import RecordedWeb
from novirhyza_quoin.search import binding
from novirhyza_quoin.seed import GROUPS

DEPLOY = Path(__file__).resolve().parents[2] / "deploy"
RUNBOOK = DEPLOY.parent / "docs/helix/05-deploy/runbook.md"
EVERY = list(release.WORKFLOWS)


@pytest.fixture
def chosen(monkeypatch: pytest.MonkeyPatch) -> None:
    """As if a provider were chosen: its host is no longer the placeholder."""
    monkeypatch.setattr(public_web, "HOST", "provider.example")


def read(folder: Path) -> tuple[dict, dict]:
    with zipfile.ZipFile(folder / "quoin.bab") as bundle:
        manifest = json.loads(bundle.read("manifest.json"))
        model = bundle.read(manifest["application"]["path"])
    assert model == deployed()
    assert manifest["application"]["sha256"] == hashlib.sha256(model).hexdigest()
    return manifest, json.loads((folder / "capabilities.json").read_text())


def test_all_three_workflows_are_the_local_application(
    tmp_path: Path, chosen: None
) -> None:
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
    assert {
        o["id"]: Resource(**o["resource"])
        for o in manifest["operations"]
        if "resource" in o
    } == {o.id: o.resource for o in local.operations if o.resource}
    assert manifest["entitlements"] == local.entitlements
    assert len(manifest["operations"]) == len(local.operations)
    assert set(declared["hooks"]) == set(local.hooks)
    assert {
        **{k: v for k, v in declared.items() if k not in {"hooks", "stores"}},
        **{k: v for k, v in jobs.items() if k not in {"prefix", "resource"}},
    } == local.capability_settings


def test_people_and_scheduled_runs_share_no_operation(
    tmp_path: Path, chosen: None
) -> None:
    release.write(tmp_path, EVERY, MAIL)
    manifest, _ = read(tmp_path)
    scheduled = {
        o["id"] for o in manifest["operations"] if o["roles"] == [release.RUNNERS]
    }
    assert scheduled == {o.id for o in collect.OPERATIONS}
    assert scheduled == {o["id"] for o in manifest["operations"] if o.get("job")}
    people = [o for o in manifest["operations"] if o["id"] not in scheduled]
    administered = {o["id"] for o in people if o["roles"] == [release.ACCESS_ADMIN]}
    assert administered == {access.CHANGE.id}
    assert all(
        o["roles"] == [release.MEMBER] for o in people if o["id"] not in administered
    )


@pytest.mark.parametrize("name", EVERY)
def test_one_workflow_carries_only_its_own(
    name: str, tmp_path: Path, chosen: None
) -> None:
    release.write(tmp_path, [name], MAIL if name == "topic-watch" else None)
    manifest, declared = read(tmp_path)
    operations = {o["id"] for o in manifest["operations"]}
    (agent,) = declared["agents"]["agents"]
    assert agent["id"] == name
    assert {tool["operation"] for tool in agent["tools"]} <= operations
    assert set(declared["hooks"]) <= operations
    assert ("entitlements" in manifest) == (name == "engagement-qa")
    assert (tmp_path / "jobs.json").exists() == (name == "topic-watch")
    assert ("channels" in declared) == (name == "topic-watch")
    assert ("connections" in declared) == (name != "engagement-qa")


def test_only_a_test_release_can_load_the_fabricated_records(tmp_path: Path) -> None:
    load = fabricated.OPERATION.id
    release.write(tmp_path / "real", ["engagement-qa"])
    manifest, declared = read(tmp_path / "real")
    assert load not in {o["id"] for o in manifest["operations"]}
    assert load not in declared["hooks"]
    assert declared["batch_tables"] == access.merged(access.BATCH_TABLES)
    assert load not in databricks.declared(tmp_path / "real/quoin.bab")

    release.write(tmp_path / "test", EVERY, MAIL, loads=True)
    manifest, declared = read(tmp_path / "test")
    (found,) = [o for o in manifest["operations"] if o["id"] == load]
    assert found["roles"] == [release.LOADER] and found["mutation"]
    assert load in declared["hooks"]
    assert declared["batch_tables"] == access.merged(
        access.BATCH_TABLES, collect.BATCH_TABLES, {"writes": fabricated.WRITES}
    )
    assert load in databricks.declared(tmp_path / "test/quoin.bab")
    with pytest.raises(ValueError, match="engagement-qa"):
        release.write(tmp_path / "new", ["company-research"], loads=True)


def test_no_provider_no_release_with_the_public_web(tmp_path: Path) -> None:
    for name in ("company-research", "topic-watch"):
        with pytest.raises(ValueError, match="no research provider is chosen"):
            release.write(
                tmp_path / name, [name], MAIL if name == "topic-watch" else None
            )
        assert not (tmp_path / name).exists()
    release.write(tmp_path / "qa", ["engagement-qa"])  # nothing to refuse
    release.write(tmp_path / "test", EVERY, MAIL, loads=True)  # a test deployment


def test_the_connection_declares_its_limits() -> None:
    (declared,) = public_web.settings()
    assert declared["limits"] == {
        "timeout_ms": public_web.TIMEOUT_MS,
        "response_bytes": public_web.RESPONSE_BYTES,
    }
    caps = public_web.binding(RecordedWeb()).caps
    assert (caps.timeout_ms, caps.response_bytes) == (
        public_web.TIMEOUT_MS,
        public_web.RESPONSE_BYTES,
    )


def test_a_release_declares_the_host_its_binding_approves(
    tmp_path: Path, chosen: None
) -> None:
    release.write(tmp_path, EVERY, MAIL)
    _, declared = read(tmp_path)
    (found,) = declared["connections"]
    approved = public_web.binding(RecordedWeb()).caps.approved_hosts
    assert {found["host"]} == set(approved) == {"provider.example"}


@pytest.mark.parametrize("name", EVERY)
def test_a_workflow_declares_the_connection_with_a_web_hook(name: str) -> None:
    """`databricks.bindings` binds the egress where a web hook is declared, so the two go
    together in every workflow."""
    part = release.WORKFLOWS[name]
    web_hooks = {*research.WebHooks().hooks(), *watch.WatchHooks().hooks()}
    assert ("connections" in part.settings) == bool(web_hooks & set(part.hooks))


def test_a_release_can_leave_the_document_search_out(tmp_path: Path) -> None:
    release.write(tmp_path, ["engagement-qa"], loads=True, searches=False)
    manifest, declared = read(tmp_path)
    assert "search" not in json.dumps([manifest, declared["hooks"]])
    assert "vector_search" not in declared
    assert "vector" not in declared["stores"]["components"]
    (agent,) = declared["agents"]["agents"]
    tools = {tool["operation"] for tool in agent["tools"]}
    assert tools == {"list_engagements", "list_documents", "read_document"}
    assert all(set(state["tools"]) <= tools for state in agent["states"])
    assert agent["version"] == workflows.WITHOUT_SEARCH != workflows.VERSION
    bound = databricks.bindings(
        "workspace.example.org",
        "chat",
        100_000,
        operations=databricks.declared(tmp_path / "quoin.bab"),
    )
    assert (
        set(bound.hooks)
        == set(declared["hooks"])
        == {
            fabricated.OPERATION.id,
            access.CHANGE.id,
            access.REFRESH.id,
        }
    )


def test_the_same_release_gives_the_same_bytes(tmp_path: Path) -> None:
    for folder in ("one", "two"):
        release.write(tmp_path / folder, ["engagement-qa"])
    one, two = ((tmp_path / f / "quoin.bab").read_bytes() for f in ("one", "two"))
    assert one == two


def test_the_page_offers_what_the_release_has(tmp_path: Path) -> None:
    web = DEPLOY.parent / "web"
    release.write_page(tmp_path, web, ["topic-watch", "engagement-qa"])
    page = (tmp_path / "page/index.html").read_text()
    assert 'data-workflows="engagement-qa topic-watch"' in page
    assert 'data-sign-in="workspace"' in page
    with pytest.raises(ValueError, match="fresh build"):
        release.write_page(tmp_path / "again", tmp_path / "page", ["engagement-qa"])


def test_a_mail_channel_file_must_name_the_alert_channel_and_its_template(
    tmp_path: Path, chosen: None
) -> None:
    named = alerts.CHANNEL
    for notify in (
        {"channels": {}},
        {},
        {"channels": {"other": {}}},
        {"channels": {named: {}}},  # no templates
        {"channels": {named: {"templates": {}}}},  # none of them the alerts'
        {"channels": {named: {"templates": {"other": {}}}}},
        {
            "channels": {named: {"templates": [alerts.TEMPLATE]}}
        },  # the host reads a mapping
        {"channels": {named: {"templates": (alerts.TEMPLATE,)}}},
        {"channels": {named: {"templates": "new-finding"}}},  # not a collection
    ):
        with pytest.raises(ValueError, match=alerts.CHANNEL):
            release.write(tmp_path / "new", ["topic-watch"], notify)
        assert not (tmp_path / "new").exists()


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


def test_example_people_stand_in_for_the_fabricated_ones() -> None:
    found = json.loads((DEPLOY / "identities.example.json").read_text())
    roster = {one["principal"] for one in found["identityBindings"]}
    roles = {role["role"]: role["principals"] for role in found["roles"]}
    assert set(roles) == {release.MEMBER, release.LOADER, release.ACCESS_ADMIN}
    assert set(roles[release.MEMBER]) == roster
    assert len(roles[release.LOADER]) == 1

    tables = json.loads((DEPLOY / "people.example.json").read_text())
    persona = {native: person for person, native in NATIVE_PEOPLE.items()}
    people = {who: persona[native] for who, native in tables["people"].items()}
    assert set(people) == roster
    assert set(tables["memberships"]) == set(DATABASE["groupRoles"])
    for group, members in GROUPS.items():
        assert {people[who] for who in tables["memberships"][group]} == (
            set(members) & set(people.values())
        )


def test_the_table_configuration_to_fill_in_is_the_model_and_what_the_platform_owns() -> (
    None
):
    written = json.loads((DEPLOY / "table-configuration.json").read_text())
    platform = {
        name: written.pop(name)
        for name in list(written)
        if name.startswith("tolerated")
    }
    assert written == json.loads(json.dumps(DATABASE))
    assert set(platform) == {
        "toleratedFunctions",
        "toleratedGrantees",
        "toleratedExtensions",
    }
    assert all(names == sorted(set(names)) for names in platform.values())
    assert platform["toleratedExtensions"] == ["vector"]


def test_the_shared_person_role_files_agree_with_each_other_and_with_the_model() -> (
    None
):
    shared = DEPLOY / "shared"
    settings = yaml.safe_load((shared / "app.yaml").read_text())["env"]
    bundle = yaml.safe_load((shared / "databricks.yml").read_text())
    (deployed,) = bundle["resources"]["apps"].values()
    given = {resource["name"] for resource in deployed["resources"]}
    assert {s["valueFrom"] for s in settings if "valueFrom" in s} == given
    assert not any("postgres" in resource for resource in deployed["resources"])
    per_person = {
        s["name"] for s in yaml.safe_load((DEPLOY / "app.yaml").read_text())["env"]
    }
    assert {s["name"] for s in settings} == (per_person - {"ENDPOINT_NAME"}) | {
        "BATTEN_IDENTITY_KEY",
        "BATTEN_DATABASE_URL",
    }
    written = json.loads((shared / "table-configuration.json").read_text())
    login = written["identityHostLogin"]
    assert written["identityProfile"] == "umf.signed-identity/0.1"
    assert written["identityKeyReaders"] == ["databricks_superuser"]
    assert login not in {written[k] for k in ("ownerRole", "personRole", "batchRole")}
    assert json.loads((shared / "roles.json").read_text()) == {
        "people": {},
        "memberships": {},
    }
    binding = json.loads((shared / "data-binding.json").read_text())
    assert binding["settings"] == {"connection": "dsn", "identity": "shared"}
