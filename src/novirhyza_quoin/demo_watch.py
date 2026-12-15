"""The demo model's part in topic watch: rules in place of a model's judgement."""

from __future__ import annotations

import re

from tether.client import ModelRequest, ModelResponse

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


def _look_after(request: ModelRequest, asked: str, watch: str) -> ModelResponse:
    if request.messages[-1].role == "user" and "pause" in asked.lower():
        return call(request, "pause_watch", watch_id=watch)
    if request.messages[-1].role == "user":
        return say(request, "The watch is confirmed. I can pause it or change it.")
    if read(request.messages[-1]) is None:
        return say(request, "I could not pause the watch.")
    return say(request, "The watch is paused. You can resume it on the page.")
