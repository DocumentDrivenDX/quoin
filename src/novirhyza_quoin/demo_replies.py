"""What the demo model's rules read and answer with."""

from __future__ import annotations

import json
from typing import Any

from tether.client import Message, ModelRequest, ModelResponse, TokenUsage


def read(message: Message) -> dict[str, Any] | None:
    """A tool's JSON answer, or None for a refusal, which is plain text."""
    try:
        value = json.loads(message.content)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def call(request: ModelRequest, name: str, /, **arguments: object) -> ModelResponse:
    call = {
        "id": f"call-{len(request.messages)}",
        "name": name,
        "arguments": arguments,
    }
    return ModelResponse.model_validate(
        {
            "tool_calls": [call],
            "finish_reason": "tool_calls",
            "usage": _usage(request, json.dumps(arguments)),
        }
    )


def say(request: ModelRequest, text: str) -> ModelResponse:
    return ModelResponse(
        content=text, finish_reason="stop", usage=_usage(request, text)
    )


def _usage(request: ModelRequest, text: str) -> TokenUsage:
    """A fabricated count, about four characters a token."""
    sent = len(request.system) + sum(len(m.content) for m in request.messages)
    return TokenUsage(input_tokens=sent // 4 + 1, output_tokens=len(text) // 4 + 1)
