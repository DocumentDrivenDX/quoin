"""How a person is named in a grant row, in one place.

A person row's `subject` is whatever `grant_subject` returns for the login the host signs the
person in with, and `login_of` takes it back. Today the two are the same string, so nothing is
translated. Batten's SD-042 changes the subject of a person row to the person's permanent id;
when Quoin moves to the release that carries it, only these two functions and the map they read
change. Readers (`policy.readers`, the access rows) stay keyed by login: rows are translated by
`login_of` before they reach them.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import astuple, replace
from typing import Protocol

from .model import EXPIRES, RECORDS
from .policy import Entitlement
from .seed import PERSON_ENTITLEMENTS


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


def grant_subject(login: str) -> str:
    """The `subject` of a person row for the person who signs in as `login`."""
    return login


def login_of(subject: str) -> str:
    """The login that a person row's `subject` stands for."""
    return subject


def person_rows(logins: Iterable[str]) -> list[Entitlement]:
    """The seed's person rows about these people, with each subject as a grant names it."""
    known = set(logins)
    return [
        replace(row, subject=grant_subject(row.subject))
        for row in PERSON_ENTITLEMENTS
        if row.subject in known
    ]


async def write_person_rows(tables: _Tables, logins: Iterable[str]) -> None:
    """Write the seed's person rows as the batch role, once the host is open. Each row has its
    own key, so a host that opens again repeats none."""
    names = [name for name in RECORDS["Entitlement"][1] if name != EXPIRES]
    for row in person_rows(logins):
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
