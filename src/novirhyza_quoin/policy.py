"""Who may read what: allow rows minus deny rows (ADR-006 decisions 3 and 5).

Rows have the shape batten CONTRACT-035 reads. This module only fills the access records that
guard direct reads; it decides no call.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Literal

READING = frozenset({"read", "*"})  # the actions of the rows that say who may read


@dataclass(frozen=True)
class Entitlement:
    id: str
    subject_kind: Literal["person", "group"]
    subject: str
    action: str
    resource_kind: Literal["engagement", "document"]
    resource_id: str
    effect: Literal["allow", "deny"]


Resource = tuple[str, str]


def readers(
    chain: Sequence[Resource],
    rows: Iterable[Entitlement],
    people: Iterable[str],
    groups: Mapping[str, Sequence[str]],
) -> tuple[str, ...]:
    """The people who may read a resource. `chain` is the resource and its parents, and a
    deny anywhere in it wins. Only `read` and `*` count: a deny on `write` leaves the record
    readable. A group nobody here knows allows no one, and a deny for it is for everyone."""
    people = tuple(people)
    allowed: set[str] = set()
    denied: set[str] = set()
    for row in rows:
        if row.action not in READING:
            continue
        if not any(
            row.resource_kind == kind and row.resource_id in {ident, "*"}
            for kind, ident in chain
        ):
            continue
        who = (
            {row.subject}
            if row.subject_kind == "person"
            else set(groups.get(row.subject, people if row.effect == "deny" else ()))
        )
        (denied if row.effect == "deny" else allowed).update(who)
    return tuple(person for person in people if person in allowed - denied)
