"""The research brief: what a draft holds, its citation check, and its two versions.

The check is plain text matching, so the same draft always gets the same answer and no model
judges its own quotations (RES-03).
"""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Mapping, Sequence
from dataclasses import asdict, dataclass
from urllib.parse import quote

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
        spaced(excerpt),
        *flags,
    )


def dump(statements: Sequence[Statement]) -> str:
    return json.dumps([asdict(statement) for statement in statements])


def load(body: str) -> tuple[Statement, ...]:
    return tuple(Statement(**item) for item in json.loads(body))


def spaced(text: str) -> str:
    """A page's line breaks and runs of spaces are layout, not words."""
    return " ".join(text.split())


# A word or a number in the text that `_kinds` gives, one letter for each character.
WHOLE = re.compile(
    r"""
    # A number takes its sign and currency with it, also across a space: "5%" is not "- 5%".
    (?: (?:[sn-][ ]?){0,2} (?:c[ ]?)? (?:[sn-][ ]?)? \.? (?=d) )?
    [wd]
    (?: [wd]
      | '(?=[wd])
      | [n-][ ]?(?=[wd])            # "non-profitable", and "un- profitable" where a line ended
      | [ ][n-](?=w)                # "non -profitable"
      | (?<=d)[.scn](?=d)           # "1,200", "48.5", "1/3"
      | (?<=d)[ ](?=ddd(?!d))       # "1 200 000"
    )*
    (?: (?<=d) (?: [ ]?% | [ ]?c(?![ ]?d) | [sn] )+ )?   # "5 %", "5 \u20ac"
    """,
    re.VERBOSE,
)
KINDS = {
    **dict.fromkeys("-\u058a\u05be\u2010\u2011\ufe63\uff0d", "-"),
    # Dashes that stand for a hyphen in a word, and for a minus or a range at a number.
    **dict.fromkeys("\u2012\u2013\u2212", "n"),
    **dict.fromkeys("'\u2019\uff07", "'"),
    **dict.fromkeys(".,:/\u066b\u066c\uff0c\uff0e", "."),
    **dict.fromkeys("%\u2030\u066a\uff05", "%"),
}
CATEGORIES = {"L": "w", "M": "w", "Pc": "w", "N": "d", "Sc": "c", "Sm": "s"}


def _kind(character: str) -> str:
    """`w` for a letter, a combining mark or an underscore, `d` for a digit, `c` for a currency
    sign, `s` for a mathematical one, the joining characters as `KINDS` has them, and `x`."""
    if character.isspace():
        return " "
    category = unicodedata.category(character)
    return (
        KINDS.get(character)
        or CATEGORIES.get(category)
        or CATEGORIES.get(category[0], "x")
    )


def _inside(text: str) -> set[int]:
    """The places where a cut would divide a word or a number."""
    kinds = "".join(map(_kind, text))
    inside = {
        place
        for found in WHOLE.finditer(kinds)
        for place in range(found.start() + 1, found.end())
    }
    # A combining mark belongs to the character before it, whatever that is.
    return inside | {n for n, c in enumerate(text) if unicodedata.category(c)[0] == "M"}


def shortened(text: str, limit: int) -> str:
    """At most so many characters, without a part of a word or a number at the end. Text that
    is one long word is cut inside it."""
    if len(text) <= limit:
        return text
    inside = _inside(text[: limit + 100])
    return text[: next((n for n in range(limit, 0, -1) if n not in inside), limit)]


def _seen(text: str) -> str:
    """The text without its invisible format characters, such as a soft hyphen."""
    return spaced("".join(c for c in text if unicodedata.category(c) != "Cf"))


def long_enough(excerpt: str) -> bool:
    return len(_seen(excerpt)) >= MIN_EXCERPT


def quoted(excerpt: str, text: str) -> bool:
    """Whether the excerpt is in the text word for word, and cuts no word or number at either
    end: "profitable" is not a quotation of "unprofitable"."""
    excerpt, text = _seen(excerpt), _seen(text)
    start = text.find(excerpt) if excerpt else -1
    if start < 0:
        return False
    inside = _inside(text)
    while start >= 0:
        if not inside & {start, start + len(excerpt)}:
            return True
        start = text.find(excerpt, start + 1)
    return False


def failures(
    statements: Sequence[Statement], texts: Mapping[str, str]
) -> list[dict[str, object]]:
    """The statements, counted from 1, whose excerpt is not a quotation of the source."""
    found: list[dict[str, object]] = []
    for number, statement in enumerate(statements, 1):
        text = texts.get(statement.source_id)
        if text is None:
            problem = "source_not_archived"
        elif not long_enough(statement.excerpt):
            problem = "excerpt_too_short"
        elif not quoted(statement.excerpt, text):
            problem = "excerpt_not_in_source"
        else:
            continue
        found.append({"statement": number, "problem": problem})
    return found


CHECKED = (
    "Each quotation on a line of its own was found word for word in its source. The statement "
    "above it was not checked."
)
# What Markdown could act on inside a line, at the start of one, and in a bare web address.
ACTIVE = re.compile(
    r"[\\`*_{}\[\]#~|$^]|^[-+]|:(?=//)|(?<=www)\.|%(?=%)|(?<=%)%|=(?==)|(?<==)=",
    re.IGNORECASE,
)
LEADING_NUMBER = re.compile(r"^(\d{1,9})([.)])")
ENTITIES = str.maketrans({"&": "&amp;", "<": "&lt;", ">": "&gt;"})
# Control characters, and the ones that change the direction in which a line is read.
UNSEEN = re.compile(r"[\x00-\x1f\x7f-\x9f\u061c\u200e\u200f\u202a-\u202e\u2066-\u2069]")


def escaped(text: str) -> str:
    """Text as Markdown that shows exactly that text. Names, statements, excerpts and titles
    come from the model or a web page: a comment or a tag in one could hide its words."""
    plain = spaced(UNSEEN.sub("", spaced(text)))
    return LEADING_NUMBER.sub(r"\1\\\2", ACTIVE.sub(r"\\\g<0>", plain)).translate(
        ENTITIES
    )


def _address(url: str) -> str:
    """An `https` address as a Markdown link to itself. What an address may not hold as it is
    becomes percent-encoded, and so does the end of what reads as an HTML entity."""
    safe = quote(url, safe="%:/?#@!$&'()*+,;=~")
    return "<" + re.sub(r"(&#?\w+);", r"\1%3B", safe) + ">"


def render(
    name: str,
    statements: Sequence[Statement],
    sources: Mapping[str, Mapping[str, str]],
    version: str,
) -> str:
    """The brief as Markdown. The shareable version leaves out every internal statement, and
    every source that only those cite. All text that Quoin did not write is escaped. A checked
    quotation has a line of its own, which a statement cannot imitate: it is one line."""
    shown = [s for s in statements if version == "internal" or not s.internal]
    cited = list(dict.fromkeys(s.source_id for s in shown))
    lines = [f"# {escaped(name)}", "", f"Company research brief, {version} version."]
    lines += ["", CHECKED]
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
            said, excerpt = escaped(row.text), escaped(row.excerpt)
            lines.append(f"- {label}{said}")
            lines.append(f'  > Quotation from source {number}: "{excerpt}"')
    lines += ["", "## Sources", ""]
    for number, source in enumerate(cited, 1):
        row = sources[source]
        lines.append(
            f"{number}. {escaped(row['title'])}, {_address(row['url'])}, "
            f"archived {escaped(row['archived_on'])}"
        )
    return "\n".join(lines) + "\n"
