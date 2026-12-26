"""The jobs entry point binds what a scheduled run needs, as the application, and refuses plainly."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any, cast

import pytest
from batten.capabilities import (
    BatchTablesBindingConfig,
    HostCapabilities,
    JobsBindingConfig,
    ModelBindingConfig,
    PeopleBindingConfig,
)
from batten.model import ModelError
from batten.network.egress.address import PUBLIC_ONLY
from batten.notify.memory import Outbox
from batten.tables.batch import parse_batch_tables
from turns import MAIL

from novirhyza_quoin import alerts, databricks, jobs, public_web, release, search
from novirhyza_quoin.workflows import ALIAS, SCREENING

WORKFLOWS = ["engagement-qa", "company-research", "topic-watch"]
SETTINGS = {
    "model_endpoint": "an-endpoint",
    "model_tokens": 1000,
    "secret_scope": "a-scope",
}
SECRETS = {"ledger-key": "ledger-value", "host-material": "material-value"}


@pytest.fixture(autouse=True)
def chosen(monkeypatch: pytest.MonkeyPatch) -> None:
    """As if a provider were chosen: its host is no longer the placeholder."""
    monkeypatch.setattr(public_web, "HOST", "provider.example")


def made(
    folder: Path, *, fabricated: bool = False, workflows: list[str] = WORKFLOWS
) -> Path:
    release.write(folder, workflows, MAIL, loads=fabricated, searches=True)
    return folder


def given(folder: Path, **changes: Any) -> jobs.DatabricksBindings:
    wanted: dict[str, Any] = dict(
        workspace="workspace.example",
        endpoint="an-endpoint",
        tokens=1000,
        source=jobs.WorkspaceSecrets("scope", SimpleNamespace()),
        api=object(),
        declared=databricks.declared(folder / "quoin.bab"),
    )
    return jobs.bindings(**{**wanted, **changes})


def test_a_job_is_not_bound_to_the_placeholder_host(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = made(
        tmp_path / "release", fabricated=True
    )  # the one way to release without one
    monkeypatch.setattr(public_web, "HOST", public_web.PLACEHOLDER_HOST)
    with pytest.raises(jobs.Missing, match="no research provider is chosen"):
        given(folder)


@pytest.mark.parametrize("fabricated", [False, True])
def test_the_hooks_are_exactly_those_the_release_declares(
    tmp_path: Path, fabricated: bool
) -> None:
    folder = made(tmp_path / "release", fabricated=fabricated)
    declared = json.loads((folder / "capabilities.json").read_text())["hooks"]
    assert set(given(folder).hooks) == set(declared)


class Gate:
    def scope_active(self, _scope: object) -> bool:
        return True


def composed(folder: Path, model: ModelBindingConfig | None) -> None:
    """The release's own capabilities against these bindings: batten's admission check."""
    settings = json.loads((folder / "capabilities.json").read_text())
    found = given(folder)
    batch = parse_batch_tables(settings["batch_tables"])
    port = SimpleNamespace(operations=batch.operations)
    HostCapabilities(
        cast(Any, Gate()),
        cast(Any, SimpleNamespace()),
        {k: v for k, v in settings.items() if k not in {"hooks", "stores"}},
        secrets=found.secrets,
        egress=found.egress,
        model=model,
        people=PeopleBindingConfig(cast(Any, SimpleNamespace())),
        notify=alerts.binding(Outbox()),
        jobs=JobsBindingConfig(cast(Any, SimpleNamespace())),
        batch_tables=BatchTablesBindingConfig(cast(Any, port)),
        vector=search.binding(folder),
    )


@pytest.mark.parametrize("workflows", [WORKFLOWS, ["topic-watch"]])
def test_the_bindings_compose_with_the_releases_capabilities(
    tmp_path: Path, workflows: list[str]
) -> None:
    folder = made(tmp_path / "release", workflows=workflows)
    composed(folder, given(folder).model)
    # The reviewer's case: only the screening alias bound, which batten refuses.
    model = given(folder).model
    assert model is not None
    only = ModelBindingConfig({SCREENING: model.aliases[SCREENING]})
    with pytest.raises(ModelError, match="capability_unavailable"):
        composed(folder, only)


def test_screening_is_the_applications_and_the_assistant_is_nobodys(
    tmp_path: Path,
) -> None:
    folder = made(tmp_path / "release")
    found = given(folder)
    assert found.model is not None
    assert set(found.model.aliases) == {SCREENING, ALIAS}
    assert found.model.aliases[SCREENING].identity == "application"
    # The assistant runs as the person. A job has no person, so batten refuses every call:
    # no scheduled code can run it as the application.
    assert found.model.aliases[ALIAS].identity == "caller"
    assert found.egress is not None
    assert getattr(found.egress.transport, "address_policy") is PUBLIC_ONLY
    assert found.jobs_api is not None and found.execution is not None
    with pytest.raises(ValueError, match="does not define jobs"):
        assert found.jobs_task is not None
        found.jobs_task("name", "function")


class Scope:
    """A fake workspace client with one secret scope."""

    def __init__(self, values: dict[str, str]) -> None:
        self.values = values
        self.config = SimpleNamespace(host="https://workspace.example")
        self.jobs = object()
        self.secrets = self

    def get_secret(self, scope: str, key: str) -> SimpleNamespace:
        assert scope == SETTINGS["secret_scope"]
        encoded = base64.b64encode(self.values[key].encode()).decode()
        return SimpleNamespace(value=encoded)


def surroundings(
    monkeypatch: pytest.MonkeyPatch,
    folder: Path,
    secrets: dict[str, str],
    settings: dict[str, Any] | None,
) -> list[str]:
    monkeypatch.setitem(
        sys.modules,
        "databricks.sdk",
        SimpleNamespace(WorkspaceClient=lambda: Scope(secrets)),
    )
    for name in jobs.SECRETS:
        monkeypatch.setenv(
            name, "placeholder"
        )  # so that the test restores what was there
        monkeypatch.delenv(name)
    deployment = folder / "deployment"
    deployment.mkdir(exist_ok=True)
    if settings is not None:
        (deployment / jobs.SETTINGS).write_text(json.dumps(settings))
    return [str(folder / "quoin.bab"), str(deployment)]


def test_secrets_come_from_the_scope_and_settings_from_the_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = made(tmp_path / "release")
    argv = surroundings(monkeypatch, folder, SECRETS, SETTINGS)
    assert jobs.configured(argv).model is not None
    import os

    assert os.environ["BATTEN_LEDGER_KEY"] == "ledger-value"
    assert os.environ["BATTEN_HOST_MATERIAL"] == "material-value"


@pytest.mark.parametrize(
    ("settings", "said"),
    [
        (None, "is not there"),
        ({**SETTINGS, "model_endpoint": ""}, "no `model_endpoint`"),
        ({**SETTINGS, "model_tokens": "1000"}, "no `model_tokens`"),
        (
            {k: v for k, v in SETTINGS.items() if k != "model_tokens"},
            "no `model_tokens`",
        ),
        (
            {k: v for k, v in SETTINGS.items() if k != "secret_scope"},
            "no `secret_scope`",
        ),
        ({**SETTINGS, "secret_scope": ""}, "no `secret_scope`"),
    ],
)
def test_the_entry_refuses_plainly_when_a_setting_is_missing(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    settings: dict[str, Any] | None,
    said: str,
) -> None:
    folder = made(tmp_path / "release")
    argv = surroundings(monkeypatch, folder, SECRETS, settings)
    with pytest.raises(jobs.Missing, match=said):
        jobs.configured(argv)  # batten prints a ValueError as `job refused: ...`


def test_the_entry_refuses_plainly_when_a_secret_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = made(tmp_path / "release")
    argv = surroundings(monkeypatch, folder, {"ledger-key": "x"}, SETTINGS)
    with pytest.raises(jobs.Missing, match="BATTEN_HOST_MATERIAL is not set"):
        jobs.configured(argv)


def test_the_entry_needs_its_arguments() -> None:
    with pytest.raises(jobs.Missing, match="bundle and the deployment"):
        jobs.configured(["only-one"])


@pytest.fixture(autouse=True)
def release_authors(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("BATTEN_MANIFEST_AUTHORS", "user:author@example.invalid")


@pytest.mark.parametrize(
    ("authors", "statement"),
    [
        ("fill in: run scripts/prepare_app_yaml.py, which writes the authors", None),
        (None, None),  # neither
        ("author@example.invalid", None),  # a bare address
        ("user:a@example.invalid", True),  # both
        (None, "yes"),
    ],
)
def test_the_job_entry_without_real_authors_is_refused_before_anything_is_read(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    authors: str | None,
    statement: bool | str | None,
) -> None:
    folder = made(tmp_path / "release")
    extra = {} if statement is None else {"release_has_no_authors": statement}
    argv = surroundings(monkeypatch, folder, SECRETS, SETTINGS | extra)
    monkeypatch.delenv("BATTEN_MANIFEST_AUTHORS")
    if authors is not None:
        monkeypatch.setenv("BATTEN_MANIFEST_AUTHORS", authors)
    with pytest.raises(jobs.Missing, match="scripts/prepare_app_yaml.py"):
        jobs.configured(argv)


def test_the_job_entry_with_the_authors_as_batten_passes_them_proceeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # `job-definitions --setting BATTEN_MANIFEST_AUTHORS=...` puts the variable into the job.
    folder = made(tmp_path / "release")
    argv = surroundings(monkeypatch, folder, SECRETS, SETTINGS)
    monkeypatch.setenv(
        "BATTEN_MANIFEST_AUTHORS", "user:a@example.invalid,user:B@example.invalid"
    )
    assert jobs.configured(argv).model is not None


def test_the_job_entry_with_the_statement_in_quoins_settings_proceeds(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = made(tmp_path / "release")
    argv = surroundings(
        monkeypatch, folder, SECRETS, SETTINGS | {"release_has_no_authors": True}
    )
    monkeypatch.delenv("BATTEN_MANIFEST_AUTHORS")
    assert jobs.configured(argv).model is not None
