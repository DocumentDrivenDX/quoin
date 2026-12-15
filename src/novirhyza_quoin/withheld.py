"""Find a withheld term in text that is about to leave the host.

Case, accents, punctuation, spaces, percent-encoding and the ASCII form of a host name are
ignored, so "Acme-Corp", "acmecorp" and "acme%20corp" all name "Acme Corp". Words are not told apart: a short term
also matches inside a longer word. That refuses more than it must, and never less.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Iterable
from urllib.parse import unquote_plus

PUNYCODE = re.compile(r"xn--([a-z0-9-]+)", re.I)


def _unicode(label: re.Match[str]) -> str:
    try:
        return label[1].encode().decode("punycode")
    except UnicodeError:
        return label[0]


def comparable(text: str) -> str:
    while (decoded := unquote_plus(text)) != text:
        text = decoded
    text = PUNYCODE.sub(_unicode, text)
    folded = unicodedata.normalize("NFKD", text).casefold()
    return "".join(c for c in folded if c.isalnum())


def names(text: str, terms: Iterable[str]) -> bool:
    outgoing = comparable(text)
    return any(comparable(term) in outgoing for term in terms)
