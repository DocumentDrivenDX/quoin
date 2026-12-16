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

from tether.client import (
    AttemptIdentity,
    ModelRequest,
    ModelResponse,
    ResponseReceipt,
    StreamItem,
    TextDelta,
)

from . import demo_research, demo_watch
from .demo_replies import call, read, say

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
    """Each workflow is known by a tool it offers, or by neither of the two. An engagement session
    whose documents are withheld offers none."""
    offered = {tool.name for tool in request.tools}
    if request.tags.spec_id == "batten.model":  # asked by a scheduled run, not an agent
        return demo_watch.screen(request)
    if "draft_watch" in offered:
        return demo_watch.answer(request)
    if "Documents are withheld" in request.system:
        return say(
            request,
            "I cannot open documents here, because you can read more than one "
            "engagement and this session cannot yet be limited to one.",
        )
    if "list_engagements" in offered:
        return _engagement(request, offered)
    return demo_research.answer(request)


def _engagement(request: ModelRequest, offered: set[str]) -> ModelResponse:
    start = max(i for i, m in enumerate(request.messages) if m.role == "user")
    turn = request.messages[start:]
    question, last = turn[0].content, turn[-1]
    if last.role == "user":
        return _first(request, question, offered)
    result = read(last)
    if result is None:
        return say(request, "I could not open that. It may not be available to you.")
    if "engagements" in result:
        found = result["engagements"]
        if not found:
            return say(request, "There is no engagement you can ask about.")
        if "list_documents" in offered:
            best = _best(found, question)
            return call(request, "list_documents", engagement_id=best)
        titles = ", ".join(item["title"] for item in found)
        return say(request, f"You can ask about: {titles}. Choose one on the page.")
    if "documents" in result:
        named = DOCUMENT.search(question)
        if not named and not result["documents"]:
            return say(request, "I found no document you can read.")
        best = named[0] if named else _best(result["documents"], question)
        return call(request, "read_document", document_id=best)
    sentence = result["text"].split(". ")[0].rstrip(".")
    return say(request, f"{sentence} [{result['id']}].")


def _first(request: ModelRequest, question: str, offered: set[str]) -> ModelResponse:
    named, mentioned = ENGAGEMENT.search(question), MENTIONED.search(question)
    if named and mentioned and "search_documents" in offered:
        return call(
            request, "search_documents", engagement_id=named[0], text=mentioned[1]
        )
    if named and "list_documents" in offered:
        return call(request, "list_documents", engagement_id=named[0])
    return call(request, "list_engagements")


def _best(items: list[dict[str, str]], question: str) -> str:
    """The item whose title shares the most words with the question; the first on a tie."""
    wanted = set(WORD.findall(question.lower()))
    return max(
        items, key=lambda item: len(wanted & set(WORD.findall(item["title"].lower())))
    )["id"]
