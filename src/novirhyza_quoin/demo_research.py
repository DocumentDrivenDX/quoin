"""The demo model's part in company research: rules in place of a model's judgement."""

from __future__ import annotations

import re
from typing import Any

from tether.client import ModelRequest, ModelResponse

from .demo_replies import call, read, say
from .research import TRACKS

COMPANY = re.compile(
    r"Research (?P<name>[^(]+?) \((?P<site>[a-z0-9.-]+)\), a (?P<kind>\w+)"
)
SUBJECT = re.compile(r"\bsub-[0-9a-f]{16}\b")


def answer(request: ModelRequest) -> ModelResponse:
    start = max(i for i, m in enumerate(request.messages) if m.role == "user")
    turn = request.messages[start:]
    offered = {tool.name for tool in request.tools}
    if "propose_subject" in offered:
        return _scope(request, turn[0].content, turn[-1].role == "user")
    return _collect(request, turn)


def _scope(request: ModelRequest, asked: str, first: bool) -> ModelResponse:
    if not first:
        return say(
            request,
            "I think this is the company you mean. Confirm it on the page, with any terms "
            "to keep out of searches, and I will start.",
        )
    found = COMPANY.search(asked)
    if found is None:
        return say(request, "Which company do you mean? Give its name and website.")
    return call(
        request,
        "propose_subject",
        name=found["name"],
        website=found["site"],
        kind=found["kind"],
    )


def _collect(request: ModelRequest, turn: Any) -> ModelResponse:
    """For each track: search, then archive the best page that is not archived yet."""
    named = SUBJECT.search(turn[0].content)
    if named is None:
        return say(request, "Tell me which confirmed subject to research.")
    calls = [c for m in turn for c in m.tool_calls]
    results = [read(m) for m in turn if m.role == "tool"]
    searched = [c for c in calls if c.name == "web_search"]
    last = results[-1] if results else None
    if last and last.get("results") and calls[-1].name == "web_search":
        tried = {c.arguments["url"] for c in calls if c.name == "fetch_page"}
        track = TRACKS[len(searched) - 1]
        for item in last["results"]:
            if item["url"] not in tried:
                return call(
                    request,
                    "fetch_page",
                    subject_id=named[0],
                    track=track,
                    url=item["url"],
                )
    if len(searched) < len(TRACKS):
        topic = TRACKS[len(searched)].replace("_", " ")
        return call(request, "web_search", subject_id=named[0], query=topic)
    kept = [r["source_id"] for r in results if r and "source_id" in r]
    if not kept:
        return say(request, "I found no page I could archive.")
    listed = ", ".join(f"[{source}]" for source in kept)
    return say(request, f"I archived {len(kept)} sources: {listed}.")
