"""The refusals of the host-login job and the statement check, with a fake cursor. No workspace."""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest

JOB = Path(__file__).resolve().parents[2] / "deploy/job"


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, JOB / f"{name}.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


login, check = load("login"), load("extension_check")


class Fake:
    """Answers the two settings queries and a role lookup; remembers what it was asked to run."""

    def __init__(
        self, statements: int = 0, audit: str | None = None, role: bool = True
    ) -> None:
        self.answers = {
            "pg_stat_statements": (statements,),
            "pgaudit.log": (audit,),
            "pg_roles": (1,) if role else None,
        }
        self.ran: list[str] = []

    def execute(self, query, params=None):
        text = repr(query)
        self.ran.append(text)
        found = next((v for k, v in self.answers.items() if k in text), None)

        class Row:
            def fetchone(self):
                return found

        return Row()

    def changed_a_password(self) -> bool:
        return any("ALTER ROLE" in text for text in self.ran)


ACK = {login.THROWAWAY: login.THROWAWAY_VALUE}


def test_a_loaded_module_refuses_the_password() -> None:
    db = Fake(statements=3)
    assert "module is loaded" in login.refusal(db, {})
    assert not db.changed_a_password()


@pytest.mark.parametrize("value", ["yes", "true", "", login.THROWAWAY_VALUE + "x"])
def test_only_the_one_named_value_acknowledges_it(value: str) -> None:
    assert login.refusal(Fake(statements=3), {login.THROWAWAY: value}) is not None


def test_pgaudit_refuses_in_every_case_even_acknowledged() -> None:
    for audit in ("all", "ddl, role", "WRITE"):
        assert "pgaudit.log" in login.refusal(Fake(statements=0, audit=audit), {})
        assert "pgaudit.log" in login.refusal(Fake(statements=3, audit=audit), ACK)


def test_an_acknowledged_throwaway_sets_the_password() -> None:
    db = Fake(statements=3, audit="none")
    assert login.refusal(db, ACK) is None
    login.create_and_set(db, "host", "pw")
    assert db.changed_a_password()


def test_no_module_and_no_audit_needs_no_acknowledgement() -> None:
    assert login.refusal(Fake(audit=None), {}) is None
    assert login.refusal(Fake(audit="none"), {}) is None


def test_the_check_reads_the_modules_settings_and_not_the_extension_table() -> None:
    assert "pg_settings" in check.LOADED and "pg_extension" not in check.LOADED
    assert check.loaded(Fake(statements=2)) and not check.loaded(Fake(statements=0))


def test_a_declared_throwaway_leaves_a_line_for_the_run_record() -> None:
    assert "throwaway installation declared" in login.declared(ACK)
    assert login.declared({}) is None
    assert login.declared({login.THROWAWAY: "yes"}) is None


def test_the_check_reports_both_reasons_to_stop() -> None:
    assert check.reasons(Fake(statements=0, audit="none")) == []
    assert check.reasons(Fake(statements=2, audit="none")) == [
        "the pg_stat_statements module is loaded"
    ]
    both = check.reasons(Fake(statements=2, audit="ddl"))
    assert len(both) == 2 and "pgaudit.log is not none" in both
