"""Run a turn as a person and read what it left behind."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator, Mapping, Sequence
from typing import TYPE_CHECKING

from tether.client import (
    Message,
    ModelPort,
    ModelRequest,
    ModelResponse,
    StreamItem,
    ToolCall,
    TurnResult,
)

from novirhyza_quoin import alerts
from novirhyza_quoin.demo import DemoModel

if TYPE_CHECKING:
    from conftest import Quoin


# A mail channel file that names the channel of the watch alerts, as a release needs.
MAIL: dict[str, object] = {
    "channels": {alerts.CHANNEL: {"templates": {alerts.TEMPLATE: {}}, "backend": {}}}
}


class Script:
    """A model that asks for exactly these tools, then stops. `loop` repeats the last one;
    `together` asks for all of them in one answer."""

    provider = "script"

    def __init__(
        self,
        *calls: tuple[str, Mapping[str, object]],
        loop: bool = False,
        together: bool = False,
    ) -> None:
        self.steps = [calls] if together else [(call,) for call in calls]
        self.loop, self.requests = loop, list[ModelRequest]()

    async def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        step = len(self.requests)
        self.requests.append(request)
        if step >= len(self.steps) and not self.loop:
            yield ModelResponse(content="Done.", finish_reason="stop")
            return
        calls = [
            ToolCall.model_validate(
                {"id": f"c{step}-{n}", "name": name, "arguments": arguments}
            )
            for n, (name, arguments) in enumerate(
                self.steps[min(step, len(self.steps) - 1)]
            )
        ]
        yield ModelResponse(tool_calls=tuple(calls), finish_reason="tool_calls")


def offered(request: ModelRequest) -> set[str]:
    return {tool.name for tool in request.tools}


def results(messages: Sequence[Message]) -> list[str]:
    return [m.content for m in messages if m.role == "tool"]


async def ask(
    quoin: Quoin, person: str, ident: str, text: str, model: ModelPort | None = None
) -> TurnResult:
    quoin.switch.model = model or DemoModel()
    client = quoin.agents.client(quoin.person(person))
    return await (await client.send(ident, text)).result()


def frames(quoin: Quoin) -> list[dict[str, object]]:
    lines = (quoin.local.settings.data / "audit.jsonl").read_text().splitlines()
    return [json.loads(line) for line in lines]


def model_calls(quoin: Quoin, mark: int) -> list[dict[str, object]]:
    found = frames(quoin)[mark:]
    return [f for f in found if str(f["operation"]).startswith("model:stream")]
