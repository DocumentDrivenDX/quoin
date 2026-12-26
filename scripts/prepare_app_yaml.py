"""Write the App's `app.yaml` from the committed template, refusing to finish when anything is missing.

    python3 scripts/prepare_app_yaml.py deploy/app.yaml "$SRC/app.yaml" \
        --origin https://<the App's address> --digest <the preparation's SHA-256> \
        --endpoint projects/<name>/branches/production/endpoints/primary \
        --author user:<workspace user name> [--author ...]        # or --no-authors --settings "$SRC/deployment/quoin-settings.json"

Every setting of the template marked "fill in" is replaced, and the output holds none: a missing value stops
the script. The authors are required, because batten records them when the App first starts and they then stop
those people from approving the release's requests. An empty list is possible only with `--no-authors`, which
says that the stop is off for this release. Each author is `user:` plus the workspace user name exactly as the
workspace reports it for that person: batten up to `0f4595d0` compares with letter case kept (from its 338 without case), so the exact
spelling is right for both, and Quoin does not change it.
Use `deploy/shared/app.yaml` as the template on the shared person role (it has no `--endpoint`)."""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

PLACEHOLDER = re.compile(r'(\{name: (\w+), value: ")fill in[^"]*("\})')
AUTHORS_LINE = re.compile(
    r"^  - \{name: BATTEN_MANIFEST_AUTHORS, value: [^\n]*\}\n", re.M
)
NAMES = {
    "BATTEN_APP_ORIGIN": "origin",
    "BATTEN_ENVIRONMENT_SHA256": "digest",
    "ENDPOINT_NAME": "endpoint",
}
AUTHORS = "BATTEN_MANIFEST_AUTHORS"
NO_AUTHORS = "release_has_no_authors"  # the key in quoin-settings.json, see novirhyza_quoin.authors
SHA256 = re.compile(r"[0-9a-f]{64}")


def author(entry: str) -> str:
    name = entry.removeprefix("user:")
    if (
        name == entry
        or not name
        or len(entry) > 128
        or re.search(r"[\s,<>\x00-\x1f\x7f]", entry)
    ):
        raise ValueError(
            f"{entry!r}: an author is `user:` and the workspace user name, with no space, control character or comma, at most 128 characters"
        )
    return entry


def values(args: argparse.Namespace) -> dict[str, str]:
    found = {name: getattr(args, key) for name, key in NAMES.items()}
    if bool(args.author) == args.no_authors:
        raise ValueError(
            "give the authors (--author, once for each) or, deliberately, --no-authors"
        )
    found[AUTHORS] = ",".join(author(entry) for entry in args.author)
    if args.digest is not None and not SHA256.fullmatch(args.digest):
        raise ValueError("--digest is not a SHA-256")
    return found


def prepare(template: str, given: dict[str, str | None]) -> str:
    """The template with every placeholder replaced, or ValueError naming what is missing."""

    def fill(match: re.Match[str]) -> str:
        name = match.group(2)
        if name == AUTHORS:
            return match.group(1) + (given[AUTHORS] or "") + match.group(3)
        value = given.get(name)
        if not value:
            raise ValueError(f"{name} needs a value: give it on the command line")
        if '"' in value or "\n" in value:
            raise ValueError(
                f"{name}: the value holds a character the file cannot hold"
            )
        return match.group(1) + value + match.group(3)

    if AUTHORS not in template:
        raise ValueError(f"the template has no {AUTHORS} setting")
    if not given[AUTHORS]:  # --no-authors: no batten variable at all
        template = AUTHORS_LINE.sub("", template)
        if AUTHORS in template:
            raise ValueError(f"the {AUTHORS} setting is not on a line of its own")
    out = PLACEHOLDER.sub(fill, template)
    if re.search(r'value: "fill in', out):
        raise ValueError("a setting marked fill in is left")
    return out


def write_statement(path: Path, stated: bool) -> None:
    """Put `release_has_no_authors: true` into quoin-settings.json (other keys kept), or take it out."""
    found = json.loads(path.read_text()) if path.exists() else {}
    if not isinstance(found, dict):
        raise ValueError(f"{path} is not a JSON object")
    if stated:
        found[NO_AUTHORS] = True
    else:
        found.pop(NO_AUTHORS, None)
    path.write_text(json.dumps(found, indent=2) + "\n")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("template", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--origin")
    parser.add_argument("--digest")
    parser.add_argument("--endpoint")
    parser.add_argument("--author", action="append", default=[])
    parser.add_argument("--no-authors", action="store_true")
    parser.add_argument(
        "--settings",
        type=Path,
        help="quoin-settings.json of the deployment folder: required with --no-authors, which writes the "
        "statement there; with --author the statement is taken out of it",
    )
    args = parser.parse_args()
    try:
        given = values(args)
        if args.no_authors and args.settings is None:
            raise ValueError(
                "--no-authors states in quoin-settings.json that the release has no authors: give --settings <file>"
            )
        if not args.no_authors and not given[AUTHORS]:
            raise ValueError("no authors given")
        text = prepare(args.template.read_text(), given)
        if args.settings is not None:
            write_statement(args.settings, args.no_authors)
    except (ValueError, OSError) as error:
        sys.exit(f"app.yaml not written: {error}")
    args.output.write_text(text)
    print(f"wrote {args.output}")
    if args.no_authors:
        print(
            "WARNING: no authors. Nobody is stopped from approving this release's requests, and the list "
            "cannot be changed for this revision afterwards."
        )


if __name__ == "__main__":
    main()
