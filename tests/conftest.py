"""One local host on a real PostgreSQL, shared by the integration tests of a directory."""

from __future__ import annotations

import socket
import uuid
from collections.abc import AsyncGenerator

import pytest
from batten.contracts import Actor, OperationCall, OperationOutcome
from batten.hosting.local import LocalRuntime, LocalSettings

from novirhyza_quoin.app import application


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class Quoin:
    def __init__(self, local: LocalRuntime) -> None:
        self.local = local

    def person(self, subject: str) -> Actor:
        actor = self.local.identities.resolve(self.local.identities.login(subject))
        assert actor is not None
        return actor

    async def call(
        self, subject: str, operation: str, key: str | None = None, **inputs: str
    ) -> OperationOutcome:
        return await self.local.host.invoke(
            OperationCall(operation, inputs, self.person(subject), key)
        )

    async def change(
        self, subject: str, operation: str, **inputs: str
    ) -> OperationOutcome:
        return await self.call(subject, operation, uuid.uuid4().hex, **inputs)

    def recorded(self) -> str:
        """Everything the host wrote down: audit frames and spans."""
        data = self.local.settings.data
        return "".join(
            (data / name).read_text() for name in ("audit.jsonl", "spans.jsonl")
        )


@pytest.fixture(scope="module")
async def quoin(
    tmp_path_factory: pytest.TempPathFactory,
) -> AsyncGenerator[Quoin]:
    root = tmp_path_factory.mktemp("quoin")
    assets = root / "assets"
    assets.mkdir()
    (assets / "index.html").write_text("<h1>Quoin</h1>")
    settings = LocalSettings(root / "data", free_port(), 4, 60.0, 65536, 64, 3600.0)
    local = LocalRuntime(application(assets), settings)
    await local.initialize()
    await local.open()
    try:
        await local.host.start()
        assert await local.host.admit(local.application.artifact)
        yield Quoin(local)
    finally:
        await local.aclose()
