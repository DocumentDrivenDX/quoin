"""Run the model's table commands as the caller. The database's row rules decide what is seen."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import cast

from batten.contracts import OperationCall
from batten.tables import TablePort
from batten.tables.batch import BatchTables, BatchTablesError

from .model import EXPIRES

# Record and agent session ids.
IDENT = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}")
NATIVE: dict[str, tuple[str, str]] = {
    "DENIED": ("denied", "denied"),
    "INVALID": ("invalid", "invalid"),
    "WRITE_OUTCOME_UNKNOWN": ("uncertain", "original_outcome_unconfirmed"),
    "CONFLICT": ("precondition_failed", "conflict"),
}


class Refused(Exception):
    def __init__(self, status: str, code: str) -> None:
        super().__init__(code)
        self.status, self.code = status, code


MAX_PAGES = 20  # of 50 rows


@dataclass(frozen=True)
class Page:
    rows: Sequence[Mapping[str, str]]
    more: bool


def ident(value: object) -> str:
    if not isinstance(value, str) or IDENT.fullmatch(value) is None:
        raise Refused("invalid", "invalid")
    return value


def line(value: object, limit: int = 200) -> str:
    """One line of text with something in it."""
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > limit
        or not value.isprintable()
    ):
        raise Refused("invalid", "invalid")
    return value.strip()


def choice(value: object, allowed: Sequence[str]) -> str:
    if not isinstance(value, str) or value not in allowed:
        raise Refused("invalid", "invalid")
    return value


def fields(call: OperationCall, *names: str) -> tuple[object, ...]:
    """The call's inputs, which are exactly these."""
    if set(call.inputs) != set(names):
        raise Refused("invalid", "invalid")
    return tuple(call.inputs[name] for name in names)


class Records:
    def __init__(self, tables: TablePort) -> None:
        self._tables = tables

    async def one(
        self, call: OperationCall, command: str, **inputs: str
    ) -> Mapping[str, str]:
        rows = (await self.page(call, command, **inputs)).rows
        if not rows:
            raise Refused("not_found", "not_found")
        return rows[0]

    async def page(self, call: OperationCall, command: str, **inputs: str) -> Page:
        rows, cursor = await self._page(call, command, inputs, None)
        return Page(rows, cursor is not None)

    async def every(self, call: OperationCall, command: str, **inputs: str) -> Page:
        """All the rows, up to `MAX_PAGES` pages of them."""
        found: list[Mapping[str, str]] = []
        cursor: str | None = None
        for _ in range(MAX_PAGES):
            rows, cursor = await self._page(call, command, inputs, cursor)
            found += rows
            if cursor is None:
                break
        return Page(found, cursor is not None)

    async def _page(
        self,
        call: OperationCall,
        command: str,
        inputs: Mapping[str, str],
        cursor: str | None,
    ) -> tuple[list[Mapping[str, str]], str | None]:
        table = await self._execute(
            call, command, inputs, mutation=False, cursor=cursor
        )
        return (
            cast("list[Mapping[str, str]]", table["rows"]),
            cast("str | None", table.get("cursor")),
        )

    async def change(self, call: OperationCall, command: str, **inputs: str) -> None:
        """Change one row, under the call's own key, or refuse."""
        table = await self._execute(call, command, inputs, mutation=True)
        if (
            table.get("status") not in {"applied", "recovered"}
            or table.get("durability") != "committed"
        ):
            raise Refused("uncertain", "original_outcome_unconfirmed")
        # A change to a row the caller may not change, or that does not exist, is committed
        # too, with nothing changed. The receipt says so, also for a repeated call.
        receipt = table.get("receipt")
        effects = receipt.get("effects") if isinstance(receipt, Mapping) else None
        if effects != [{"integerToken": "1"}]:
            raise Refused("not_found", "not_found")

    async def _execute(
        self,
        call: OperationCall,
        command: str,
        inputs: Mapping[str, str],
        *,
        mutation: bool,
        cursor: str | None = None,
    ) -> Mapping[str, object]:
        answer = await self._tables.execute(
            call.actor,
            command,
            _values(inputs),
            key=call.key if mutation else None,
            phase=call.phase if mutation else "invoke",
            mutation=mutation,
            cursor=cursor,
        )
        error = answer.get("error")
        if error is not None:
            code = error.get("code") if isinstance(error, Mapping) else None
            raise Refused(
                *NATIVE.get(str(code), ("unavailable", "provider_unavailable"))
            )
        return cast("Mapping[str, object]", answer["table"])


# What Quoin says for each of batten's codes; anything else is `unavailable`.
BATCH: dict[str, tuple[str, str]] = {
    "denied": ("denied", "denied"),
    "invalid": ("invalid", "invalid"),
    "uncertain": ("uncertain", "original_outcome_unconfirmed"),
    "precondition_failed": ("precondition_failed", "conflict"),
}


def _values(inputs: Mapping[str, str]) -> dict[str, object]:
    return {
        name: {"timestamp" if name == EXPIRES else "string": value}
        for name, value in inputs.items()
    }


def _refused(error: BatchTablesError) -> Refused:
    return Refused(*BATCH.get(error.code, ("unavailable", "provider_unavailable")))


class BatchRecords(Records):
    """The same for a scheduled run, which is nobody: the commands the release lists, run as
    the application's batch role. Only a hook can have it, from its `context.batch_tables()`.
    It sees everyone's rows, so nothing it reads goes back to a person."""

    def __init__(self, tables: BatchTables) -> None:
        self._batch = tables

    async def _page(
        self,
        call: OperationCall,
        command: str,
        inputs: Mapping[str, str],
        cursor: str | None,
    ) -> tuple[list[Mapping[str, str]], str | None]:
        try:
            found = await self._batch.read(command, _values(inputs), cursor=cursor)
        except BatchTablesError as error:
            raise _refused(error) from None
        return cast("list[Mapping[str, str]]", list(found.rows)), found.cursor

    async def change(self, call: OperationCall, command: str, **inputs: str) -> None:
        if call.key is None:
            raise Refused("invalid", "invalid")
        try:
            changed = await self._batch.write(command, _values(inputs), key=call.key)
        except BatchTablesError as error:
            raise _refused(error) from None
        if changed != 1:
            raise Refused("not_found", "not_found")
