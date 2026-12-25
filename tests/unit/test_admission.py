"""A scheduled run asks batten whether a person is admitted, in one place, and only if allowed."""

from __future__ import annotations

from typing import Any, cast

from batten.capabilities import PeopleError, Person

from novirhyza_quoin.collect import Admission


class Context:
    def __init__(self, admitted: set[str], broken: bool = False) -> None:
        self.admitted, self.broken, self.asked = admitted, broken, list[str]()

    async def person(self, subject: str) -> Person | None:
        self.asked.append(subject)
        if self.broken:
            raise PeopleError("unavailable")
        return Person(subject, frozenset(), True) if subject in self.admitted else None


def ask(context: Context) -> Any:
    return cast(Any, context)


async def test_without_the_owners_yes_nobody_is_admitted_and_nothing_is_asked() -> None:
    context = Context({"user:a"})
    admission = Admission()
    admission.people = {"role_a": "user:a"}
    assert await admission.owner(ask(context), "role_a") is False
    assert await admission.person(ask(context), "user:a") is False
    assert context.asked == []


async def test_the_owner_is_the_deployments_person_for_the_role() -> None:
    context = Context({"user:a"})
    admission = Admission(asks=True)
    admission.people = {"role_a": "user:a", "role_b": "user:b"}
    assert await admission.owner(ask(context), "role_a") is True
    assert await admission.owner(ask(context), "role_b") is False  # no longer admitted
    assert await admission.owner(ask(context), "role_unknown") is False
    assert context.asked == ["user:a", "user:b"]  # the unknown role is not asked about


async def test_a_question_that_fails_says_no() -> None:
    admission = Admission(asks=True)
    admission.people = {"role_a": "user:a"}
    assert (
        await admission.owner(ask(Context({"user:a"}, broken=True)), "role_a") is False
    )
