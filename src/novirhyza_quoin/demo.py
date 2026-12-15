"""An offline, rule-based stand-in for a model, so the prototype runs without a provider.

It lists, opens the document whose title or id best fits the question, and quotes its first
sentence with a citation. Nothing it does decides access: it can only ask for a tool.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import re
from collections.abc import AsyncIterator
from typing import Any

from tether.client import (
    AttemptIdentity,
    Message,
    ModelRequest,
    ModelResponse,
    ResponseReceipt,
    StreamItem,
    TextDelta,
    TokenUsage,
)

ENGAGEMENT = re.compile(r"\beng-[a-z0-9-]+\b")
DOCUMENT = re.compile(r"\bdoc-[a-z0-9-]+\b")
MENTIONED = re.compile(r"\bmentions? ([a-z0-9]+)\b", re.I)
WORD = re.compile(r"[a-z0-9]{3,}")


class DemoModel:
    """`pause_seconds` between words makes the answer stream at a readable pace."""

    provider = "demo"

    def __init__(self, pause_seconds: float = 0.0) -> None:
        self._pause = pause_seconds

    def stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        return self._stream(request)

    async def _stream(self, request: ModelRequest) -> AsyncIterator[StreamItem]:
        response = answer(request)
        identity = await _started(request)
        for piece in re.findall(r"\S+\s*", response.content):
            yield TextDelta(text=piece, identity=identity)
            await asyncio.sleep(self._pause)
        if request.attempts is not None and identity is not None:
            receipt = ResponseReceipt(
                provider=self.provider,
                endpoint="offline",
                schema_profile="model-port-v1",
                request_id_source="none",
            )
            await request.attempts.observe(identity, receipt, usage=response.usage)
        yield response


async def _started(request: ModelRequest) -> AttemptIdentity | None:
    """Record the attempt. Tether streams text to a page only for a recorded attempt."""
    if request.attempts is None:
        return None
    identity = await request.attempts.reserve()
    sent = b'{"provider":"demo"}'
    await request.attempts.start(
        identity,
        request_digest=hashlib.sha256(sent).hexdigest(),
        wire_request=json.loads(sent),
    )
    return identity


def answer(request: ModelRequest) -> ModelResponse:
    start = max(i for i, m in enumerate(request.messages) if m.role == "user")
    turn = request.messages[start:]
    question, last = turn[0].content, turn[-1]
    offered = {tool.name for tool in request.tools}
    if last.role == "user":
        return _first(request, question, offered)
    result = _read(last)
    if result is None:
        return _say(request, "I could not open that. It may not be available to you.")
    if "engagements" in result:
        found = result["engagements"]
        if not found:
            return _say(request, "There is no engagement you can ask about.")
        if "list_documents" in offered:
            best = _best(found, question)
            return _call(request, "list_documents", engagement_id=best)
        if "Documents are withheld" in request.system:
            return _say(
                request,
                "I cannot open documents here, because you can read more than one "
                "engagement and this session cannot yet be limited to one.",
            )
        titles = ", ".join(item["title"] for item in found)
        return _say(request, f"You can ask about: {titles}. Choose one on the page.")
    if "documents" in result:
        named = DOCUMENT.search(question)
        if not named and not result["documents"]:
            return _say(request, "I found no document you can read.")
        best = named[0] if named else _best(result["documents"], question)
        return _call(request, "read_document", document_id=best)
    sentence = result["text"].split(". ")[0].rstrip(".")
    return _say(request, f"{sentence} [{result['id']}].")


def _first(request: ModelRequest, question: str, offered: set[str]) -> ModelResponse:
    named, mentioned = ENGAGEMENT.search(question), MENTIONED.search(question)
    if named and mentioned and "search_documents" in offered:
        return _call(
            request, "search_documents", engagement_id=named[0], text=mentioned[1]
        )
    if named and "list_documents" in offered:
        return _call(request, "list_documents", engagement_id=named[0])
    return _call(request, "list_engagements")


def _read(message: Message) -> dict[str, Any] | None:
    """A tool's JSON answer, or None for a refusal, which is plain text."""
    try:
        value = json.loads(message.content)
    except ValueError:
        return None
    return value if isinstance(value, dict) else None


def _best(items: list[dict[str, str]], question: str) -> str:
    """The item whose title shares the most words with the question; the first on a tie."""
    wanted = set(WORD.findall(question.lower()))
    return max(
        items, key=lambda item: len(wanted & set(WORD.findall(item["title"].lower())))
    )["id"]


def _call(request: ModelRequest, name: str, **arguments: str) -> ModelResponse:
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


def _say(request: ModelRequest, text: str) -> ModelResponse:
    return ModelResponse(
        content=text, finish_reason="stop", usage=_usage(request, text)
    )


def _usage(request: ModelRequest, text: str) -> TokenUsage:
    """A fabricated count, about four characters a token."""
    sent = len(request.system) + sum(len(m.content) for m in request.messages)
    return TokenUsage(input_tokens=sent // 4 + 1, output_tokens=len(text) // 4 + 1)
