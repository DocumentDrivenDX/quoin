from __future__ import annotations

import importlib.util
import json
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
    step.refuse_unusable(
        {**{key: 1 for key in step.KEYS}, "env": {}, "credential": "X"}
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


def test_step_7_approves_only_the_requests_of_the_release(tmp_path, capsys) -> None:
    source = SOURCE.parent / "approve_release.py"
    found = importlib.util.spec_from_file_location("approve_release", source)
    assert found is not None and found.loader is not None
    approve = importlib.util.module_from_spec(found)
    found.loader.exec_module(approve)
    document = {
        "extensions": {
            "batten.environment": {
                "release": {"id": "quoin.engagements", "sha256": "r1"}
            }
        }
    }
    path = tmp_path / "environment.umf.json"
    path.write_text(json.dumps(document))
    assert approve.release(path) == ("quoin.engagements", "r1")

    def row(request: str, key: str, application: str, revision: str) -> str:
        fields = {
            "request": request,
            "key": key,
            "application": application,
            "revision": revision,
        }
        return json.dumps(fields)

    state = {
        "a": row("a", "agent/session/x", "quoin.engagements", "r1"),
        "b": row("b", "model/alias/assistant", "quoin.engagements", "r1"),
        "c": row("c", "agent/session/x", "quoin.engagements", "old"),
        "d": row("d", "agent/session/y", "other.app", "r1"),
    }
    calls: list[list[str]] = []

    def fake(arguments: list[str]) -> str:
        calls.append(arguments)
        if arguments[0] == "approve":
            state.pop(arguments[1])
            return json.dumps({"request": arguments[1], "status": "approved"})
        return "\n".join(state.values())

    approved, left = approve.approve_release(
        fake, "quoin.engagements", "r1", "user:a@example.invalid"
    )
    assert approved == ["agent/session/x", "model/alias/assistant"]
    assert left == ["quoin.engagements agent/session/x", "other.app agent/session/y"]
    assert [c[1] for c in calls if c[0] == "approve"] == ["a", "b"]
    assert all(
        c[2:4] == ["--as", "user:a@example.invalid"] for c in calls if c[0] == "approve"
    )
    assert set(state) == {"c", "d"}
    assert "approved agent/session/x" in capsys.readouterr().out
