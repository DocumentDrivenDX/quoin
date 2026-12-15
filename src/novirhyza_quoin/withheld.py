"""Find a withheld term in text that is about to leave the host.

Case, accents, punctuation and spaces are ignored, so "Acme-Corp" and "acmecorp" name "Acme
Corp". The text is read both as it stands and as a receiver might decode it: each layer of
percent-encoding, as UTF-8 and as Latin-1, and the ASCII (punycode) form of a host name. A term
in any one of those readings counts, because decoding can hide a term as well as show it.

Words are not told apart: a short term also matches inside a longer word. That refuses more than
it must. Other spellings, translations and look-alike letters are not recognised.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable, Sequence
from urllib.parse import unquote_plus

from .records import Refused, line

MAX_TERMS = 20
PUNYCODE = re.compile(r"xn--([a-z0-9-]+)", re.I)


def _unicode(label: re.Match[str]) -> str:
    try:
        return label[1].lower().encode().decode("punycode")
    except (ValueError, OverflowError):
        return label[0]


def _plain(text: str) -> str:
    folded = unicodedata.normalize("NFKD", text).casefold()
    return "".join(c for c in folded if c.isalnum())


def readings(text: str) -> set[str]:
    """Letters and digits of the text, as written and after each kind of decoding."""
    seen: set[str] = set()
    waiting = [text]
    while waiting:
        found = waiting.pop()
        if found in seen:
            continue
        seen.add(found)
        waiting += [
            unquote_plus(found),
            unquote_plus(found, encoding="latin-1"),
            PUNYCODE.sub(_unicode, found),
        ]
    return {plain for found in seen if (plain := _plain(found))}


def names(text: str, terms: Iterable[str]) -> bool:
    outgoing = readings(text)
    return any(
        term in reading
        for given in terms
        for term in readings(given)
        for reading in outgoing
    )


def parse_terms(value: object) -> tuple[str, ...]:
    """The terms a person gave, each with something in it that can be recognised."""
    if (
        not isinstance(value, Sequence)
        or isinstance(value, str)
        or len(value) > MAX_TERMS
    ):
        raise Refused("invalid", "invalid")
    terms = tuple(line(term) for term in value)
    if not all(readings(term) for term in terms):
        raise Refused("invalid", "invalid")
    return terms
