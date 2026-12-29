"""Who may read an engagement, changed while Quoin runs (ADR-006 decisions 3 and 5).

Batten decides every call from the entitlement rows. The row rules behind it read one access row
for each person and record, and somebody has to write those when the entitlement rows change. No
row rule lets a person do it, so these hooks write them as the application's batch role.

- `change_access` adds or removes a team or an exclusion, then settles the engagement. Batten
  first checks that the caller's role has it and that a `manage` row names them.
- `refresh_access` settles the caller's own access rows and nobody else's: on a first visit, when
  a person has a database role and no row yet, and after an entitlement has ended by itself.
  First it turns each grant that waits for the caller's login into an entitlement row on their
  permanent id.

A person row names the permanent id, which only an installed person has. An exclusion of a login
nobody installed has that id for is kept as a pending grant, by login, outside the entitlement rows:
it decides nothing until the person first signs in, and can be withdrawn while it waits.

To settle is to compare the access rows with what the entitlement rows say now, and write the
difference. It repeats until nothing differs, so a call that stopped half-way is simply made
again, and of two changes at once the later writer corrects the other. Nothing that is read as the
batch role goes back to a person, except how many people can read the engagement.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal, cast

from batten.capabilities import Context, Hook, Proceed
from batten.contracts import Operation, OperationCall, OperationOutcome, Resource

from .grants import Installed, UnknownPerson, grant_subject, login_of
from .model import EXPIRES, PENDING_EXPIRES
from .policy import READING, Entitlement, readers
from .policy import Resource as Record
from .records import BatchRecords, Page, Refused, choice, fields, ident, line

CHANGE = Operation(
    "change_access",
    True,
    attributes=(
        ("engagement", "engagement_id"),
        ("document", "document_id"),
        ("change", "change"),
        ("team", "team"),
        ("person", "person"),
        ("expires_at", "expires_at"),
    ),
    resource=Resource("engagement", "engagement_id", "manage"),
)
REFRESH = Operation("refresh_access", True)
OPTIONAL = {"team", "person", "document_id", "expires_at"}
BATCH_TABLES: dict[str, list[str]] = {
    "writes": [
        "add_expiring_entitlement",
        "add_entitlement",
        "remove_entitlement",
        "add_expiring_pending",
        "add_pending",
        "remove_pending",
        "add_engagement_reader",
        "add_document_reader",
        "remove_engagement_reader",
        "remove_document_reader",
    ],
    # People use the first two as well, each under their own row rules.
    "reads": [
        "list_engagements",
        "list_documents",
        "list_engagement_entitlements",
        "list_engagement_pending",
        "list_pending_for_login",
        "list_engagement_readers",
        "list_document_readers",
    ],
}
ROUNDS = 3  # the first writes, the next finds nothing to write unless somebody else did
Row = Mapping[str, str]  # an entitlement row that never ends has an empty end
Reader = tuple[str, str, str]  # the kind and id of a record, and a database role


@dataclass(frozen=True)
class _Change:
    """What the caller asked for. A team is allowed to read; a person is excluded."""

    adds: bool
    subject_kind: Literal["person", "group"]
    subject: str | None  # a person's id; None while nobody installed has the login
    record: Record
    ends: str | None
    login: str = ""  # of a person, as the caller typed it

    @property
    def pending(self) -> bool:
        return self.subject_kind == "person" and self.subject is None

    @property
    def effect(self) -> Literal["allow", "deny"]:
        return "allow" if self.subject_kind == "group" else "deny"

    def replaces(self, row: Row) -> bool:
        """A row of the same subject, record and effect that says who may read. Another
        action, such as `manage` or a deny on `write` alone, is not this operation's."""
        return row["ent_action"] in READING and (
            row["ent_subject_kind"],
            row["ent_subject"],
            (row["ent_resource_kind"], row["ent_resource_id"]),
            row["ent_effect"],
        ) == (self.subject_kind, self.subject, self.record, self.effect)

    def replaces_pending(self, row: Row) -> bool:
        return (row["pg_login"], row["pg_resource_kind"], row["pg_resource_id"]) == (
            self.login,
            *self.record,
        )

    def pending_row(self, key: str) -> dict[str, str]:
        """The pending grant to add: an exclusion by login, with an id from the call's key."""
        kind, ident = self.record
        return {
            "pg_id": "pg-" + hashlib.sha256(key.encode()).hexdigest()[:32],
            "pg_login": self.login,
            "pg_action": "*",
            "pg_resource_kind": kind,
            "pg_resource_id": ident,
            "pg_effect": "deny",
            **({PENDING_EXPIRES: self.ends} if self.ends else {}),
        }

    def row(self, key: str) -> dict[str, str]:
        """The row to add. Its id comes from the call's key, so a repeated call adds one."""
        kind, ident = self.record
        return {
            "ent_id": "ent-" + hashlib.sha256(key.encode()).hexdigest()[:32],
            "ent_subject_kind": self.subject_kind,
            "ent_subject": cast("str", self.subject),
            # A team reads and never manages. An exclusion is from everything.
            "ent_action": "read" if self.effect == "allow" else "*",
            "ent_resource_kind": kind,
            "ent_resource_id": ident,
            "ent_effect": self.effect,
            **({EXPIRES: self.ends} if self.ends else {}),
        }


@dataclass(frozen=True)
class _Found:
    """One engagement as the tables have it."""

    engagement: str
    documents: frozenset[str]
    rows: Sequence[Row]
    written: frozenset[Reader]


def _requested(call: OperationCall, people: Installed) -> tuple[str, _Change]:
    given = fields(
        replace(call, inputs={**dict.fromkeys(OPTIONAL), **call.inputs}),
        "engagement_id",
        "change",
        *sorted(OPTIONAL),
    )
    engagement, change, document, ends, person, team = given
    engagement = ident(engagement)
    adds = choice(change, ("add", "remove")) == "add"
    if (team is None) == (person is None):
        raise Refused("invalid", "team_or_person")
    if person == "*":  # rows have a `*` for any record, and none for any person
        raise Refused("invalid", "invalid")
    if (document is not None and person is None) or (ends is not None and not adds):
        raise Refused("invalid", "invalid")  # a team is for a whole engagement
    login = "" if person is None else line(person)
    subject: str | None
    if person is None:
        subject = line(team)
    else:
        try:
            subject = grant_subject(people, login)
        except UnknownPerson:
            # A grant names the permanent id, which only an installed person has: this one waits.
            subject = None
    return engagement, _Change(
        adds,
        "group" if person is None else "person",
        subject,
        ("engagement", engagement)
        if document is None
        else ("document", ident(document)),
        None if ends is None else _end(ends),
        login,
    )


def _end(value: object) -> str:
    """A time with its zone, still to come, in the form the tables take."""
    try:
        found = datetime.fromisoformat(line(value))
    except ValueError:
        raise Refused("invalid", "invalid") from None
    if found.tzinfo is None or found <= datetime.now(UTC):
        raise Refused("invalid", "expires_at_not_ahead")
    return found.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _read_end(value: object) -> str:
    """The tables give a time as `{"timestamp": ...}`, unlike text."""
    return str(value["timestamp"]) if isinstance(value, Mapping) else ""


def _live(rows: Iterable[Row], people: Installed) -> list[Entitlement]:
    """The rows that hold now, by the same clock and rule as batten's own decision."""
    now = datetime.now(UTC)
    return [
        Entitlement(
            row["ent_id"],
            cast("Literal['person', 'group']", row["ent_subject_kind"]),
            # Readers are keyed by login: a person row's subject is translated before them.
            login_of(people, row["ent_subject"])
            if row["ent_subject_kind"] == "person"
            else row["ent_subject"],
            row["ent_action"],
            cast("Literal['engagement', 'document']", row["ent_resource_kind"]),
            row["ent_resource_id"],
            cast("Literal['allow', 'deny']", row["ent_effect"]),
        )
        for row in rows
        if not row.get(EXPIRES) or datetime.fromisoformat(row[EXPIRES]) > now
    ]


def _same(row: Row, new: Row, expires: str = EXPIRES) -> bool:
    """Whether a row in the tables is the one this call adds. They write a time their own way."""

    def plain(one: Row) -> dict[str, object]:
        end = one.get(expires)
        return {**one, expires: datetime.fromisoformat(end) if end else None}

    return plain(row) == plain(new)


def _whole(page: Page) -> Sequence[Row]:
    """Part of the rows could leave an exclusion out, so part of them is no answer."""
    if page.more:
        raise Refused("unavailable", "too_many_rows")
    return page.rows


Work = Callable[[OperationCall, BatchRecords], Awaitable[dict[str, object]]]


class AccessHooks:
    """`people` is the host's own map of database role to installed person (id and login), read at
    each call, because the host fills it when it opens. `teams` gives the members of each team the host knows."""

    def __init__(self) -> None:
        self.people: Installed = {}
        self.teams: Mapping[str, Sequence[str]] = {}

    def hooks(self) -> dict[str, Hook]:
        return {
            CHANGE.id: self._as_batch(self._change),
            REFRESH.id: self._as_batch(self._refresh),
        }

    def _as_batch(self, work: Work) -> Hook:
        async def hook(
            call: OperationCall, context: Context, _proceed: Proceed
        ) -> OperationOutcome:
            try:
                if call.phase != "invoke" or not call.key:
                    raise Refused("invalid", "invalid")
                result = await work(call, BatchRecords(context.batch_tables()))
            except Refused as error:
                return OperationOutcome(error.status, call.key or "", {}, error.code)
            return OperationOutcome("succeeded", call.key, result)

        return hook

    async def _change(
        self, call: OperationCall, records: BatchRecords
    ) -> dict[str, object]:
        engagement, change = _requested(call, self.people)
        self._not_oneself(call, change)
        found = await self._find(call, records, engagement)
        kind, about = change.record
        if kind == "document" and about not in found.documents:
            raise Refused("not_found", "not_found")
        if change.pending:
            return await self._wait(call, records, engagement, change)
        new = change.row(call.key or "")
        if change.adds and any(
            row["ent_id"] == new["ent_id"] and not _same(row, new) for row in found.rows
        ):
            raise Refused("precondition_failed", "key_reused")
        kept = [row for row in found.rows if not change.replaces(row)]
        self._check(call, engagement, [*kept, new] if change.adds else kept)
        if change.adds:
            # Before the rows it replaces go, so that an exclusion never lapses in between.
            add = "add_expiring_entitlement" if change.ends else "add_entitlement"
            await records.change(call, add, **new)
            found = await self._find(call, records, engagement)
        replaced = [row["ent_id"] for row in found.rows if change.replaces(row)]
        if change.adds and new["ent_id"] not in replaced:
            replaced = []  # a repeated call, and a later one has removed its row
        for row in replaced:
            if not (change.adds and row == new["ent_id"]):
                await self._write(call, records, "remove_entitlement", ent_id=row)
        if (
            change.login
        ):  # the person is installed now: nothing of theirs is to wait any more
            await self._clear(call, records, engagement, change)
        settled, _changed = await self._settle(call, records, engagement)
        return self._answer(engagement, settled, pending=False)

    @staticmethod
    def _not_oneself(call: OperationCall, change: _Change) -> None:
        if (
            call.person_id is None
        ):  # the host names every person here; refuse what it does not
            raise Refused("precondition_failed", "own_access")
        if change.subject_kind == "person" and change.subject == call.person_id:
            # Batten asks for `manage` on the engagement and does not look at its documents, so
            # an administrator kept from one document could otherwise let themselves back in.
            raise Refused("precondition_failed", "own_access")

    @staticmethod
    def _answer(
        engagement: str, settled: Iterable[Reader], *, pending: bool
    ) -> dict[str, object]:
        return {
            "engagement_id": engagement,
            "readers": sum(kind == "engagement" for kind, _id, _role in settled),
            # True: no installed person has this login, so nothing is in force yet.
            "pending": pending,
        }

    async def _waiting(
        self, call: OperationCall, records: BatchRecords, engagement: str
    ) -> list[dict[str, str]]:
        rows = _whole(
            await records.every(
                call, "list_engagement_pending", doc_engagement=engagement
            )
        )
        return [
            {**row, PENDING_EXPIRES: _read_end(row[PENDING_EXPIRES])} for row in rows
        ]

    async def _clear(
        self,
        call: OperationCall,
        records: BatchRecords,
        engagement: str,
        change: _Change,
    ) -> None:
        for row in await self._waiting(call, records, engagement):
            if change.replaces_pending(row):
                await self._write(call, records, "remove_pending", pg_id=row["pg_id"])

    async def _wait(
        self,
        call: OperationCall,
        records: BatchRecords,
        engagement: str,
        change: _Change,
    ) -> dict[str, object]:
        """A change about somebody nobody installed has an id for: keep it, by login, until they
        first sign in (`_resolve`). The same rules as for a row: a key is for one change, and
        an add replaces the end of the one that is there."""
        new = change.pending_row(call.key or "")
        waiting = await self._waiting(call, records, engagement)
        if change.adds and any(
            row["pg_id"] == new["pg_id"] and not _same(row, new, PENDING_EXPIRES)
            for row in waiting
        ):
            raise Refused("precondition_failed", "key_reused")
        if change.adds:
            add = "add_expiring_pending" if change.ends else "add_pending"
            await records.change(call, add, **new)
            waiting = await self._waiting(call, records, engagement)
        replaced = [r["pg_id"] for r in waiting if change.replaces_pending(r)]
        if change.adds and new["pg_id"] not in replaced:
            replaced = []  # a repeated call, and a later one has removed its row
        for row in replaced:
            if not (change.adds and row == new["pg_id"]):
                await self._write(call, records, "remove_pending", pg_id=row)
        settled, _changed = await self._settle(call, records, engagement)
        return self._answer(engagement, settled, pending=True)

    def _check(
        self, call: OperationCall, engagement: str, after: Sequence[Row]
    ) -> None:
        """Refuse, before anything is written, what would be worked out wrongly or could not
        be undone by the person who does it."""
        rows = _live(after, self.people)
        for row in rows:
            if (
                row.action in READING
                and row.subject_kind == "group"
                and row.subject not in self.teams
            ):
                raise Refused("precondition_failed", "team_not_known")
        me = call.actor.subject
        if not readers((("engagement", engagement),), rows, (me,), self.teams):
            raise Refused("precondition_failed", "own_access")

    async def _refresh(
        self, call: OperationCall, records: BatchRecords
    ) -> dict[str, object]:
        fields(call)
        mine = [r for r, p in self.people.items() if p.login == call.actor.subject]
        if not mine:
            raise Refused("precondition_failed", "no_role")
        resolved = await self._resolve(call, records)
        return {"changed": await self.expand(call, records, mine[0]) or resolved}

    async def _resolve(self, call: OperationCall, records: BatchRecords) -> bool:
        """The caller's first visit: each grant that waited for their login becomes an entitlement
        row on their permanent id, then stops waiting. The row's id and key come from the pending
        grant's, so a call that stopped half-way is simply made again."""
        who = call.person_id
        if who is None:
            return False
        waiting = _whole(
            await records.every(
                call, "list_pending_for_login", pg_login=call.actor.subject
            )
        )
        now = datetime.now(UTC)
        for row in waiting:
            end = _read_end(row[PENDING_EXPIRES])
            if not end or datetime.fromisoformat(end) > now:
                new = {
                    "ent_id": "ent-"
                    + hashlib.sha256(f"pending:{row['pg_id']}".encode()).hexdigest()[
                        :32
                    ],
                    "ent_subject_kind": "person",
                    "ent_subject": who,
                    "ent_action": row["pg_action"],
                    "ent_resource_kind": row["pg_resource_kind"],
                    "ent_resource_id": row["pg_resource_id"],
                    "ent_effect": row["pg_effect"],
                    **({EXPIRES: end} if end else {}),
                }
                add = "add_expiring_entitlement" if end else "add_entitlement"
                try:
                    await records.change(
                        replace(call, key=f"pending:{row['pg_id']}"), add, **new
                    )
                except Refused as error:
                    if error.code != "conflict":  # which says the row is there
                        raise
            await self._write(call, records, "remove_pending", pg_id=row["pg_id"])
        return bool(waiting)

    async def expand(
        self, call: OperationCall, records: BatchRecords, role: str
    ) -> bool:
        """Give the person who has this database role the access rows that the entitlement rows
        allow them, in every engagement, and say whether any changed. Nobody else's rows are
        touched."""
        changes = False
        for row in _whole(await records.every(call, "list_engagements")):
            _wanted, changed = await self._settle(call, records, row["eng_id"], role)
            changes = changes or changed
        return changes

    async def _find(
        self, call: OperationCall, records: BatchRecords, engagement: str
    ) -> _Found:
        async def every(command: str, field: str) -> Sequence[Row]:
            return _whole(await records.every(call, command, **{field: engagement}))

        # The entitlement rows last: what is read before them can only be older.
        documents = await every("list_documents", "doc_engagement")
        engagement_rows = await every("list_engagement_readers", "ea_engagement")
        document_rows = await every("list_document_readers", "doc_engagement")
        rows = await every("list_engagement_entitlements", "doc_engagement")
        return _Found(
            engagement,
            frozenset(row["doc_id"] for row in documents),
            [{**row, EXPIRES: _read_end(row[EXPIRES])} for row in rows],
            frozenset(
                [
                    *(
                        ("engagement", engagement, r["ea_person"])
                        for r in engagement_rows
                    ),
                    *(
                        ("document", r["da_document"], r["da_person"])
                        for r in document_rows
                    ),
                ]
            ),
        )

    def _wanted(self, found: _Found) -> frozenset[Reader]:
        rows = _live(found.rows, self.people)
        top: Record = ("engagement", found.engagement)
        chains = [(top,), *((("document", doc), top) for doc in found.documents)]
        people = {role: p.login for role, p in self.people.items()}
        return frozenset(
            (*chain[0], role)
            for chain in chains
            for reads in [set(readers(chain, rows, people.values(), self.teams))]
            for role, person in people.items()
            if person in reads
        )

    async def _settle(
        self,
        call: OperationCall,
        records: BatchRecords,
        engagement: str,
        role: str | None = None,
    ) -> tuple[frozenset[Reader], bool]:
        """Make the access rows, or only those of `role`, what the entitlement rows say.
        Returns all that are wanted, and whether any had to change."""
        for done in range(ROUNDS):
            found = await self._find(call, records, engagement)
            wanted = self._wanted(found)
            differ = [r for r in wanted ^ found.written if role in (None, r[2])]
            if not differ:
                return wanted, done > 0
            # What somebody loses goes first, so a stop half-way shows less and never more.
            for kind, about, who in sorted(differ, key=lambda r: (r in wanted, r)):
                verb = "add" if (kind, about, who) in wanted else "remove"
                key = {"ea_engagement": about, "ea_person": who}
                if kind == "document":
                    key = {"da_document": about, "da_person": who}
                await self._write(call, records, f"{verb}_{kind}_reader", **key)
        raise Refused("unavailable", "access_not_settled")

    async def _write(
        self, call: OperationCall, records: BatchRecords, command: str, **row: str
    ) -> None:
        """One row that is to be there or not, whoever wrote it. The key is new each time: the
        same row may come and go, and an old key would only repeat its old answer."""
        try:
            await records.change(replace(call, key=uuid.uuid4().hex), command, **row)
        except Refused as error:
            if error.code not in {"conflict", "not_found"}:  # it is already so
                raise


def merged(*declared: Mapping[str, Sequence[str]]) -> dict[str, object]:
    """Batch commands of several parts as the one declaration batten reads."""
    return {
        kind: sorted({name for one in declared for name in one.get(kind, ())})
        for kind in ("writes", "reads")
    }
