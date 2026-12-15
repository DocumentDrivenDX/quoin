"""One local host on a real PostgreSQL, shared by the integration tests of a directory."""

from __future__ import annotations

import socket
import uuid
from collections.abc import AsyncGenerator, AsyncIterator
from pathlib import Path

import pytest
from batten.contracts import Actor, OperationCall, OperationOutcome
from batten.hosting.local import LocalSettings
from batten.network.egress import Transport
from batten.notify import Backend
from batten.notify.memory import Outbox
from batten.tether import RecordingPort
from tether.client import ModelPort, ModelRequest, StreamItem

from novirhyza_quoin.app import QuoinApplication, application
from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.host import Host, demo_binding, install, opened
from novirhyza_quoin.recorded import RecordedWeb
from novirhyza_quoin.search import binding


def free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return int(probe.getsockname()[1])


class Switch:
    """The demo model, unless a test puts another in its place."""

    provider = "switch"

    def __init__(self) -> None:
        self.model: ModelPort = DemoModel()

    def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        return self.model.stream(request)


def installation(
    root: Path,
    model: ModelPort,
    web: Transport | None = None,
    mail: Backend | None = None,
) -> tuple[QuoinApplication, LocalSettings]:
    assets = root / "assets"
    assets.mkdir(exist_ok=True)
    (assets / "index.html").write_text("<h1>Quoin</h1>")
    (assets / "thumbnail.svg").write_text("<svg xmlns='http://www.w3.org/2000/svg'/>")
    settings = LocalSettings(root / "data", free_port(), 4, 60.0, 65536, 64, 3600.0)
    vectors = binding(settings.data)
    web = web or RecordedWeb()
    mail = mail or Outbox()
    return application(assets, demo_binding(model), vectors, web, mail), settings


class Quoin:
    def __init__(
        self,
        host: Host,
        switch: Switch,
        port: RecordingPort,
        web: RecordedWeb,
        mail: Outbox,
    ) -> None:
        self.host, self.local, self.agents = host, host.local, host.agents
        self.switch, self.port, self.web, self.mail = switch, port, web, mail
        self._signed_in: dict[str, Actor] = {}

    def person(self, subject: str) -> Actor:
        if (
            subject not in self._signed_in
        ):  # the host allows a limited number of sign-ins
            found = self.local.identities.resolve(self.local.identities.login(subject))
            assert found is not None
            self._signed_in[subject] = found
        return self._signed_in[subject]

    async def call(
        self, subject: str, operation: str, key: str | None = None, **inputs: object
    ) -> OperationOutcome:
        return await self.local.host.invoke_scoped(
            OperationCall(operation, inputs, self.person(subject), key)
        )

    async def change(
        self, subject: str, operation: str, **inputs: object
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
    switch = Switch()
    port = RecordingPort(switch)
    web, mail = RecordedWeb(), Outbox()
    app, settings = installation(tmp_path_factory.mktemp("quoin"), port, web, mail)
    await install(app, settings)
    async with opened(app, settings) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        yield Quoin(host, switch, port, web, mail)
