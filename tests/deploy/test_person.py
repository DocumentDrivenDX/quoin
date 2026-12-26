"""Argument handling and dry-run output of `scripts/person.py` and `scripts/check_ready.py`.

Nothing here calls a workspace: a runner that records commands stands in for the shell.
"""

from __future__ import annotations

import importlib.util
import io
import json
import subprocess
from pathlib import Path
from typing import cast

import check_ready
import person
import pytest
from smoke_workspace import Answer, App

ROSTER = {
    "identityBindings": [
        {"principal": "user:robin@example.org", "subject": "1001@1234", "key": "robin"},
        {"principal": "user:sam@example.org", "subject": "1002@1234", "key": "sam"},
    ],
    "roles": [
        {
            "role": "member",
            "principals": ["user:robin@example.org", "user:sam@example.org"],
        },
        {"role": "loader", "principals": ["user:robin@example.org"]},
    ],
}
BINDING = {
    "settings": {
        "endpoint": "projects/x/branches/production/endpoints/primary",
        "host": "ep.example.invalid",
    }
}
SECRET = "s3cret-value-123"
SHA = "a" * 64
ADD = [
    "add",
    "--email",
    "KIM@example.org",
    "--user-id",
    "1003",
    "--group",
    "harbor_team",
    "--app-role",
    "0000",
    "--volume",
    "/Volumes/c/s/v",
    "--steps-path",
    "/Workspace/x/step.py",
]


@pytest.fixture
def env(tmp_path: Path) -> dict[str, str]:
    (tmp_path / "rel").mkdir()
    (tmp_path / "src").mkdir()
    (tmp_path / "rel/identities.json").write_text(json.dumps(ROSTER))
    (tmp_path / "rel/data-binding.json").write_text(json.dumps(BINDING))
    (tmp_path / "src/app.yaml").write_text(
        'env:\n  - {name: BATTEN_ENVIRONMENT_SHA256, value: "fill in"}\n'
    )
    return {
        "NAME": "quoin-test-1",
        "SRC": str(tmp_path / "src"),
        "REL": str(tmp_path / "rel"),
        "BATTEN": str(tmp_path / "batten"),
        "QUOIN_MODEL_ENDPOINT": "an-endpoint",
        "WORKSPACE_PATH": "/Workspace/x/quoin",
        "DATABRICKS_TOKEN": SECRET,
    }


def run(argv: list[str], env: dict[str, str], runner=None) -> tuple[int, str]:
    out = io.StringIO()
    try:
        who, dry, first = person.settings(argv, env)
        code = person.execute(who, dry, first, out, env, runner or person._run)
    except person.Usage as error:
        return 2, str(error)
    return code, out.getvalue()


def test_dry_run_prints_every_command_and_changes_nothing(env: dict[str, str]) -> None:
    def forbidden(argv: object) -> None:
        raise AssertionError(f"a dry run ran {argv}")

    before = {
        p: p.read_bytes() for p in Path(env["REL"]).parent.rglob("*") if p.is_file()
    }
    code, text = run([*ADD, "--dry-run"], env, forbidden)
    assert code == 0
    assert before == {
        p: p.read_bytes() for p in Path(env["REL"]).parent.rglob("*") if p.is_file()
    }
    for wanted in (
        "$ databricks serving-endpoints get an-endpoint",
        "CAN_QUERY",
        "add user:kim@example.org as 1003@1234 with roles member",
        "prepare_databricks_app.py",
        "BATTEN_ENVIRONMENT_SHA256 becomes",
        "databricks jobs submit",
        '"max_retries": 0',
        '"disable_auto_optimization": true',
        "databricks apps deploy quoin-test-1",
        "--add-person",
        "--user-id",
        "1003",
        "--group",
        "harbor_team",
        "nothing was run",
    ):
        assert wanted in text, wanted
    assert SECRET not in text


def test_remove_has_fewer_steps_and_needs_less(env: dict[str, str]) -> None:
    code, text = run(["remove", "--email", "sam@example.org", "--dry-run"], env)
    assert code == 0
    assert "remove user:sam@example.org (roles held: member)" in text
    assert "--add-person" not in text and "serving-endpoints" not in text
    assert "[4/5]" in text


@pytest.mark.parametrize(
    "argv, complaint",
    [
        (ADD[:3], "--user-id"),
        (["add", "--email", "not-an-address", *ADD[3:]], "--email is not an address"),
        ([*ADD[:4], "x", *ADD[5:]], "--user-id is not a number"),
        ([*ADD, "--group", "a b"], "--group holds a character"),
        ([*ADD, "--digest", "xyz"], "--digest is not a SHA-256"),
        ([*ADD, "--from-step", "0"], "--from-step starts at 1"),
        (
            [*ADD[:-2], "--steps-path", "relative/step.py"],
            "--steps-path must be an absolute path",
        ),
    ],
)
def test_arguments_are_refused_before_anything_runs(
    env: dict[str, str], argv: list[str], complaint: str
) -> None:
    code, text = run(argv, env)
    assert code == 2 and complaint in text


def test_missing_environment_and_arguments_are_all_named(env: dict[str, str]) -> None:
    code, text = run(ADD[:5] + ["--dry-run"], {})
    assert code == 2
    for name in (
        "NAME",
        "SRC",
        "REL",
        "BATTEN",
        "QUOIN_MODEL_ENDPOINT",
        "--app-role",
        "--volume",
        "--workspace-path",
    ):
        assert name in text


def test_first_failure_stops_and_says_where_to_continue(env: dict[str, str]) -> None:
    seen: list[list[str]] = []

    def runner(argv):
        seen.append(list(argv))
        if argv[1] == "serving-endpoints":
            return subprocess.CompletedProcess(argv, 0, '{"id": "e1"}', "")
        if "permissions" in argv:
            return subprocess.CompletedProcess(argv, 1, "", f"denied {SECRET}")
        raise AssertionError(f"ran past the failure: {argv}")

    code, text = run(ADD, env, runner)
    assert code == 1
    assert "FAILED at step 1" in text and "--from-step 1" in text
    assert len(seen) == 2
    assert SECRET not in text and "denied ***" in text
    assert json.loads((Path(env["REL"]) / "identities.json").read_text()) == ROSTER


def test_a_real_run_edits_the_roster_and_the_digest(env: dict[str, str]) -> None:
    def runner(argv):
        if argv[1] == "serving-endpoints":
            return subprocess.CompletedProcess(argv, 0, '{"id": "e1"}', "")
        if "prepare_databricks_app.py" in argv[1]:
            return subprocess.CompletedProcess(
                argv, 0, f"environment SHA-256: {SHA}\nother {'b' * 64}\n", ""
            )
        return subprocess.CompletedProcess(argv, 0, "", "")

    code, text = run([*ADD, "--role", "member", "--role", "loader"], env, runner)
    assert code == person.PAUSED and code not in (0, 1, 2)
    assert (
        "PAUSED after step 6" in text
        and "not a success" in text
        and "--from-step 7" in text
    )
    for wanted in (
        "get-run-output",
        "added, unchanged or repaired",
        "is not redeployed",
        "person.py remove",
    ):
        assert wanted in text, wanted
    roster = json.loads((Path(env["REL"]) / "identities.json").read_text())
    assert roster["identityBindings"][-1] == {
        "principal": "user:kim@example.org",
        "subject": "1003@1234",
        "key": "kim",
    }
    assert [r["principals"][-1] for r in roster["roles"]] == [
        "user:kim@example.org"
    ] * 2
    assert f'value: "{SHA}"' in (Path(env["SRC"]) / "app.yaml").read_text()


@pytest.mark.parametrize(
    "roster_change, argv_change, complaint",
    [
        (lambda r: None, ["--role", "nonesuch"], "no role nonesuch"),
        (
            lambda r: r["identityBindings"].append(
                {
                    "principal": "user:other@example.org",
                    "subject": "1003@1234",
                    "key": "o",
                }
            ),
            [],
            "already bound",
        ),
    ],
)
def test_the_roster_refuses_what_it_cannot_hold(
    env: dict[str, str], roster_change, argv_change: list[str], complaint: str
) -> None:
    roster = json.loads(json.dumps(ROSTER))
    roster_change(roster)
    path = Path(env["REL"]) / "identities.json"
    path.write_text(json.dumps(roster))
    code, text = run(
        [*ADD, *argv_change],
        env,
        lambda argv: subprocess.CompletedProcess(argv, 0, '{"id": "e"}', ""),
    )
    assert code == 1 and complaint in text
    assert json.loads(path.read_text()) == roster


def test_removing_someone_not_there_fails(env: dict[str, str]) -> None:
    code, text = run(
        ["remove", "--email", "nobody@example.org"],
        env,
        lambda argv: pytest.fail("ran"),
    )
    assert code == 1 and "is not in the roster" in text


def ready_app(answer: Answer | None) -> object:
    class Fake:
        def ask(self, method: str, path: str, body: object = None) -> Answer:
            assert (method, path) == ("GET", "readiness")
            if answer is None:
                raise check_ready.Failed("no answer: URLError")
            return answer

    return Fake()


READY = {
    "ready": True,
    "host": "running",
    "audit": "ready",
    "agent_store": "open",
    "identity": "token",
}


@pytest.mark.parametrize(
    "answer, good",
    [
        (Answer(200, READY), True),
        (Answer(503, {**READY, "ready": False, "audit": "down"}), False),
        (Answer(200, {**READY, "identity": "none"}), False),
        (Answer(302, None), False),
        (None, False),
    ],
)
def test_the_readiness_line(answer: Answer | None, good: bool) -> None:
    ok, line = check_ready.check(cast(App, ready_app(answer)))
    assert ok is good and line.startswith("ready" if good else "NOT READY")


def test_the_readiness_check_asks_for_a_token_and_never_prints_it(
    capsys: pytest.CaptureFixture[str],
) -> None:
    assert check_ready.main(["https://app.example"], {}) == 2
    assert check_ready.main(["http://app.example"], {"QUOIN_TOKEN": SECRET}) == 2
    assert check_ready.token({}, "p", lambda name: f"from-{name}") == "from-p"
    assert (
        check_ready.token({"DATABRICKS_CONFIG_PROFILE": "q"}, None, lambda name: name)
        == "q"
    )
    assert (
        check_ready.token(
            {"QUOIN_TOKEN": "t", "DATABRICKS_CONFIG_PROFILE": "q"}, None, lambda n: n
        )
        == "t"
    )
    seen = capsys.readouterr()
    assert SECRET not in seen.out + seen.err


def test_a_missing_command_stops_with_the_hint_and_the_grant_stays(
    env: dict[str, str],
) -> None:
    def runner(argv):
        if argv[1] == "serving-endpoints":
            return subprocess.CompletedProcess(argv, 0, '{"id": "e1"}', "")
        if "permissions" in argv:
            return subprocess.CompletedProcess(argv, 0, "", "")
        raise FileNotFoundError(argv[0])

    code, text = run(ADD, env, runner)
    assert code == 1
    assert "FAILED at step 3: " in text and "FileNotFoundError" in text
    assert "--from-step 3" in text and "CAN_QUERY" in text and "stays granted" in text


def test_the_default_key_is_checked_against_the_roster(env: dict[str, str]) -> None:
    roster = json.loads(json.dumps(ROSTER))
    roster["identityBindings"][0]["key"] = "kim"
    (Path(env["REL"]) / "identities.json").write_text(json.dumps(roster))
    code, text = run(
        ADD, env, lambda argv: subprocess.CompletedProcess(argv, 0, '{"id": "e"}', "")
    )
    assert code == 1 and "already used: give --key" in text
    code, _ = run(
        [*ADD, "--key", "kim-2"],
        env,
        lambda argv: subprocess.CompletedProcess(argv, 0, '{"id": "e"}', ""),
    )
    assert (
        code == 1
    )  # it goes on to the preparation, which finds no digest in this fake's output


def test_the_settings_file_is_the_form_the_step_script_reads(
    env: dict[str, str],
) -> None:
    """Checked with the step script's own code, not a copy of its keys."""
    source = Path(__file__).resolve().parents[2] / "deploy/job/step.py"
    spec = importlib.util.spec_from_file_location("job_step", source)
    assert spec is not None and spec.loader is not None
    step = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(step)
    written: list[dict] = []

    def runner(argv):
        if argv[1] == "serving-endpoints":
            return subprocess.CompletedProcess(argv, 0, '{"id": "e1"}', "")
        if "prepare_databricks_app.py" in argv[1]:
            return subprocess.CompletedProcess(
                argv, 0, f"environment SHA-256: {SHA}\n", ""
            )
        if argv[:3] == ["databricks", "fs", "cp"] and argv[-1].endswith(
            "/add-person.json"
        ):
            written.append(json.loads(Path(argv[-2]).read_text()))
        return subprocess.CompletedProcess(argv, 0, "", "")

    code, _ = run(ADD, env, runner)
    assert code == person.PAUSED and len(written) == 1
    found = written[0]
    step.refuse_unusable(found)  # no key it does not read, no reserved name in env
    assert {"volume", "endpoint", "host"} <= set(found) and ("args" in found) != (
        "script" in found
    )
    assert found["volume"] == "/Volumes/c/s/v"
    environment = step.child_environment(found, step.connection(found, "me", "t"), {})
    assert environment["BATTEN_PROVISION_DATABASE_URL"].startswith("postgresql://me:t")
    assert environment["BATTEN_ENVIRONMENT_SHA256"] == SHA
    assert found["args"][-6:] == [
        "--add-person",
        "kim@example.org",
        "--user-id",
        "1003",
        "--group",
        "harbor_team",
    ]


def test_a_shared_role_binding_stops_before_any_change(env: dict[str, str]) -> None:
    rel = Path(env["REL"])
    (rel / "data-binding.json").write_text(
        json.dumps({"settings": {"connection": "secret"}})
    )
    before = {p: p.read_bytes() for p in rel.parent.rglob("*") if p.is_file()}

    def forbidden(argv: object) -> None:
        raise AssertionError(f"ran {argv}")

    code, text = run(ADD, env, forbidden)
    assert code == 2
    assert (
        "shared person role binding" in text
        and "not covered" in text
        and "Nothing was changed" in text
    )
    assert before == {p: p.read_bytes() for p in rel.parent.rglob("*") if p.is_file()}
    code, text = run([*ADD, "--dry-run"], env, forbidden)
    assert code == 2 and "shared person role binding" in text


def test_resubmitting_step_6_needs_the_digest(env: dict[str, str]) -> None:
    ok = lambda argv: subprocess.CompletedProcess(argv, 0, '{"id": "e"}', "")  # noqa: E731
    code, text = run([*ADD, "--from-step", "6"], env, ok)
    assert code == 1 and "no digest" in text
    code, _ = run([*ADD, "--from-step", "6", "--digest", SHA], env, ok)
    assert code == person.PAUSED


def test_the_settings_file_that_names_the_person_is_removed_after_success(
    env: dict[str, str],
) -> None:
    code, text = run([*ADD, "--dry-run"], env)
    assert "databricks fs rm dbfs:/Volumes/c/s/v/add-person.json" in text
    assert text.index("jobs submit") < text.index("fs rm") < text.index("apps deploy")
