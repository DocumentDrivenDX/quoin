"""The demo model's part in topic watch: rules in place of a model's judgement."""

from __future__ import annotations

import json
import re

from tether.client import ModelRequest, ModelResponse

from .brief import MIN_EXCERPT
from .demo_replies import call, read, say
from .watch import CADENCES

WATCH = re.compile(r"\bwat-[0-9a-f]{16}\b")
TOPIC = re.compile(r"\bwatch for ([^:]+?):", re.I)
SOURCE = re.compile(r"https://[^\s,]+[^\s,.]")


def answer(request: ModelRequest) -> ModelResponse:
    start = max(i for i, m in enumerate(request.messages) if m.role == "user")
    asked, last = request.messages[start].content, request.messages[-1]
    offered = {tool.name for tool in request.tools}
    named = WATCH.search(asked)
    if named is None:
        return say(request, "Start a watch on the page first, then tell me its topic.")
    if "pause_watch" in offered:
        return _look_after(request, asked, named[0])
    topic, sources = TOPIC.search(asked), SOURCE.findall(asked)
    if topic is None or not sources:
        return say(request, "What should I look for, and at which addresses?")
    if last.role == "user":
        return call(request, "preview_sources", watch_id=named[0], sources=sources)
    result = read(last)
    if result is None:
        return say(request, "That was refused, so I saved nothing.")
    if "sources" in result:
        return call(
            request,
            "draft_watch",
            watch_id=named[0],
            topics=[part.strip() for part in topic[1].split(" and ")],
            sources=sources,
            recipients=["me"],
            cadence=next((c for c in CADENCES if c in asked), CADENCES[0]),
        )
    return say(request, "I saved a draft of the watch. Confirm it on the page.")


def screen(request: ModelRequest) -> ModelResponse:
    """An item is relevant when a sentence of it holds a topic's words as they are written."""
    asked = request.messages[-1].content
    topics, item = asked.removeprefix("Topics:\n").split("\n\nItem:\n", 1)
    for sentence in re.split(r"(?<=\.)\s|\n", item):
        if len(sentence) >= MIN_EXCERPT and any(
            topic.lower() in sentence.lower() for topic in topics.splitlines()
        ):
            return say(request, json.dumps({"relevant": True, "evidence": sentence}))
    return say(request, json.dumps({"relevant": False, "evidence": ""}))


def _look_after(request: ModelRequest, asked: str, watch: str) -> ModelResponse:
    if request.messages[-1].role == "user" and "pause" in asked.lower():
        return call(request, "pause_watch", watch_id=watch)
    if request.messages[-1].role == "user":
        return call(request, "list_findings", watch_id=watch)
    result = read(request.messages[-1])
    if result is None:
        return say(request, "I could not do that with the watch.")
    if "findings" in result:
        found = [f"{f['evidence']} [{f['id']}]" for f in result["findings"]]
        return say(request, " ".join(found) or "The watch has found nothing yet.")
    return say(request, "The watch is paused. You can resume it on the page.")
