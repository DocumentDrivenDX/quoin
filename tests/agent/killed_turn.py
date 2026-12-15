"""Child process for the restart test: start a turn whose model never finishes.

Arguments: the installation's directory and the file to write the session id to."""

from __future__ import annotations

import asyncio
import sys
from collections.abc import AsyncIterator
from pathlib import Path

from conftest import installation
from tether.client import ModelRequest, StreamItem, TextDelta

from novirhyza_quoin.host import opened
from novirhyza_quoin.workflows import AGENT_ID


class Hanging:
    provider = "hanging"

    def __init__(self, reached: asyncio.Event) -> None:
        self.reached = reached

    async def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        yield TextDelta(text="Thinking")
        self.reached.set()
        await asyncio.Event().wait()


async def main(root: Path, session_file: Path) -> None:
    reached = asyncio.Event()
    app, settings = installation(root, Hanging(reached))
    async with opened(app, settings, lease_seconds=5) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        identities = host.local.identities
        actor = identities.resolve(identities.login("lead"))
        assert actor is not None
        client = host.agents.client(actor)
        session = await client.create(spec=AGENT_ID)
        turn = await client.send(session.id, "Which engagements can I ask about?")
        ended = asyncio.create_task(turn.result())
        waiting = asyncio.create_task(reached.wait())
        await asyncio.wait({ended, waiting}, return_when=asyncio.FIRST_COMPLETED)
        if ended.done():
            raise RuntimeError(f"the turn ended before its model answered: {ended}")
        session_file.write_text(session.id)
        await ended


if __name__ == "__main__":
    asyncio.run(main(Path(sys.argv[1]), Path(sys.argv[2])))
