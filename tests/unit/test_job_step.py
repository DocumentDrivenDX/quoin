from __future__ import annotations

import importlib.util
import subprocess
import sys
import tempfile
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
    every["args"] = ["permissions", "x"]
    step.refuse_unusable({**every, "env": {}, "credential": "X"})
    scripted = {k: v for k, v in every.items() if k not in ("args", "ledger")}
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


RELEASE = [
    "permissions",
    "approve-release",
    "quoin.bab",
    "deployment",
    "--expect",
    "expected-requests.json",
]


def test_the_step_script_puts_the_approver_in_right_after_the_command() -> None:
    step.refuse_unusable({**SETTINGS, "args": RELEASE})
    assert step.with_approver(RELEASE, "me@example.invalid") == [
        "permissions",
        "approve-release",
        "--as",
        "user:me@example.invalid",
        *RELEASE[2:],
    ]
    one = ["permissions", "approve", "--", "abc"]
    assert step.with_approver(one, "me@example.invalid")[:4] == [
        "permissions",
        "approve",
        "--as",
        "user:me@example.invalid",
    ]


@pytest.mark.parametrize("command", ["approve", "approve-release", "reject", "revoke"])
def test_each_command_that_takes_an_approver_gets_one(command: str) -> None:
    found = step.with_approver(["permissions", command], "me@example.invalid")
    assert found == ["permissions", command, "--as", "user:me@example.invalid"]


@pytest.mark.parametrize("command", [["permissions", "list"], ["tables-migrate", "x"]])
def test_other_commands_are_left_alone(command: list[str]) -> None:
    assert step.with_approver(command, "me@example.invalid") == command


@pytest.mark.parametrize(
    "tail",
    [
        ["--as", "user:x@example.invalid"],
        ["--as=user:x@example.invalid"],
        ["--a", "user:x@example.invalid"],
        ["--a=user:x@example.invalid"],
        ["--as"],
        ["--as", "user:x@example.invalid", "--as", "user:y@example.invalid"],
        ["--", "--as", "user:x@example.invalid"],
        ["--", "--a=user:x@example.invalid"],
    ],
)
def test_a_settings_file_cannot_mention_the_approver(tail: list[str]) -> None:
    with pytest.raises(SystemExit, match="--a or --as"):
        step.refuse_unusable({**SETTINGS, "args": [*RELEASE, *tail]})


def test_an_option_that_merely_starts_like_it_is_not_refused() -> None:
    step.refuse_unusable(
        {
            **SETTINGS,
            "args": ["tables-migrate", "--add-person", "--approve-digest", "x"],
        }
    )


def test_the_placeholder_needs_a_user_name() -> None:
    with pytest.raises(SystemExit, match="no user name"):
        step.with_approver(["permissions", "approve-release"], "")


def test_a_dry_run_is_just_another_argument() -> None:
    step.refuse_unusable({**SETTINGS, "args": [*RELEASE, "--dry-run"]})


def test_the_ledger_key_goes_only_to_the_permissions_command() -> None:
    step.refuse_unusable({**SETTINGS, "args": RELEASE, "ledger": True, "scope": "x"})
    scripted = {k: v for k, v in SETTINGS.items() if k != "args"}
    for given in (
        {**scripted, "script": "x.py", "ledger": True, "scope": "x"},
        {**SETTINGS, "args": ["tables-migrate", "x"], "ledger": True, "scope": "x"},
    ):
        with pytest.raises(SystemExit, match="ledger is for batten's own"):
            step.refuse_unusable(given)


@pytest.mark.parametrize("given", [{"args": ["x"], "script": "login.py"}, {}])
def test_exactly_one_of_args_and_script_is_required(given: dict) -> None:
    base = {k: v for k, v in SETTINGS.items() if k != "args"}
    with pytest.raises(SystemExit) as stopped:
        step.refuse_unusable({**base, **given})
    assert "exactly one of args and script" in str(stopped.value)
    step.refuse_unusable({**base, "script": "login.py"})


@pytest.mark.parametrize(
    "name", ["PYTHONPATH", "PYTHONSTARTUP", "PYTHONHOME", "PYTHONUSERBASE"]
)
def test_env_may_not_set_a_python_variable(name: str) -> None:
    with pytest.raises(SystemExit, match=f"env may not set {name}"):
        step.refuse_unusable({**SETTINGS, "env": {name: "/x"}})


def test_the_args_child_runs_isolated_and_the_script_child_keeps_dash_p() -> None:
    assert step.child_command({"args": ["tables-migrate"]}, "")[1] == "-I"
    assert step.child_command({"script": "roles.py"}, "")[1] == "-P"


def test_a_sitecustomize_on_pythonpath_does_not_run_in_the_isolated_child(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (tmp_path / "sitecustomize.py").write_text("print('RAN')\n")
    monkeypatch.setenv("PYTHONPATH", str(tmp_path))
    flag = step.child_command({"args": ["x"]}, "")[1]
    code = "import sys; print(sys.flags.safe_path)"
    isolated = subprocess.run(
        [sys.executable, flag, "-c", code], capture_output=True, text=True
    )
    assert isolated.stdout.split() == ["True"]  # the start check's own condition
    loose = subprocess.run(
        [sys.executable, "-P", "-c", code], capture_output=True, text=True
    )
    assert "RAN" in loose.stdout  # what the reviewer found: -P alone does not stop it


def required_as() -> set[str]:
    """The `permissions` subcommands whose usage line shows `--as` without brackets, which is how argparse
    prints a required option, read from the installed batten's own `--help`."""
    import re

    def help_of(*words: str) -> str:
        done = subprocess.run(
            [
                sys.executable,
                "-P",
                "-m",
                "batten.hosting.databricks",
                "permissions",
                *words,
                "--help",
            ],
            capture_output=True,
            text=True,
            cwd=tempfile.gettempdir(),
        )
        assert done.returncode == 0, done.stderr
        return done.stdout

    names = re.search(r"\{([a-z,-]+)\}", help_of())
    assert names is not None
    found: set[str] = set()
    for name in names.group(1).split(","):
        usage = help_of(name).split("\n\n")[0]
        if re.search(r"(?<![\[\w-])--as\b", usage):
            found.add(name)
    return found


def test_every_subcommand_that_requires_as_gets_the_approver() -> None:
    assert required_as() <= {item[0] for item in step.APPROVING}


def test_approving_is_exactly_the_subcommands_that_require_as_at_the_pin() -> None:
    if "approve-release" not in {c for c in required_as()}:
        pytest.skip("the installed batten is older than the pin (approve-release)")
    assert required_as() == {item[0] for item in step.APPROVING}


def test_the_output_keeps_the_first_line_of_a_full_release_approval():
    # 21 request lines of about 330 characters, then a summary: the first line names a refusal.
    lines = ["refused-first " + "x" * 320] + ["request " + "y" * 320] * 20 + ["summary"]
    output = "\n".join(lines)
    assert len(output) > 6000
    assert step.kept(output).startswith("refused-first")
