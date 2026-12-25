"""Step 7's guard around batten's `permissions approve-release`, against a fake of the command."""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

import pytest

SOURCE = Path(__file__).resolve().parents[2] / "deploy/job/approve_expected.py"
spec = importlib.util.spec_from_file_location("approve_expected", SOURCE)
assert spec is not None and spec.loader is not None
guard = importlib.util.module_from_spec(spec)
spec.loader.exec_module(guard)

APPROVER = "user:me@example.invalid"


def request(key: str, status: str, reason: str = "") -> dict[str, object]:
    found: dict[str, object] = {"request": key, "key": key, "status": status}
    return found | ({"reason": reason} if reason else {})


def summary(found: int, complete: bool = True) -> dict[str, object]:
    return {"summary": True, "found": found, "complete": complete}


class Command:
    """A fake of the command: one scripted answer for the dry run, one for the real run."""

    def __init__(
        self, dry: list[dict[str, object]], real=None, dry_code: int = 0
    ) -> None:
        self.dry, self.real, self.dry_code = dry, real or [], dry_code
        self.calls: list[list[str]] = []

    def __call__(self, arguments: list[str]) -> tuple[int, str, str]:
        self.calls.append(arguments)
        if "--dry-run" in arguments:
            out = "\n".join(json.dumps(line) for line in self.dry)
            return self.dry_code, out, "refused" if self.dry_code == 2 else ""
        out = "\n".join(json.dumps(line) for line in self.real)
        return 0 if self.real and self.real[-1].get("complete") else 1, out, ""

    def real_runs(self) -> list[list[str]]:
        return [c for c in self.calls if "--dry-run" not in c]


GOOD = [
    request("a", "would_approve"),
    request("b", "would_approve"),
    summary(2),
]
DONE = [request("a", "approved"), request("b", "approved"), summary(2)]


def test_the_dry_run_comes_first_and_a_clean_one_is_followed_by_the_real_run(
    capsys,
) -> None:
    fake = Command(GOOD, DONE)
    assert guard.approve(fake, APPROVER, "") == 0
    assert "--dry-run" in fake.calls[0] and "--dry-run" not in fake.calls[1]
    assert '"status": "approved"' in capsys.readouterr().out


def test_the_approver_goes_to_as_and_the_expect_file_is_the_committed_form() -> None:
    fake = Command(GOOD, DONE)
    guard.approve(fake, APPROVER, "provider.example")
    for call in fake.calls:
        assert call[:3] == ["approve-release", "quoin.bab", "deployment"]
        assert call[call.index("--as") + 1] == APPROVER
        assert call[call.index("--expect") + 1] == "expected-requests.json"
        assert call[call.index("--resource") + 1] == "provider.example"


def test_a_request_off_the_list_stops_the_step_before_any_approval(capsys) -> None:
    dry: list[dict[str, object]] = [
        *GOOD[:2],
        request("egress/host/x", "left", "not_expected"),
        summary(3, False),
    ]
    fake = Command(dry, DONE)
    assert guard.approve(fake, APPROVER, "") == 1
    assert fake.real_runs() == []
    assert "requested but not on the list: egress/host/x" in capsys.readouterr().out


def test_an_expected_key_nobody_requested_stops_the_step(capsys) -> None:
    dry: list[dict[str, object]] = [
        *GOOD[:2],
        {"key": "model/alias/assistant", "status": "not_requested"},
        summary(2),
    ]
    fake = Command(dry, DONE)
    assert guard.approve(fake, APPROVER, "") == 1
    assert fake.real_runs() == []
    assert (
        "expected but not requested: model/alias/assistant" in capsys.readouterr().out
    )


@pytest.mark.parametrize("status", ["denied", "revoked", "expired", "withdrawn"])
def test_an_expected_key_that_ended_stops_the_step(status, capsys) -> None:
    dry = [*GOOD[:2], request("c", status, "ended"), summary(3, False)]
    fake = Command(dry, DONE)
    assert guard.approve(fake, APPROVER, "") == 1
    assert fake.real_runs() == []
    assert f"c: {status} ended" in capsys.readouterr().out


def test_an_approver_who_is_an_author_stops_the_step(capsys) -> None:
    dry = [request("a", "failed", "approval_self"), summary(1, False)]
    fake = Command(dry)
    assert guard.approve(fake, APPROVER, "") == 1
    assert fake.real_runs() == []
    assert "a: failed approval_self" in capsys.readouterr().out


def test_nothing_pending_is_its_own_error(capsys) -> None:
    fake = Command([summary(0, False)])
    assert guard.approve(fake, APPROVER, "") == 1
    assert fake.real_runs() == []
    assert "nothing of the release is pending" in capsys.readouterr().out


def test_a_refused_command_exits_2_and_runs_nothing(capsys) -> None:
    fake = Command([], dry_code=2)
    assert guard.approve(fake, APPROVER, "") == 2
    assert fake.real_runs() == []


def test_a_request_that_needs_a_second_approver_does_not_stop_the_first(capsys) -> None:
    dry: list[dict[str, object]] = [
        request("a", "would_approve"),
        request("c", "left", "needs_second_approver"),
        summary(2, False),
    ]
    real = [
        request("a", "approved"),
        request("c", "left", "needs_second_approver"),
        summary(2, False),
    ]
    fake = Command(dry, real)
    assert (
        guard.approve(fake, APPROVER, "") == 1
    )  # batten's own status, until the second person runs it
    assert len(fake.real_runs()) == 1


def test_the_real_runs_failure_is_the_steps_exit_status() -> None:
    real = [
        request("a", "approved"),
        request("b", "failed", "approval_conflict"),
        summary(2, False),
    ]
    assert guard.approve(Command(GOOD, real), APPROVER, "") == 1


def test_no_approver_is_an_error(monkeypatch) -> None:
    monkeypatch.delenv("APPROVER", raising=False)
    with pytest.raises(SystemExit, match="no approver"):
        guard.main()
