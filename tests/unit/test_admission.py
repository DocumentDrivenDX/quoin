"""A scheduled run always asks batten about the owner, in one place. A question batten refuses
or cannot answer fails the run; it is never read as "not admitted"."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest
from batten.capabilities import PeopleError, Person

from novirhyza_quoin import alerts, collect
from novirhyza_quoin.collect import MEMBER, Admission
from novirhyza_quoin.records import Refused


class Context:
    """A roster: subject -> (roles, whether those are all of them)."""

    def __init__(
        self,
        roster: dict[str, tuple[set[str], bool]],
        broken: str = "",
        after: int = 0,
    ) -> None:
        """`broken` is the code batten refuses with, once `after` questions were answered."""
        self.roster, self.broken, self.after = roster, broken, after
        self.asked = list[str]()

    async def person(self, subject: str) -> Person | None:
        self.asked.append(subject)
        if self.broken and len(self.asked) > self.after:
            raise PeopleError(self.broken)
        if subject not in self.roster:
            return None
        roles, complete = self.roster[subject]
        return Person(subject, frozenset(roles), complete)


def ask(context: Context) -> Any:
    return cast(Any, context)


def admission() -> Admission:
    found = Admission()
    found.people = {"role_a": "user:a", "role_b": "user:b", "role_c": "user:c"}
    return found


async def test_the_owner_is_the_deployments_person_for_the_role() -> None:
    context = Context({"user:a": ({MEMBER}, True)})
    asking = admission()
    assert await asking.owner(ask(context), "role_a") == ""
    assert await asking.owner(ask(context), "role_b") == "owner_not_active"
    assert await asking.owner(ask(context), "role_unknown") == "owner_not_active"
    assert context.asked == ["user:a", "user:b"]  # the unknown role is not asked about


async def test_an_owner_on_the_roster_without_the_role_is_skipped_for_that_reason() -> (
    None
):
    context = Context(
        {
            "user:a": (set(), True),  # still on the roster, holds nothing
            "user:b": ({"other"}, True),
            "user:c": (set(), False),  # the host says these are not all their roles
        }
    )
    asking = admission()
    assert await asking.owner(ask(context), "role_a") == "owner_role_missing"
    assert await asking.owner(ask(context), "role_b") == "owner_role_missing"
    # Roles that may be incomplete cannot show that one is missing; presence is what is known.
    assert await asking.owner(ask(context), "role_c") == ""


async def test_a_person_batten_cannot_ever_answer_for_is_not_admitted() -> None:
    context = Context({}, broken="not_known")
    assert await admission().owner(ask(context), "role_a") == "owner_not_active"
    assert await admission().person(ask(context), "user:a") is False


@pytest.mark.parametrize("code", ["permission_denied", "unavailable", "not_declared"])
async def test_any_other_refusal_fails_with_batten_code_and_is_not_a_skip(
    code: str,
) -> None:
    context = Context({"user:a": ({MEMBER}, True)}, broken=code)
    for asking in (
        admission().owner(ask(context), "role_a"),
        admission().person(ask(context), "user:a"),
    ):
        with pytest.raises(Refused) as failed:
            await asking
        assert (failed.value.status, failed.value.code) == (
            "unavailable",
            f"owner_check_failed:{code}",
        )


class Records:
    """A running watch that is still there at every recheck."""

    async def one(self, *_: object, **__: object) -> dict[str, object]:
        return {
            "wat_id": "w",
            "wat_status": "running",
            "wat_owner": "role_a",
            "wat_revision": "1",
            "wat_sources": "https://a.example/",
        }


async def run_refused(
    monkeypatch: pytest.MonkeyPatch, code: str, after: int
) -> list[str]:
    """Run a watch whose roster question is refused after `after` answers; what was done."""
    done: list[str] = []

    async def kept(*_: object, **__: object) -> None:
        done.append("record")

    async def collected(*_: object, **__: object) -> None:
        done.append("collect")

    async def alerted(*_: object, **__: object) -> int:
        done.append("alert")
        return 0

    monkeypatch.setattr(collect._Firing, "_keep", kept)
    monkeypatch.setattr(collect._Firing, "_collect", collected)
    monkeypatch.setattr(collect.alerts, "send", alerted)
    firing = collect._Firing(cast(Any, Records()), admission())
    context = Context({"user:a": ({MEMBER}, True)}, broken=code, after=after)
    call = cast(
        Any, SimpleNamespace(key="k", issued_at=None, arguments={"watch_id": "w"})
    )
    monkeypatch.setattr(collect, "fields", lambda *_: ("w",))
    monkeypatch.setattr(collect, "ident", lambda value: value)
    with pytest.raises(Refused) as failed:
        await firing.run(call, ask(context))
    assert (failed.value.status, failed.value.code) == (
        "unavailable",
        f"owner_check_failed:{code}",
    )
    return done


@pytest.mark.parametrize("code", ["permission_denied", "unavailable"])
async def test_a_refused_question_fails_the_run_before_any_work(
    code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert await run_refused(monkeypatch, code, after=0) == []


@pytest.mark.parametrize("code", ["permission_denied", "unavailable"])
async def test_a_refusal_at_a_recheck_fails_the_run_and_collects_and_sends_nothing(
    code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The first check was answered, so the run's row is kept; the recheck before the first source
    # is refused.
    assert await run_refused(monkeypatch, code, after=1) == ["record"]


@pytest.mark.parametrize("code", ["permission_denied", "unavailable"])
async def test_a_refusal_at_a_recipient_fails_the_run_and_sends_nothing_more(
    code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    done: list[str] = []

    class Alerts:
        async def every(self, *_: object, **__: object) -> object:
            waiting = [
                {"al_id": f"a{n}", "al_recipient": "user:a", "al_finding": "f"}
                for n in range(2)
            ]
            return SimpleNamespace(rows=waiting)

    async def never_old(*_: object) -> bool:
        return False

    async def closed(*_: object, **__: object) -> bool:
        done.append("claim")
        return True

    async def delivered(*_: object, **__: object) -> str:
        done.append("deliver")
        return "sent"

    monkeypatch.setattr(alerts, "_old", never_old)
    monkeypatch.setattr(alerts, "_close", closed)
    monkeypatch.setattr(alerts, "_deliver", delivered)
    monkeypatch.setattr(alerts, "_configured", lambda _: True)
    context = Context({"user:a": ({MEMBER}, True)}, broken=code)
    watch = {"wat_id": "w", "wat_recipients": "user:a"}
    with pytest.raises(Refused, match=f"owner_check_failed:{code}"):
        await alerts.send(
            cast(Any, Alerts()),
            cast(Any, None),
            ask(context),
            watch,
            admission().person,
        )
    assert done == [] and context.asked == ["user:a"]  # the second alert is not reached
