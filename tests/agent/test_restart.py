"""A turn whose process was killed is marked interrupted, and its owner can resume it."""

from __future__ import annotations

import asyncio
import os
import signal
import subprocess
import sys
from collections.abc import Iterator
from pathlib import Path

import pytest
from batten.hosting.local import LocalRuntime
from conftest import installation

from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.host import opened

pytestmark = pytest.mark.integration
CHILD = Path(__file__).with_name("killed_turn.py")


@pytest.fixture
def root(tmp_path: Path) -> Iterator[Path]:
    yield tmp_path
    # pgserver still counts the killed process as a user, so it leaves the server running.
    server = tmp_path / "data/pgdata/postmaster.pid"
    if server.exists():
        os.kill(int(server.read_text().splitlines()[0]), signal.SIGINT)


async def test_a_killed_turn_is_interrupted_and_resumes(root: Path) -> None:
    app, settings = installation(root, DemoModel())
    await LocalRuntime(app, settings).initialize()
    session_file = root / "session"
    env = {**os.environ, "PYTHONPATH": str(CHILD.parents[1])}
    child = subprocess.Popen(
        [sys.executable, str(CHILD), str(root), str(session_file)], env=env
    )
    try:
        async with asyncio.timeout(60):
            while not session_file.exists() or not session_file.read_text():
                assert child.poll() is None, "the child stopped early"
                await asyncio.sleep(0.05)
    finally:
        child.kill()
        child.wait()
    ident = session_file.read_text()

    async with opened(app, settings, lease_seconds=1) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        identities = host.local.identities
        actor = identities.resolve(identities.login("lead"))
        assert actor is not None
        client = host.agents.client(actor)
        async with asyncio.timeout(30):
            while (await client.get(ident)).summary.status != "interrupted":
                await asyncio.sleep(0.1)
        result = await (await client.resume(ident)).result()
        assert result.stop_reason == "final"
        assert "Harbor warehouse review" in result.messages[-1].content
