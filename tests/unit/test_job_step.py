from __future__ import annotations

import hashlib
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
    every = {key: 1 for key in step.KEYS if key != "script"}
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


def load_approve():
    source = SOURCE.parent / "approve_release.py"
    found = importlib.util.spec_from_file_location("approve_release", source)
    assert found is not None and found.loader is not None
    module = importlib.util.module_from_spec(found)
    found.loader.exec_module(module)
    return module


APPROVE = load_approve()
APP, REVISION, APPROVER = "quoin.engagements", "r1", "user:a@example.invalid"


def row(request: str, key: str, application: str = APP, revision: str = REVISION):
    fields = {
        "request": request,
        "key": key,
        "application": application,
        "revision": revision,
    }
    return json.dumps(fields)


class Ledger:
    """A fake of the permissions command: `approve` removes the request, unless it is in `stuck`."""

    def __init__(self, rows: dict[str, str], stuck=(), fails=()) -> None:
        self.rows, self.stuck, self.fails = dict(rows), set(stuck), set(fails)
        self.calls: list[list[str]] = []

    def __call__(self, arguments: list[str]) -> str:
        self.calls.append(arguments)
        if arguments[0] != "approve":
            return "\n".join(self.rows.values())
        request = arguments[-1]
        assert arguments[-2] == "--", "the id comes after --"
        if request in self.fails:
            raise RuntimeError("permissions approve refused")
        if request not in self.stuck:
            self.rows.pop(request)
        return json.dumps({"request": request, "status": "approved"})

    def approved(self) -> list[str]:
        return [c[-1] for c in self.calls if c[0] == "approve"]


def ledger(**kwargs) -> Ledger:
    return Ledger(
        {
            "a": row("a", "agent/session/x"),
            "b": row("b", "model/alias/assistant"),
            "c": row("c", "agent/session/x", revision="old"),
            "d": row("d", "agent/session/y", application="other.app"),
        },
        **kwargs,
    )


KEYS = ["agent/session/x", "model/alias/assistant"]
DIGEST = hashlib.sha256(("\n".join(KEYS) + "\n").encode()).hexdigest()


def test_the_release_is_read_from_the_environment_document(tmp_path) -> None:
    document = {
        "extensions": {
            "batten.environment": {"release": {"id": APP, "sha256": REVISION}}
        }
    }
    path = tmp_path / "environment.umf.json"
    path.write_text(json.dumps(document))
    assert APPROVE.release(path) == (APP, REVISION)


@pytest.mark.parametrize("id_,sha", [("", "r1"), (APP, "")])
def test_an_empty_release_id_or_revision_is_refused(tmp_path, id_, sha) -> None:
    document = {
        "extensions": {"batten.environment": {"release": {"id": id_, "sha256": sha}}}
    }
    path = tmp_path / "environment.umf.json"
    path.write_text(json.dumps(document))
    with pytest.raises(APPROVE.Refused):
        APPROVE.release(path)


def test_the_digest_is_the_sha256_of_the_sorted_keys_with_a_newline_each() -> None:
    assert APPROVE.digest(["b", "a"]) == hashlib.sha256(b"a\nb\n").hexdigest()


def test_the_listing_approves_nothing_and_prints_keys_count_and_digest(capsys) -> None:
    fake = ledger()
    assert APPROVE.list_release(fake, APP, REVISION) == KEYS
    out = capsys.readouterr().out
    assert fake.approved() == []
    assert "pending agent/session/x\npending model/alias/assistant\n" in out
    assert "left pending (not this release): other.app agent/session/y" in out
    assert f"2 pending request(s) of {APP}; digest {DIGEST}" in out


def test_the_listing_says_when_nothing_of_the_release_is_pending(capsys) -> None:
    assert APPROVE.list_release(Ledger({}), APP, REVISION) == []
    assert "nothing of the release is pending" in capsys.readouterr().out


def test_the_approving_run_approves_only_the_listed_release(capsys) -> None:
    fake = ledger()
    approved, left = APPROVE.approve_release(fake, APP, REVISION, APPROVER, 2, DIGEST)
    assert approved == KEYS
    assert left == ["other.app agent/session/y", "quoin.engagements agent/session/x"]
    assert fake.approved() == ["a", "b"]
    assert all(c[1:3] == ["--as", APPROVER] for c in fake.calls if c[0] == "approve")
    assert set(fake.rows) == {"c", "d"}
    assert "approved agent/session/x" in capsys.readouterr().out


@pytest.mark.parametrize("count,digest", [(3, DIGEST), (2, "0" * 64)])
def test_the_approving_run_refuses_when_count_or_digest_differs(count, digest) -> None:
    fake = ledger()
    with pytest.raises(APPROVE.Refused, match="approved nothing"):
        APPROVE.approve_release(fake, APP, REVISION, APPROVER, count, digest)
    assert fake.approved() == []


def test_the_approving_run_refuses_a_request_added_after_the_listing() -> None:
    fake = ledger()
    fake.rows["e"] = row("e", "egress/host/unexpected.example")
    with pytest.raises(APPROVE.Refused, match="approved nothing"):
        APPROVE.approve_release(fake, APP, REVISION, APPROVER, 2, DIGEST)
    assert fake.approved() == []


def test_the_approving_run_with_nothing_pending_is_an_error() -> None:
    with pytest.raises(APPROVE.Refused, match="nothing of the release is pending"):
        APPROVE.approve_release(
            Ledger({}), APP, REVISION, APPROVER, 0, APPROVE.digest([])
        )


def test_an_approval_that_fails_stops_the_run_and_the_earlier_ones_stand() -> None:
    fake = ledger(fails={"b"})
    with pytest.raises(RuntimeError):
        APPROVE.approve_release(fake, APP, REVISION, APPROVER, 2, DIGEST)
    assert fake.approved() == ["a", "b"]  # b was tried and refused
    assert "a" not in fake.rows and "b" in fake.rows


def test_an_approval_that_fails_first_leaves_the_later_ones_untried() -> None:
    fake = ledger(fails={"a"})
    with pytest.raises(RuntimeError):
        APPROVE.approve_release(fake, APP, REVISION, APPROVER, 2, DIGEST)
    assert fake.approved() == ["a"]
    assert "b" in fake.rows


def test_a_request_still_pending_after_the_loop_is_an_error_naming_its_key() -> None:
    fake = ledger(stuck={"b"})
    APPROVE.approve_release(fake, APP, REVISION, APPROVER, 2, DIGEST)
    with pytest.raises(APPROVE.Refused, match="second approver.*model/alias/assistant"):
        APPROVE.settled(fake, APP, REVISION)


def test_nothing_is_unsettled_when_every_approval_took() -> None:
    fake = ledger()
    APPROVE.approve_release(fake, APP, REVISION, APPROVER, 2, DIGEST)
    APPROVE.settled(fake, APP, REVISION)


def test_approving_needs_both_the_count_and_the_digest() -> None:
    assert APPROVE.expectation({}) is None
    assert APPROVE.expectation({"EXPECT_COUNT": "2", "EXPECT_DIGEST": "x"}) == (2, "x")
    for partial in (
        {"EXPECT_COUNT": "2"},
        {"EXPECT_DIGEST": "x"},
        {"EXPECT_COUNT": "n", "EXPECT_DIGEST": "x"},
    ):
        with pytest.raises(APPROVE.Refused):
            APPROVE.expectation(partial)


def test_the_settings_file_cannot_set_the_approver() -> None:
    with pytest.raises(SystemExit):
        step.refuse_unusable(
            {**SETTINGS, "env": {"APPROVER": "user:x@example.invalid"}}
        )
    with pytest.raises(SystemExit):
        step.refuse_unusable({**SETTINGS, "approver": "user:x@example.invalid"})


def test_the_child_gets_the_job_identity_as_approver() -> None:
    found = step.child_environment(SETTINGS, "dsn", {}, "me@example.invalid")
    assert found["APPROVER"] == "user:me@example.invalid"


def test_a_key_with_a_control_character_is_refused_in_both_runs(capsys) -> None:
    # Before, these two sets gave the same count and the same digest.
    one, other = ["a\nb", "c"], ["a", "b\nc"]
    assert APPROVE.digest(one) == APPROVE.digest(other)
    for keys in (one, other):
        fake = Ledger(
            {str(n): row(str(n), key) for n, key in enumerate(keys)},
        )
        with pytest.raises(APPROVE.Refused, match="request [01]: its key holds"):
            APPROVE.list_release(fake, APP, REVISION)
        with pytest.raises(APPROVE.Refused, match="control character"):
            APPROVE.approve_release(
                fake, APP, REVISION, APPROVER, 2, APPROVE.digest(one)
            )
        assert fake.approved() == []
    assert capsys.readouterr().out == ""


@pytest.mark.parametrize("given", [{"args": ["x"], "script": "login.py"}, {}])
def test_exactly_one_of_args_and_script_is_required(given: dict) -> None:
    base = {k: v for k, v in SETTINGS.items() if k != "args"}
    with pytest.raises(SystemExit) as stopped:
        step.refuse_unusable({**base, **given})
    assert "exactly one of args and script" in str(stopped.value)
    step.refuse_unusable({**base, "script": "login.py"})
