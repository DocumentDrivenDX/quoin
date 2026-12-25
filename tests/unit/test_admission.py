"""A scheduled run always asks batten about the owner, in one place. A question batten refuses
or cannot answer fails the run; it is never read as "not admitted"."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest
from batten.capabilities import PeopleError, Person

from novirhyza_quoin import collect
from novirhyza_quoin.collect import MEMBER, Admission
from novirhyza_quoin.records import Refused


class Context:
    """A roster: subject -> (roles, whether those are all of them)."""

    def __init__(
        self, roster: dict[str, tuple[set[str], bool]], broken: str = ""
    ) -> None:
        self.roster, self.broken, self.asked = roster, broken, list[str]()

    async def person(self, subject: str) -> Person | None:
        self.asked.append(subject)
        if self.broken:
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


@pytest.mark.parametrize("code", ["permission_denied", "unavailable"])
async def test_a_refused_question_fails_the_run_before_any_work(
    code: str, monkeypatch: pytest.MonkeyPatch
) -> None:
    done: list[str] = []

    class Records:
        async def one(self, *_: object, **__: object) -> dict[str, object]:
            return {
                "wat_id": "w",
                "wat_status": "running",
                "wat_owner": "role_a",
                "wat_sources": "https://a.example/",
            }

    async def note(name: str, *_: object, **__: object) -> None:
        done.append(name)

    async def kept(*args: object, **_: object) -> None:
        await note("record", *args)

    async def collected(*args: object, **_: object) -> None:
        await note("collect", *args)

    async def alerted(*args: object, **_: object) -> int:
        await note("alert", *args)
        return 0

    monkeypatch.setattr(collect._Firing, "_keep", kept)
    monkeypatch.setattr(collect._Firing, "_collect", collected)
    monkeypatch.setattr(collect.alerts, "send", alerted)
    firing = collect._Firing(cast(Any, Records()), admission())
    context = Context({"user:a": ({MEMBER}, True)}, broken=code)
    call = cast(
        Any, SimpleNamespace(key="k", issued_at=None, arguments={"watch_id": "w"})
    )
    monkeypatch.setattr(collect, "fields", lambda *_: ("w",))
    monkeypatch.setattr(collect, "ident", lambda value: value)
    with pytest.raises(Refused, match=f"owner_check_failed:{code}"):
        await firing.run(call, ask(context))
    assert done == []
