"""The demo model's part in company research: rules in place of a model's judgement."""

from __future__ import annotations

import re
from collections.abc import Sequence

from tether.client import Message, ModelRequest, ModelResponse

from .brief import VERSIONS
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
    named = SUBJECT.search(turn[0].content)
    if named is None:
        return say(request, "Tell me which confirmed subject this is about.")
    if "web_search" in offered:
        return _collect(request, turn, named[0])
    if "verify_citations" not in offered:
        return _draft(request, named[0])
    return _review(request, turn, named[0])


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


def _collect(
    request: ModelRequest, turn: Sequence[Message], subject: str
) -> ModelResponse:
    """For each track: search, then archive the first page that was not tried yet."""
    calls = [c for m in turn for c in m.tool_calls]
    results = [read(m) for m in turn if m.role == "tool"]
    searched = [c for c in calls if c.name == "web_search"]
    last = results[-1] if results else None
    if last and last.get("results") and calls[-1].name == "web_search":
        tried = {c.arguments["url"] for c in calls if c.name == "fetch_page"}
        for item in last["results"]:
            if item["url"] not in tried:
                return call(
                    request,
                    "fetch_page",
                    subject_id=subject,
                    track=TRACKS[len(searched) - 1],
                    url=item["url"],
                )
    if len(searched) < len(TRACKS):
        topic = TRACKS[len(searched)].replace("_", " ")
        return call(request, "web_search", subject_id=subject, query=topic)
    kept = sum(1 for r in results if r and "source_id" in r)
    return say(
        request,
        f"I archived {kept} pages and found no more. That is too few to draft a brief.",
    )


def _draft(request: ModelRequest, subject: str) -> ModelResponse:
    """One statement for each page: its first sentence. The last is an internal hypothesis."""
    pages: dict[str, tuple[str, str]] = {}
    for message in request.messages:
        for made in message.tool_calls:
            if made.name == "fetch_page":
                pages[made.id] = (str(made.arguments["track"]), "")
        found = read(message) if message.role == "tool" else None
        if found and "source_id" in found and message.tool_call_id in pages:
            track, _text = pages[message.tool_call_id]
            pages[found["source_id"]] = (track, found["text"])
    kept = [(key, *value) for key, value in pages.items() if value[1]]
    if not kept:
        return say(request, "I cannot see the archived pages from here.")
    statements = [
        {
            "track": track,
            "text": text.split(". ")[0].rstrip(".") + ".",
            "source_id": source,
            "excerpt": text.split(". ")[0],
            "hypothesis": source == kept[-1][0],
            "internal": source == kept[-1][0],
        }
        for source, track, text in kept
    ]
    return call(request, "save_brief_draft", subject_id=subject, statements=statements)


def _review(
    request: ModelRequest, turn: Sequence[Message], subject: str
) -> ModelResponse:
    """Check, then render both versions. These rules copy excerpts, so none should fail."""
    results = [r for m in turn if m.role == "tool" and (r := read(m))]
    checks = [r for r in results if "failures" in r]
    if not checks:
        return call(request, "verify_citations", subject_id=subject)
    if checks[-1]["failures"]:
        return say(
            request, "Some citations failed the check, so there is no brief yet."
        )
    rendered = {r["version"] for r in results if "markdown" in r}
    for version in VERSIONS:
        if version not in rendered:
            return call(request, "render_brief", subject_id=subject, version=version)
    return say(
        request,
        f"The brief is ready. I checked {checks[-1]['checked']} citations against the "
        "archived pages. You can open the internal and the shareable version.",
    )
