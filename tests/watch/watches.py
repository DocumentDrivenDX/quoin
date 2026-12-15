"""Make a watch the way its owner does."""

from __future__ import annotations

from typing import TYPE_CHECKING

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
