"""Public sources over batten's network egress, through one research provider.

Batten sends a request only to a host an operator approved by name, so Quoin never calls a
page's own host: the provider searches, lists and reads pages. Calls carry no person's
credential. No provider is chosen yet (FEAT-013, open question); the prototype binds
`recorded.RecordedWeb`, which answers from fabricated pages.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast
from urllib.parse import urlsplit

from batten.capabilities import Context, EgressBinding
from batten.network.egress import Caps, EgressError, Transport, connection

from .brief import shortened
from .records import Refused

CONNECTION = "public-web"
PLACEHOLDER_HOST = "public-web.example"  # a name for tests; it is no provider's address
HOST = PLACEHOLDER_HOST  # the provider's host: set it where the provider is bound
TIMEOUT_MS = 10_000  # one call to the provider
RESPONSE_BYTES = 1_048_576  # of one answer, which holds a page of MAX_PAGE characters


def settings() -> list[dict[str, object]]:
    """The connection a release declares, for the provider host as it is now."""
    return [
        {
            "id": CONNECTION,
            "host": HOST,
            "methods": ["GET"],
            "limits": {"timeout_ms": TIMEOUT_MS, "response_bytes": RESPONSE_BYTES},
        }
    ]


MAX_RESULTS = 10
MAX_ITEMS = 20  # of one source that are read at a time
MAX_PAGE = 20_000  # characters of a page that are archived
SITE = re.compile(r"([a-z0-9]([a-z0-9-]{0,61}[a-z0-9])?\.)+[a-z]{2,63}")


def binding(transport: Transport) -> EgressBinding:
    caps = Caps(TIMEOUT_MS, RESPONSE_BYTES, approved_hosts=frozenset({HOST}))
    return EgressBinding(transport, caps)


def site(value: object) -> str:
    """A public host name, such as `example-industries.example`."""
    if (
        not isinstance(value, str)
        or len(value) > 253
        or SITE.fullmatch(value.lower()) is None
    ):
        raise Refused("invalid", "invalid")
    return value.lower()


def page_url(value: object) -> str:
    """An `https` address on a public host name, with no credentials, port or fragment."""
    if not isinstance(value, str) or len(value) > 500 or not value.isascii():
        raise Refused("invalid", "invalid")
    parts = urlsplit(value)
    if parts.scheme != "https" or parts.fragment or not value.isprintable():
        raise Refused("invalid", "invalid")
    return (
        f"https://{site(parts.netloc)}" + value[len("https://") + len(parts.netloc) :]
    )


async def search(context: Context, query: str) -> list[dict[str, str]]:
    return _results(await _get(context, "/v1/search", q=query))


async def filings(context: Context, query: str) -> list[dict[str, str]]:
    return _results(await _get(context, "/v1/filings", q=query))


async def site_map(context: Context, website: str) -> list[dict[str, str]]:
    return _results(await _get(context, "/v1/site-map", site=website))


async def page(context: Context, url: str) -> tuple[str, str]:
    """The page's title and text. A page that cannot be read is not archived."""
    found = await _get(context, "/v1/page", url=url)
    text = _words(found, "text", MAX_PAGE)
    if not text.strip():
        raise Refused("not_found", "page_not_readable")
    title = " ".join(
        _words(found, "title", 200).split()
    )  # one line, as a brief lists it
    return title or url, text


@dataclass(frozen=True)
class Shown:
    items: list[dict[str, str]]
    more: bool  # the source shows more than were read


async def items(context: Context, url: str) -> Shown:
    """What a source shows now: the entries of a feed, or one entry for a plain page."""
    found = (await _get(context, "/v1/items", url=url)).get("items")
    if not isinstance(found, list):
        raise Refused("unavailable", "provider_unavailable")
    entries = [
        {
            "url": _entry_url(item, url),
            "title": " ".join(_words(item, "title", 200).split()),
            "text": _words(item, "text", MAX_PAGE),
            "published": _text(item, "published", 10),
        }
        for item in found[:MAX_ITEMS]
    ]
    return Shown(entries, len(found) > MAX_ITEMS)


def _entry_url(item: object, source: str) -> str:
    """The entry's own address, or its source's when it has none that is safe to show."""
    try:
        return page_url(_text(item, "url", 500))
    except Refused:
        return source


async def _get(context: Context, path: str, **query: str) -> Mapping[str, object]:
    try:
        response = await connection(context, CONNECTION).request(
            "GET", path, query=query
        )
    except EgressError:
        raise Refused("unavailable", "provider_unavailable") from None
    if response.status in {402, 403, 404, 410, 451}:  # gone, blocked or paywalled
        raise Refused("not_found", "page_not_readable")
    try:
        found = json.loads(response.body) if response.status == 200 else None
    except ValueError:
        found = None
    if not isinstance(found, dict):
        raise Refused("unavailable", "provider_unavailable")
    return cast("dict[str, object]", found)


def _text(item: object, name: str, limit: int) -> str:
    return _given(item, name)[:limit]


def _words(item: object, name: str, limit: int) -> str:
    """Text that may be quoted: where it is too long, no part of a word or number ends it."""
    return shortened(_given(item, name), limit)


def _given(item: object, name: str) -> str:
    value = item.get(name) if isinstance(item, Mapping) else None
    # PostgreSQL text cannot hold a zero character.
    return value.replace("\0", "") if isinstance(value, str) else ""


def _results(found: Mapping[str, object]) -> list[dict[str, str]]:
    items = found.get("results")
    if not isinstance(items, list):
        raise Refused("unavailable", "provider_unavailable")
    return [
        {
            "title": _words(item, "title", 200),
            "url": _text(item, "url", 500),
            "snippet": _words(item, "snippet", 300),
        }
        for item in items[:MAX_RESULTS]
    ]
