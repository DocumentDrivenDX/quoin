"""The jobs entry point binds what a scheduled run needs, as the application, and refuses plainly."""

from __future__ import annotations

import base64
import json
import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest
from batten.network.egress.address import PUBLIC_ONLY

from novirhyza_quoin import databricks, jobs, release
from novirhyza_quoin.workflows import ALIAS, SCREENING

WORKFLOWS = ["engagement-qa", "company-research", "topic-watch"]
ALL = {
    jobs.ENDPOINT: "an-endpoint",
    jobs.TOKENS: "1000",
    jobs.OWNER_CHECK: "yes",
    "BATTEN_LEDGER_KEY": "ledger-value",
    "BATTEN_HOST_MATERIAL": "material-value",
}


def made(folder: Path, *, fabricated: bool = False) -> Path:
    release.write(folder, WORKFLOWS, {"channels": {}}, loads=fabricated, searches=True)
    return folder


def given(
    folder: Path, *, asks: bool = True, **changes: Any
) -> jobs.DatabricksBindings:
    wanted: dict[str, Any] = dict(
        workspace="workspace.example",
        endpoint="an-endpoint",
        tokens=1000,
        owner_check=asks,
        source=jobs.WorkspaceSecrets("scope", SimpleNamespace()),
        api=object(),
        declared=databricks.declared(folder / "quoin.bab"),
    )
    return jobs.bindings(**{**wanted, **changes})


@pytest.mark.parametrize("fabricated", [False, True])
def test_the_hooks_are_exactly_those_the_release_declares(
    tmp_path: Path, fabricated: bool
) -> None:
    folder = made(tmp_path / "release", fabricated=fabricated)
    declared = json.loads((folder / "capabilities.json").read_text())["hooks"]
    assert set(given(folder).hooks) == set(declared)


def test_a_run_is_bound_to_what_it_needs_and_screens_as_the_application(
    tmp_path: Path,
) -> None:
    folder = made(tmp_path / "release")
    api = object()
    found = given(folder, api=api)
    assert found.jobs_api is api
    assert found.model is not None
    # Only the screening alias, and under the application's own identity: no person's token.
    assert set(found.model.aliases) == {SCREENING}
    assert ALIAS not in found.model.aliases
    assert found.model.aliases[SCREENING].identity == "application"
    assert found.egress is not None
    assert getattr(found.egress.transport, "address_policy") is PUBLIC_ONLY
    assert found.secrets is not None and found.execution is not None
    assert found.jobs_task is not None
    with pytest.raises(ValueError, match="does not define jobs"):
        found.jobs_task("name", "function")


def test_the_owner_check_is_one_switch(tmp_path: Path) -> None:
    folder = made(tmp_path / "release")
    for asks in (False, True):
        given(
            folder, asks=asks
        )  # builds either way; the flag reaches the hooks' admission
    hooks = jobs.Hooks(asks_admission=False)
    assert hooks.collecting.admission.asks is False


class Scope:
    """A fake workspace client with one secret scope."""

    def __init__(self, values: dict[str, str]) -> None:
        self.values = values
        self.config = SimpleNamespace(host="https://workspace.example")
        self.jobs = object()
        self.secrets = self

    def get_secret(self, scope: str, key: str) -> SimpleNamespace:
        assert scope == jobs.DEFAULT_SCOPE
        if key not in self.values:
            raise KeyError(key)
        return SimpleNamespace(
            value=base64.b64encode(self.values[key].encode()).decode()
        )


def surroundings(
    monkeypatch: pytest.MonkeyPatch, folder: Path, scope: dict[str, str], **env: str
) -> list[str]:
    monkeypatch.setitem(
        sys.modules,
        "databricks.sdk",
        SimpleNamespace(WorkspaceClient=lambda: Scope(scope)),
    )
    for name in (*jobs.KEYS, jobs.SCOPE):
        monkeypatch.setenv(
            name, "placeholder"
        )  # so that the test restores what was there
        monkeypatch.delenv(name)
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return [str(folder / "quoin.bab"), str(folder / "deployment")]


def test_the_scope_gives_what_the_compute_cannot(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = made(tmp_path / "release")
    scope = {jobs.KEYS[name]: value for name, value in ALL.items()}
    found = jobs.configured(surroundings(monkeypatch, folder, scope))
    assert found.model is not None
    import os

    assert os.environ["BATTEN_LEDGER_KEY"] == "ledger-value"
    assert os.environ["BATTEN_HOST_MATERIAL"] == "material-value"
    monkeypatch.delenv("BATTEN_LEDGER_KEY")
    monkeypatch.delenv("BATTEN_HOST_MATERIAL")


@pytest.mark.parametrize(
    "missing",
    [jobs.ENDPOINT, jobs.TOKENS, "BATTEN_LEDGER_KEY", "BATTEN_HOST_MATERIAL"],
)
def test_the_entry_refuses_plainly_when_a_binding_is_missing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, missing: str
) -> None:
    folder = made(tmp_path / "release")
    scope = {jobs.KEYS[name]: value for name, value in ALL.items() if name != missing}
    argv = surroundings(monkeypatch, folder, scope)
    with pytest.raises(jobs.Missing) as refused:
        jobs.configured(argv)
    assert str(refused.value).startswith(f"{missing} is not set")
    assert isinstance(
        refused.value, ValueError
    )  # batten prints it as `job refused: ...`


def test_the_entry_needs_its_arguments(monkeypatch: pytest.MonkeyPatch) -> None:
    with pytest.raises(jobs.Missing, match="bundle and the deployment"):
        jobs.configured(["only-one"])


def test_the_owner_check_is_off_unless_it_says_yes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    folder = made(tmp_path / "release")
    scope = {jobs.KEYS[n]: v for n, v in ALL.items() if n != jobs.OWNER_CHECK}
    seen: list[bool] = []
    real = jobs.bindings
    monkeypatch.setattr(
        jobs,
        "bindings",
        lambda **kept: (seen.append(kept["owner_check"]), real(**kept))[1],
    )
    for value in ("", "no", "true", "yes"):
        argv = surroundings(
            monkeypatch, folder, scope, **({jobs.OWNER_CHECK: value} if value else {})
        )
        jobs.configured(argv)
        for name in ("BATTEN_LEDGER_KEY", "BATTEN_HOST_MATERIAL"):
            monkeypatch.delenv(name)
    assert seen == [False, False, False, True]
