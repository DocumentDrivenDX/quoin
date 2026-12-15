"""The research brief: what a draft holds, its citation check, and its two versions.

The check is plain text matching, so the same draft always gets the same answer and no model
judges its own quotations (RES-03).
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass

from .records import Refused, ident, line

TRACKS = {
    "business_model": "Business model",
    "financials": "Financials",
    "leadership": "Leadership and recent events",
    "competitors": "Competitors and suppliers",
    "technology": "Technology footprint and hiring",
}
VERSIONS = ("internal", "shareable")
MAX_STATEMENTS = 40
MAX_TEXT = 600
MIN_EXCERPT = 20  # characters; a shorter one could be found in almost any page
SCHEMA: dict[str, object] = {
    "type": "array",
    "items": {
        "type": "object",
        "properties": {
            "track": {"type": "string", "enum": list(TRACKS)},
            "text": {"type": "string"},
            "source_id": {"type": "string"},
            "excerpt": {"type": "string"},
            "hypothesis": {"type": "boolean"},
            "internal": {"type": "boolean"},
        },
        "required": [
            "track",
            "text",
            "source_id",
            "excerpt",
            "hypothesis",
            "internal",
        ],
        "additionalProperties": False,
    },
}


@dataclass(frozen=True)
class Statement:
    track: str
    text: str
    source_id: str
    excerpt: str
    hypothesis: bool
    internal: bool


def parse(value: object) -> tuple[Statement, ...]:
    if (
        not isinstance(value, Sequence)
        or isinstance(value, str)
        or not 1 <= len(value) <= MAX_STATEMENTS
    ):
        raise Refused("invalid", "invalid")
    return tuple(_statement(item) for item in value)


def _statement(item: object) -> Statement:
    if not isinstance(item, Mapping) or set(item) != set(
        Statement.__dataclass_fields__
    ):
        raise Refused("invalid", "invalid")
    track, excerpt = item["track"], item["excerpt"]
    flags = item["hypothesis"], item["internal"]
    if (
        track not in TRACKS
        or not isinstance(excerpt, str)
        or len(excerpt) > MAX_TEXT
        or not all(isinstance(flag, bool) for flag in flags)
    ):
        raise Refused("invalid", "invalid")
    return Statement(
        str(track),
        line(item["text"], MAX_TEXT),
        ident(item["source_id"]),
        _spaced(excerpt),
        *flags,
    )


def dump(statements: Sequence[Statement]) -> str:
    return json.dumps([asdict(statement) for statement in statements])


def load(body: str) -> tuple[Statement, ...]:
    return tuple(Statement(**item) for item in json.loads(body))


def _spaced(text: str) -> str:
    """A page's line breaks and runs of spaces are layout, not words."""
    return " ".join(text.split())


def failures(
    statements: Sequence[Statement], texts: Mapping[str, str]
) -> list[dict[str, object]]:
    """The statements, counted from 1, whose excerpt is not word for word in the source."""
    found: list[dict[str, object]] = []
    for number, statement in enumerate(statements, 1):
        text = texts.get(statement.source_id)
        if text is None:
            problem = "source_not_archived"
        elif len(statement.excerpt) < MIN_EXCERPT:
            problem = "excerpt_too_short"
        elif statement.excerpt not in _spaced(text):
            problem = "excerpt_not_in_source"
        else:
            continue
        found.append({"statement": number, "problem": problem})
    return found


def render(
    name: str,
    statements: Sequence[Statement],
    sources: Mapping[str, Mapping[str, str]],
    version: str,
) -> str:
    """The brief as Markdown. The shareable version leaves out every internal statement, and
    every source that only those cite."""
    shown = [s for s in statements if version == "internal" or not s.internal]
    cited = list(dict.fromkeys(s.source_id for s in shown))
    lines = [f"# {name}", "", f"Company research brief, {version} version."]
    for track, title in TRACKS.items():
        lines += ["", f"## {title}", ""]
        rows = [s for s in shown if s.track == track]
        if not rows:
            held = any(s.track == track for s in statements)
            lines.append(
                "Evidence was found, and none of it is for sharing."
                if held
                else "No evidence was found."
            )
        for row in rows:
            label = "Internal. " if row.internal else ""
            label += "Hypothesis. " if row.hypothesis else ""
            number = cited.index(row.source_id) + 1
            lines.append(f'- {label}{row.text} [{number}]: "{row.excerpt}"')
    lines += ["", "## Sources", ""]
    for number, source in enumerate(cited, 1):
        row = sources[source]
        lines.append(
            f"{number}. {row['title']}, {row['url']}, archived {row['archived_on']}"
        )
    return "\n".join(lines) + "\n"
