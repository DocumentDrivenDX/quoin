"""A schedule starts the job by its id, and a retry of one firing starts each watch's run once."""

from __future__ import annotations

import re
from types import SimpleNamespace
from typing import Any, cast

import pytest
from batten.contracts import Actor, OperationCall
from batten.tables.batch import parse_batch_tables

from novirhyza_quoin import collect, model


def test_the_platform_takes_every_name_and_the_model_has_every_command() -> None:
    named = {declared["function"] for declared in (*collect.JOBS, *collect.SCHEDULES)}
    assert named == {operation.id for operation in collect.OPERATIONS}
    assert all(re.fullmatch(r"[a-z0-9-]+", str(name)) for name in named)
    declared = parse_batch_tables(collect.BATCH_TABLES)
    (module,) = cast(Any, model.build())["modules"]
    kinds = {
        command["id"]: command["body"]["kind"]
        for command in module["extensions"]["umf.tables"]["commands"]
    }
    assert all(kinds[name] != "read" for name in declared.writes)
    assert all(kinds[name] == "read" for name in declared.reads)


async def test_a_retried_firing_asks_for_the_same_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked: list[tuple[str, str, str]] = []

    class Job:
        def __init__(self, _context: object, ident: str) -> None:
            self.ident = ident

        async def start(self, inputs: dict[str, str], *, run_key: str) -> None:
            asked.append((self.ident, inputs["watch_id"], run_key))

    class Records:
        async def every(self, *_: object, **__: object) -> object:
            rows = [{"wat_id": "one"}, {"wat_id": "two"}]
            return SimpleNamespace(rows=rows, more=False)

    monkeypatch.setattr(collect, "job", Job)
    firing = collect._Firing(cast(Any, Records()), collect.Admission(True))

    async def fire(key: str) -> list[tuple[str, str, str]]:
        asked.clear()
        call = OperationCall("start-daily-watches", {}, Actor("watcher"), key)
        assert await firing.start(call, cast(Any, None), "daily") == {"started": 2}
        return list(asked)

    first, retried, next_day = await fire("a"), await fire("a"), await fire("b")
    assert first == retried
    assert [(ident, watch) for ident, watch, _ in first] == [
        (collect.JOBS[0]["id"], "one"),
        (collect.JOBS[0]["id"], "two"),
    ]
    assert len({key for *_, key in (*first, *next_day)}) == 4
