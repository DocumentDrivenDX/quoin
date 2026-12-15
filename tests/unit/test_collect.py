"""A schedule starts the job by its id, and a retry of one firing starts each watch's run once."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast

import pytest
from batten.contracts import Actor, OperationCall

from novirhyza_quoin import collect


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
    hooks = collect.CollectHooks()
    hooks.records = cast(Any, Records())
    start = hooks._starting("daily")

    async def fire(key: str) -> list[tuple[str, str, str]]:
        asked.clear()
        call = OperationCall("start-daily-watches", {}, Actor("watcher"), key)
        assert await start(call, cast(Any, None)) == {"started": 2}
        return list(asked)

    first, retried, next_day = await fire("a"), await fire("a"), await fire("b")
    assert first == retried
    assert [(ident, watch) for ident, watch, _ in first] == [
        (collect.JOBS[0]["id"], "one"),
        (collect.JOBS[0]["id"], "two"),
    ]
    assert len({key for *_, key in (*first, *next_day)}) == 4
