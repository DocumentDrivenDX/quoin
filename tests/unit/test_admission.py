"""A scheduled run asks batten about the owner in one place, and only if allowed."""

from __future__ import annotations

from typing import Any, cast

from batten.capabilities import PeopleError, Person

from novirhyza_quoin.collect import MEMBER, Admission


class Context:
    """A roster: subject -> (roles, whether those are all of them)."""

    def __init__(
        self, roster: dict[str, tuple[set[str], bool]], broken: bool = False
    ) -> None:
        self.roster, self.broken, self.asked = roster, broken, list[str]()

    async def person(self, subject: str) -> Person | None:
        self.asked.append(subject)
        if self.broken:
            raise PeopleError("unavailable")
        if subject not in self.roster:
            return None
        roles, complete = self.roster[subject]
        return Person(subject, frozenset(roles), complete)


def ask(context: Context) -> Any:
    return cast(Any, context)


def admission(asks: bool = True) -> Admission:
    found = Admission(asks)
    found.people = {"role_a": "user:a", "role_b": "user:b", "role_c": "user:c"}
    return found


async def test_without_the_owners_yes_nobody_is_admitted_and_nothing_is_asked() -> None:
    context = Context({"user:a": ({MEMBER}, True)})
    off = admission(asks=False)
    assert await off.owner(ask(context), "role_a") == "owner_not_active"
    assert await off.person(ask(context), "user:a") is False
    assert context.asked == []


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


async def test_a_question_that_fails_says_no() -> None:
    context = Context({"user:a": ({MEMBER}, True)}, broken=True)
    assert await admission().owner(ask(context), "role_a") == "owner_not_active"
