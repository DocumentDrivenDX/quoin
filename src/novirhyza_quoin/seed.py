"""Fabricated people, engagements and documents for the local prototype.

Every document holds a marker string that no audit record, refusal or page may show.
"""

from __future__ import annotations

from dataclasses import dataclass

from .policy import Entitlement

PEOPLE = {
    "lead": "Engagement lead",
    "analyst": "Analyst",
    "reviewer": "Reviewer",
    "guest": "Guest",
}
# Who may change access at all. Each engagement also wants a `manage` row for them.
ADMINISTRATORS = ("lead",)
GROUPS = {
    "harbor_team": ["lead", "analyst", "reviewer"],
    "meadow_team": ["lead", "analyst"],
}
ENGAGEMENTS = {
    "eng-harbor": "Harbor warehouse review",
    "eng-meadow": "Meadow store survey",
}


@dataclass(frozen=True)
class Document:
    id: str
    engagement: str
    title: str
    body: str

    @property
    def marker(self) -> str:
        return f"MARKER-{self.id}"


def _document(ident: str, engagement: str, title: str, body: str) -> Document:
    return Document(ident, engagement, title, f"{body} MARKER-{ident}")


DOCUMENTS = (
    _document(
        "doc-harbor-plan",
        "eng-harbor",
        "Review plan",
        "The review covers three warehouses and ends in week twelve.",
    ),
    _document(
        "doc-harbor-costs",
        "eng-harbor",
        "Cost summary",
        "Storage costs rose by nine percent, mostly from overtime.",
    ),
    _document(
        "doc-meadow-notes",
        "eng-meadow",
        "Survey notes",
        "Forty shoppers were asked about opening hours.",
    ),
)

ENTITLEMENTS = (
    Entitlement(
        "ent-harbor-team",
        "group",
        "harbor_team",
        "read",
        "engagement",
        "eng-harbor",
        "allow",
    ),
    Entitlement(
        "ent-meadow-team",
        "group",
        "meadow_team",
        "read",
        "engagement",
        "eng-meadow",
        "allow",
    ),
    # The lead may change who reads each engagement (`access.py`). No team may.
    Entitlement(
        "ent-harbor-manager",
        "person",
        "lead",
        "manage",
        "engagement",
        "eng-harbor",
        "allow",
    ),
    Entitlement(
        "ent-meadow-manager",
        "person",
        "lead",
        "manage",
        "engagement",
        "eng-meadow",
        "allow",
    ),
    # The analyst is on the meadow team but excluded from the whole engagement.
    Entitlement(
        "ent-meadow-exclusion",
        "person",
        "analyst",
        "*",
        "engagement",
        "eng-meadow",
        "deny",
    ),
    # The reviewer reads the harbor engagement except one document.
    Entitlement(
        "ent-costs-exclusion",
        "person",
        "reviewer",
        "read",
        "document",
        "doc-harbor-costs",
        "deny",
    ),
)

# A seed installs before any person has an identity of record, so it holds the group rows only.
# The person rows are written once the host is open (`grants.py`).
GROUP_ENTITLEMENTS = tuple(row for row in ENTITLEMENTS if row.subject_kind == "group")
PERSON_ENTITLEMENTS = tuple(row for row in ENTITLEMENTS if row.subject_kind == "person")
