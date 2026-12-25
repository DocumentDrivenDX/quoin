from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "deploy/job/step.py"
spec = importlib.util.spec_from_file_location("job_step", SOURCE)
assert spec is not None and spec.loader is not None
step = importlib.util.module_from_spec(spec)
spec.loader.exec_module(step)

SETTINGS = {
    "volume": "/Volumes/catalog/schema/volume",
    "endpoint": "projects/p/branches/production/endpoints/primary",
    "host": "ep-example.database.example.invalid",
    "env": {"BATTEN_ENVIRONMENT_SHA256": "0" * 64},
    "args": ["tables-migrate"],
}


def test_a_provisioning_step_gets_the_credential_in_the_provisioning_variable() -> None:
    dsn = step.connection(SETTINGS, "someone@example.org", "t/k")
    found = step.child_environment(SETTINGS, dsn, {})
    assert found == {
        "PATH": "/usr/bin:/bin",
        "HOME": "/tmp",
        "BATTEN_PROVISION_DATABASE_URL": dsn,
        "BATTEN_ENVIRONMENT_SHA256": "0" * 64,
    }
    assert dsn.startswith("postgresql://someone%40example.org:t%2Fk@ep-example")
    assert ":5432/databricks_postgres?sslmode=verify-full&sslrootcert=/etc" in dsn


def test_the_permissions_step_gets_the_credential_and_the_ledger_key_it_reads() -> None:
    settings = {**SETTINGS, "credential": "BATTEN_DATABASE_URL", "ledger": True}
    found = step.child_environment(settings, "dsn", {"BATTEN_LEDGER_KEY": "key"})
    assert found["BATTEN_DATABASE_URL"] == "dsn"
    assert found["BATTEN_LEDGER_KEY"] == "key"
    assert "BATTEN_PROVISION_DATABASE_URL" not in found


def test_the_child_inherits_nothing_of_the_jobs_environment(monkeypatch) -> None:
    monkeypatch.setenv("PYTHONPATH", "/databricks/python_shell/lib")
    assert "PYTHONPATH" not in step.child_environment(SETTINGS, "dsn", {})


def test_database_and_port_are_settings_with_the_platforms_defaults() -> None:
    other = {**SETTINGS, "database": "other", "port": 6543}
    assert "@ep-example.database.example.invalid:6543/other?" in step.connection(
        other, "u", "t"
    )
    assert "port=5432 dbname=databricks_postgres" in step.host_connection(
        {**SETTINGS, "host_login": "host"}, "secret"
    )


def test_an_attempt_on_another_architecture_stops_with_3_before_reading_settings(
    monkeypatch, capsys
) -> None:
    monkeypatch.setattr(step.platform, "machine", lambda: "aarch64")
    monkeypatch.setattr(step.sys, "argv", ["step.py", "/nonexistent/settings.json"])
    with pytest.raises(SystemExit) as stopped:
        step.main()
    assert stopped.value.code == 3
    assert "wrong architecture" in capsys.readouterr().out


def test_a_key_the_script_does_not_read_is_refused_by_name() -> None:
    with pytest.raises(SystemExit) as stopped:
        step.refuse_unusable({**SETTINGS, "workspace-auth": True})
    assert "'workspace-auth'" in str(stopped.value)


def test_every_documented_key_is_accepted() -> None:
    every: dict = {key: 1 for key in step.KEYS if key not in ("script", "args")}
    every["args"] = ["x"]
    step.refuse_unusable({**every, "env": {}, "credential": "X"})
    scripted = {k: v for k, v in every.items() if k != "args"}
    step.refuse_unusable(
        {**scripted, "env": {}, "credential": "X", "script": "login.py"}
    )


@pytest.mark.parametrize("name", ["PATH", "HOME"])
def test_env_may_not_replace_path_or_home(name: str) -> None:
    with pytest.raises(SystemExit) as stopped:
        step.refuse_unusable({**SETTINGS, "env": {name: "/x"}})
    assert name in str(stopped.value)


def test_env_may_not_replace_the_credential_variable() -> None:
    with pytest.raises(SystemExit) as stopped:
        step.refuse_unusable(
            {**SETTINGS, "env": {"BATTEN_PROVISION_DATABASE_URL": "x"}}
        )
    assert "BATTEN_PROVISION_DATABASE_URL" in str(stopped.value)
    named = {**SETTINGS, "credential": "BATTEN_DATABASE_URL"}
    with pytest.raises(SystemExit):
        step.refuse_unusable({**named, "env": {"BATTEN_DATABASE_URL": "x"}})


AS = [
    "approve-release",
    "quoin.bab",
    "deployment",
    "--expect",
    "expected-requests.json",
]


def test_the_approver_in_args_is_the_job_identity_and_nothing_else() -> None:
    given = {**SETTINGS, "args": [*AS, "--as", "{approver}"]}
    step.refuse_unusable(given)
    assert step.with_approver(given["args"], "me@example.invalid")[-2:] == [
        "--as",
        "user:me@example.invalid",
    ]


@pytest.mark.parametrize(
    "tail",
    [
        ["--as", "user:x@example.invalid"],
        ["--as=user:x@example.invalid"],
        ["--as"],
        ["--as", "--dry-run", "{approver}"],
    ],
)
def test_a_settings_file_cannot_name_another_approver(tail: list[str]) -> None:
    with pytest.raises(SystemExit, match="--as takes only"):
        step.refuse_unusable({**SETTINGS, "args": [*AS, *tail]})


def test_the_placeholder_needs_a_user_name() -> None:
    with pytest.raises(SystemExit, match="no user name"):
        step.with_approver(["--as", "{approver}"], "")


def test_a_dry_run_is_just_another_argument() -> None:
    given = {**SETTINGS, "args": [*AS, "--as", "{approver}", "--dry-run"]}
    step.refuse_unusable(given)


@pytest.mark.parametrize("given", [{"args": ["x"], "script": "login.py"}, {}])
def test_exactly_one_of_args_and_script_is_required(given: dict) -> None:
    base = {k: v for k, v in SETTINGS.items() if k != "args"}
    with pytest.raises(SystemExit) as stopped:
        step.refuse_unusable({**base, **given})
    assert "exactly one of args and script" in str(stopped.value)
    step.refuse_unusable({**base, "script": "login.py"})
