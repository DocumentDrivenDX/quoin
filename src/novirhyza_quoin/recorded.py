"""A fabricated public web: a research provider that answers from the pages below.

No company, site or figure here is real, and nothing leaves the machine.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass
from urllib.parse import parse_qsl, urlsplit

from batten.network.egress import RawResponse
from batten.network.egress.address import PUBLIC_ONLY

from .public_web import HOST

SITE = "example-industries.example"
WORD = re.compile(r"[a-z0-9]{3,}")


@dataclass(frozen=True)
class Recorded:
    url: str
    title: str
    text: str
    status: int = 200
    published: str = ""


PAGES = (
    Recorded(
        f"https://{SITE}/about",
        "About Example Industries: business model",
        "Example Industries makes steel shelving for small warehouses. It sells through "
        "forty regional dealers and earns a third of its revenue from repair contracts.",
    ),
    Recorded(
        f"https://{SITE}/annual-report",
        "Example Industries annual report: financials",
        "Revenue was 48 million in the last year, up from 44 million. The company has no "
        "long-term debt.",
    ),
    Recorded(
        "https://daily-ledger.example/new-chief",
        "Example Industries names a new chief: leadership",
        "The board named a new chief executive in March. The founder stays on as chair.",
    ),
    Recorded(
        "https://shelf-trade.example/suppliers",
        "Who sells shelving: competitors of Example Industries",
        "Two larger makers compete with Example Industries on price. Both buy steel from "
        "the same mill.",
    ),
    Recorded(
        "https://open-roles.example/example-industries",
        "Jobs at Example Industries: technology and hiring",
        "Example Industries is hiring two engineers to replace its order system. The "
        "advert names a cloud data warehouse.",
    ),
    Recorded(
        "https://closed-press.example/example-industries",
        "Example Industries interview (subscribers only)",
        "",
        402,
    ),
)
FILINGS = (
    Recorded(
        "https://public-filings.example/example-industries/yearly",
        "Example Industries yearly filing",
        "The company reports 210 employees and two warehouses, the second opened in June.",
    ),
)


FEEDS: dict[str, tuple[Recorded, ...]] = {
    "https://shelf-trade.example/news.xml": (
        Recorded(
            "https://shelf-trade.example/new-depot",
            "Example Industries opens a third warehouse",
            "Example Industries opened a third warehouse this week. It holds steel shelving "
            "for the northern dealers.",
            published="2026-12-14",
        ),
        Recorded(
            "https://shelf-trade.example/paint-prices",
            "Paint prices settle",
            "Paint prices were flat this month after a year of rises.",
            published="2026-12-11",
        ),
    ),
}


def _words(text: str) -> set[str]:
    return set(WORD.findall(text.lower()))


class RecordedWeb:
    """`batten.network.egress.Transport`, which keeps what it was sent. It reaches no network,
    so it says it applies the public-address policy that batten's Databricks host demands."""

    address_policy = PUBLIC_ONLY

    def __init__(self) -> None:
        self.sent: list[tuple[str, str]] = []  # host and target
        self.headers: list[Mapping[str, str]] = []
        self.feeds = dict(FEEDS)

    async def send(
        self,
        *,
        host: str,
        method: str,
        target: str,
        headers: Mapping[str, str],
        body: bytes | None,
        timeout_ms: int,
        max_bytes: int,
    ) -> RawResponse:
        self.sent.append((host, target))
        self.headers.append(headers)
        parts = urlsplit(target)
        query = dict(parse_qsl(parts.query))
        if host != HOST or method != "GET":
            return RawResponse(404, {}, b"")
        match parts.path:
            case "/v1/search":
                return self._matching(PAGES, query["q"])
            case "/v1/filings":
                return self._matching(FILINGS, query["q"])
            case "/v1/site-map":
                inside = f"https://{query['site']}/"
                return _listed([p for p in PAGES if p.url.startswith(inside)])
            case "/v1/items":
                return self._items(query["url"])
            case _:
                return self._page(query["url"])

    def _matching(self, pages: tuple[Recorded, ...], query: str) -> RawResponse:
        wanted = _words(query)
        found = [(len(wanted & _words(page.title)), page) for page in pages]
        found = [(score, page) for score, page in found if score]
        found.sort(key=lambda item: -item[0])
        return _listed([page for _score, page in found])

    def _items(self, url: str) -> RawResponse:
        found = self.feeds.get(url) or tuple(p for p in PAGES if p.url == url)
        if not found or any(entry.status != 200 for entry in found):
            return RawResponse(404, {}, b"")
        return _json(
            {
                "items": [
                    {
                        "url": entry.url,
                        "title": entry.title,
                        "text": entry.text,
                        "published": entry.published,
                    }
                    for entry in found
                ]
            }
        )

    def _page(self, url: str) -> RawResponse:
        for page in (*PAGES, *FILINGS):
            if page.url == url:
                return _json({"title": page.title, "text": page.text}, page.status)
        return RawResponse(404, {}, b"")


def _listed(pages: list[Recorded]) -> RawResponse:
    items = [
        {"title": p.title, "url": p.url, "snippet": p.text.split(". ")[0]}
        for p in pages
    ]
    return _json({"results": items})


def _json(value: object, status: int = 200) -> RawResponse:
    return RawResponse(status, {}, json.dumps(value).encode())
