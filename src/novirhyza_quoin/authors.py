"""A Databricks start needs the release's authors, or the plain statement that it has none.

Batten records `BATTEN_MANIFEST_AUTHORS` as the authors of a revision when the host first submits the
revision's permission requests, for good, and then refuses those people as approvers. It records whatever the
variable holds: the template's marked placeholder, or a bare address, would become one author who matches
nobody, and the stop on self-approval would be off without a word. So the App's start and the job entry call
`check` before anything is submitted. The local host and development runs do not call it.

`scripts/prepare_app_yaml.py` writes either the authors or, with `--no-authors`, `QUOIN_NO_AUTHORS`."""

from __future__ import annotations

import re
from collections.abc import Mapping

AUTHORS = "BATTEN_MANIFEST_AUTHORS"
NO_AUTHORS = "QUOIN_NO_AUTHORS"
NO_AUTHORS_STATEMENT = "release-has-no-authors"
HOW = (
    "Write app.yaml with scripts/prepare_app_yaml.py: --author user:<workspace user name> for each author, "
    "or, deliberately, --no-authors."
)
ENTRY = re.compile(r"user:[^\s<>,]+")
TEMPLATE_WORDS = ("fill in", "of each author")


def check(environ: Mapping[str, str]) -> list[str]:
    """The authors to be recorded (empty for a release that states it has none), or ValueError."""
    given = environ.get(AUTHORS, "")
    stated = environ.get(NO_AUTHORS)
    if stated is not None and stated != NO_AUTHORS_STATEMENT:
        raise ValueError(f"{NO_AUTHORS} must be `{NO_AUTHORS_STATEMENT}`. {HOW}")
    if stated is not None and given.strip():
        raise ValueError(
            f"{AUTHORS} holds authors and {NO_AUTHORS} says there are none: give one or the other. {HOW}"
        )
    if stated is not None:
        return []
    if not given.strip():
        raise ValueError(
            f"{AUTHORS} is missing or empty, and {NO_AUTHORS} is not set. {HOW}"
        )
    entries = given.split(",")
    for entry in entries:
        if not ENTRY.fullmatch(entry) or any(w in entry for w in TEMPLATE_WORDS):
            raise ValueError(
                f"{AUTHORS} holds an entry that is not `user:<workspace user name>` "
                f"(no space, `<`, `>` or comma): {entry!r}. {HOW}"
            )
    return entries
