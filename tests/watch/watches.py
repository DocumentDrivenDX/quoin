"""Make a watch the way its owner does."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import TYPE_CHECKING, LiteralString

import psycopg
from tether.client import ModelRequest, ModelResponse, StreamItem

from novirhyza_quoin import watch_agent

if TYPE_CHECKING:
    from conftest import Quoin

FEED = "https://shelf-trade.example/news.xml"
DRAFT: dict[str, object] = {
    "topics": ["warehouse"],
    "sources": [FEED],
    "recipients": ["me"],
    "cadence": "daily",
}


async def session(quoin: Quoin, person: str = "analyst") -> str:
    client = quoin.agents.client(quoin.person(person))
    return (await client.create(spec=watch_agent.AGENT_ID)).id


async def started(
    quoin: Quoin, *terms: str, person: str = "analyst"
) -> tuple[str, str]:
    ident = await session(quoin, person)
    made = await quoin.change(
        person, "start_watch", session_id=ident, withheld_terms=list(terms)
    )
    assert made.status == "succeeded", made
    return ident, str(made.result["watch_id"])


async def running(
    quoin: Quoin, *terms: str, person: str = "analyst", **changes: object
) -> tuple[str, str]:
    """A session and its watch, drafted and confirmed."""
    ident, watch = await started(quoin, *terms, person=person)
    await revised(quoin, watch, person=person, **changes)
    return ident, watch


async def revised(
    quoin: Quoin, watch: str, person: str = "analyst", **changes: object
) -> None:
    draft = await quoin.change(
        person, "draft_watch", watch_id=watch, **{**DRAFT, **changes}
    )
    done = await quoin.change(
        person,
        "confirm_watch",
        watch_id=watch,
        revision=draft.result["revision"],
    )
    assert done.status == "succeeded", done


def rows(quoin: Quoin, query: LiteralString, *values: str) -> list[tuple[str, ...]]:
    """As the database's owner, for what no person may read or do."""
    with psycopg.connect(quoin.local.tables.server.get_uri()) as connection:
        done = connection.execute(query, values)
        return done.fetchall() if done.description else []


class Verdict:
    """A screening model that always gives this answer."""

    provider = "verdict"

    def __init__(self, answer: object) -> None:
        self.answer, self.requests = answer, list[ModelRequest]()

    async def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        self.requests.append(request)
        yield ModelResponse(content=json.dumps(self.answer), finish_reason="stop")
