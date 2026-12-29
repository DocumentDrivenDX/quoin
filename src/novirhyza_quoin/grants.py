"""How a person is named in a grant row, in one place.

Since batten 0.1.0a7 (SD-042 slice 1) a person row's `subject` is the person's permanent id.
The host hands the application its installed people, each as an `InstalledPerson` (the id and
the login), and `grant_subject` and `login_of` translate between the two through that map.
Readers (`policy.readers`, the access rows) stay keyed by login: rows are translated by
`login_of` before they reach them. The map is the host's own and is not live until the host has
opened, so it is read when a call runs, never copied earlier.
"""

from __future__ import annotations

from collections.abc import Iterator, Mapping
from dataclasses import astuple, replace
from typing import Protocol

from batten.contracts import InstalledPerson

from .model import EXPIRES, RECORDS
from .policy import Entitlement
from .seed import PERSON_ENTITLEMENTS

Installed = Mapping[str, InstalledPerson]  # database role to the person who has it


class UnknownPerson(LookupError):
    """No installed person signs in as this login, so no id can be named for them."""


class Logins(Mapping[str, str]):
    """Database role to login, read from the host's own map each time, so that it follows it."""

    def __init__(self, people: Installed) -> None:
        self._people = people

    def __getitem__(self, role: str) -> str:
        return self._people[role].login

    def __iter__(self) -> Iterator[str]:
        return iter(self._people)

    def __len__(self) -> int:
        return len(self._people)


class _Batch(Protocol):
    async def execute(
        self,
        command: str,
        values: Mapping[str, object],
        /,
        *,
        key: str | None,
        mutation: bool,
    ) -> Mapping[str, object]: ...


class _Tables(Protocol):
    @property
    def batch(self) -> _Batch: ...


def grant_subject(people: Installed, login: str) -> str:
    """The `subject` of a person row for the person who signs in as `login`: their permanent id."""
    for person in people.values():
        if person.login == login:
            return person.id
    raise UnknownPerson(login)


def login_of(people: Installed, subject: str) -> str:
    """The login that a person row's `subject` stands for. A subject no installed person has is
    returned as it is, and so matches nobody's login."""
    for person in people.values():
        if person.id == subject:
            return person.login
    return subject


def person_rows(ids: Mapping[str, str]) -> list[Entitlement]:
    """The seed's person rows about these people (login to permanent id), each row's subject
    the id."""
    return [
        replace(row, subject=ids[row.subject])
        for row in PERSON_ENTITLEMENTS
        if row.subject in ids
    ]


async def write_person_rows(tables: _Tables, ids: Mapping[str, str]) -> None:
    """Write the seed's person rows as the batch role, once the host is open. Each row has its
    own key, so a host that opens again repeats none."""
    names = [name for name in RECORDS["Entitlement"][1] if name != EXPIRES]
    for row in person_rows(ids):
        answer = await tables.batch.execute(
            "add_entitlement",
            {n: {"string": v} for n, v in zip(names, astuple(row), strict=True)},
            key=f"seed-person:{row.id}",
            mutation=True,
        )
        error = answer.get("error")
        if error is not None and (
            error.get("code") if isinstance(error, Mapping) else None
        ) not in {"conflict", "precondition_failed"}:
            raise RuntimeError(f"seed person row {row.id} was not written: {error}")
