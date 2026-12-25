"""A Databricks start needs the release's authors, or the plain statement that it has none.

Batten records `BATTEN_MANIFEST_AUTHORS` as the authors of a revision when the host first submits the
revision's permission requests, for good, and then refuses those people as approvers. It records whatever the
variable holds: the template's marked placeholder, or a bare address, would become one author who matches
nobody, and the stop on self-approval would be off without a word. So the App's start and the job entry call
`check` before anything is submitted. The local host and development runs do not call it.

`scripts/prepare_app_yaml.py` writes either the authors into `app.yaml` or, with `--no-authors`, the statement
`"release_has_no_authors": true` into `quoin-settings.json` of the deployment folder. That file is the one place
for the statement: the App reads it from `deployment/`, and a job reads it from the deployment folder it is given
(batten hands a job only its own setting names, so the statement cannot travel as a variable; the authors
themselves reach a job as `job-definitions --setting BATTEN_MANIFEST_AUTHORS=...`)."""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

AUTHORS = "BATTEN_MANIFEST_AUTHORS"
SETTINGS = "quoin-settings.json"
NO_AUTHORS = "release_has_no_authors"
HOW = (
    "Write app.yaml with scripts/prepare_app_yaml.py: --author user:<workspace user name> for each author, "
    "or, deliberately, --no-authors --settings <the deployment folder>/quoin-settings.json."
)
LONGEST = 128  # batten's `principal_problem` (338) refuses a longer one
ENTRY = re.compile(r"user:[^\s<>,\x00-\x1f\x7f]+")
TEMPLATE_WORDS = ("fill in", "of each author")


def read_settings(deployment: Path) -> dict[str, Any]:
    """`quoin-settings.json` of the deployment folder; an absent file is empty, an unreadable one is refused."""
    path = deployment / SETTINGS
    try:
        found = json.loads(path.read_text())
    except FileNotFoundError:
        return {}
    except (OSError, ValueError) as error:
        raise ValueError(f"{path} cannot be read as JSON: {error}") from None
    if not isinstance(found, dict):
        raise ValueError(f"{path} is not an object")
    return found


def check(environ: Mapping[str, str], settings: Mapping[str, Any]) -> list[str]:
    """The authors to be recorded (empty for a release that states it has none), or ValueError.

    `environ` gives `BATTEN_MANIFEST_AUTHORS`; `settings` is `quoin-settings.json`."""
    given = environ.get(AUTHORS, "")
    stated = settings.get(NO_AUTHORS)
    if stated is not None and stated is not True:
        raise ValueError(f"{SETTINGS}: {NO_AUTHORS} must be true when present. {HOW}")
    if stated and given.strip():
        raise ValueError(
            f"{AUTHORS} holds authors and {SETTINGS} says {NO_AUTHORS}: give one or the other. {HOW}"
        )
    if stated:
        return []
    if not given.strip():
        raise ValueError(
            f"{AUTHORS} is missing or empty, and {SETTINGS} does not say {NO_AUTHORS}. {HOW}"
        )
    entries = given.split(",")
    for entry in entries:
        if (
            len(entry) > LONGEST
            or not ENTRY.fullmatch(entry)
            or any(w in entry for w in TEMPLATE_WORDS)
        ):
            raise ValueError(
                f"{AUTHORS} holds an entry that is not `user:<workspace user name>` "
                f"(no space or control character, `<`, `>` or comma, at most 128 characters): {entry!r}. {HOW}"
            )
    return entries
