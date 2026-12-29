"""Puts the fabricated records into a deployment's empty tables, through batten.

UMF installs a deployed model only without seed rows, and a model for real use must not name
fabricated people. So a test release adds one operation that loads them. Its hook writes as the
application's batch role, because no row rule lets a person write these tables. It removes nothing: when
somebody is replaced, their entitlement row stays. A release made
without `--fabricated` has neither the operation nor the right to run these table commands.
"""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from dataclasses import astuple, replace

from batten.capabilities import Context, Hook, Proceed
from batten.contracts import (
    InstalledPerson,
    Operation,
    OperationCall,
    OperationOutcome,
)
from batten.vector import VectorError, collection

from . import search
from .grants import Installed
from .model import EXPIRES, NATIVE_PEOPLE, RECORDS, seed_rows
from .policy import Entitlement
from .records import BatchRecords, Refused, fields
from .seed import ENTITLEMENTS, GROUPS

OPERATION = Operation("load_fabricated_records", True)
# In the order they are written. What lets somebody read comes last, and a refusal before the
# permission it limits, so a load that stops half-way shows people less and never more.
COMMANDS = {
    "Engagement": "add_engagement",
    "Document": "add_document",
    "Entitlement": "add_entitlement",
    "EngagementAccess": "add_engagement_reader",
    "DocumentAccess": "add_document_reader",
}
WRITES = tuple(COMMANDS.values())
Row = tuple[str, tuple[str, ...]]


def _short(principal: str) -> str:
    return hashlib.sha256(principal.encode()).hexdigest()[:12]


def entitlements(people: Mapping[str, InstalledPerson]) -> list[Entitlement]:
    """The seed's rows about these people (fabricated name to installed person), each naming the
    person by their permanent id. A workspace has none of the seed's groups, so a
    group's row becomes one for each member. The id depends on who that is: when a fabricated
    person is later somebody else, they get a row of their own. It does not show the address."""
    return [
        replace(
            row,
            id=f"{row.id}-{person}-{_short(people[person].login)}",
            subject_kind="person",
            subject=people[person].id,
        )
        for row in ENTITLEMENTS
        for person in (
            [row.subject] if row.subject_kind == "person" else GROUPS[row.subject]
        )
        if person in people
    ]


def rows(people: Mapping[str, InstalledPerson]) -> list[Row]:
    """Every row, as (record, values), in the order to write them. `people` gives the person of
    the workspace who stands in for each fabricated one that has somebody."""
    policy = sorted(entitlements(people), key=lambda row: row.effect != "deny")
    found: list[Row] = [
        *seed_rows(people),
        *(("Entitlement", astuple(row)) for row in policy),
    ]
    order = list(COMMANDS)
    return sorted(found, key=lambda row: order.index(row[0]))


class Loader:
    """The operation's hook. `people` is the host's own map of database role to person, and
    `indexes` says whether the release has the document search."""

    def __init__(self, *, indexes: bool = True) -> None:
        self._indexes = indexes
        self.people: Installed = {}  # the host's map, set when it opens the tables

    def hooks(self) -> dict[str, Hook]:
        return {OPERATION.id: self._load}

    async def _load(
        self, call: OperationCall, context: Context, _proceed: Proceed
    ) -> OperationOutcome:
        try:
            fields(call)
            if call.phase != "invoke" or call.key is None:
                raise Refused("invalid", "invalid")
            result = await self._write(call, context)
        except Refused as error:
            return OperationOutcome(error.status, call.key or "", {}, error.code)
        except VectorError:
            return OperationOutcome(
                "unavailable", call.key or "", {}, "search_not_filled"
            )
        return OperationOutcome("succeeded", call.key or "", result)

    async def _write(self, call: OperationCall, context: Context) -> dict[str, object]:
        principals = {
            person: self.people[native]
            for person, native in NATIVE_PEOPLE.items()
            if native in self.people
        }
        if not principals:
            raise Refused("precondition_failed", "no_fabricated_people")
        records, written = BatchRecords(context.batch_tables()), rows(principals)
        for record, values in written:
            names = [name for name in RECORDS[record][1] if name != EXPIRES]
            row = dict(zip(names, values, strict=True))
            # The row's own key, so that loading again repeats no row.
            one = ":".join((record, *values[: RECORDS[record][2]]))
            try:
                await records.change(
                    replace(call, key=f"fabricated:{one}"), COMMANDS[record], **row
                )
            except Refused as error:
                if error.code != "conflict":  # which says the row is there
                    raise
        items = search.items() if self._indexes else []
        if items:
            await collection(context, search.COLLECTION).upsert(items)
        return {"records": len(written), "documents_indexed": len(items)}
