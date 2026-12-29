"""Write the App's `app.yaml` from the committed template, refusing to finish when anything is missing.

    python3 scripts/prepare_app_yaml.py deploy/app.yaml "$SRC/app.yaml" \
        --origin https://<the App's address> --digest <the preparation's SHA-256> \
        --endpoint projects/<name>/branches/production/endpoints/primary

Every setting of the template marked "fill in" is replaced, and the output holds none: a missing value stops
the script. The release's authors are not here: since batten 0.1.0a7 they are written into the environment
document by batten's preparation (`--authors user:<address>[,...]`, or deliberately `--no-authors`), and an App
or job that finds `BATTEN_MANIFEST_AUTHORS` set refuses to start. See the runbook, step 2.
Use `deploy/shared/app.yaml` as the template on the shared person role (it has no `--endpoint`)."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping
from pathlib import Path

PLACEHOLDER = re.compile(r'(\{name: (\w+), value: ")fill in[^"]*("\})')
NAMES = {
    "BATTEN_APP_ORIGIN": "origin",
    "BATTEN_ENVIRONMENT_SHA256": "digest",
    "ENDPOINT_NAME": "endpoint",
}
SHA256 = re.compile(r"[0-9a-f]{64}")


def values(args: argparse.Namespace) -> dict[str, str | None]:
    found = {name: getattr(args, key) for name, key in NAMES.items()}
    if args.digest is not None and not SHA256.fullmatch(args.digest):
        raise ValueError("--digest is not a SHA-256")
    return found


def prepare(template: str, given: Mapping[str, str | None]) -> str:
    """The template with every placeholder replaced, or ValueError naming what is missing."""

    def fill(match: re.Match[str]) -> str:
        name = match.group(2)
        value = given.get(name)
        if not value:
            raise ValueError(f"{name} needs a value: give it on the command line")
        if '"' in value or "\n" in value:
            raise ValueError(
                f"{name}: the value holds a character the file cannot hold"
            )
        return match.group(1) + value + match.group(3)

    out = PLACEHOLDER.sub(fill, template)
    if re.search(r'value: "fill in', out):
        raise ValueError("a setting marked fill in is left")
    return out


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("template", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--origin")
    parser.add_argument("--digest")
    parser.add_argument("--endpoint")
    args = parser.parse_args()
    try:
        text = prepare(args.template.read_text(), values(args))
    except (ValueError, OSError) as error:
        sys.exit(f"app.yaml not written: {error}")
    args.output.write_text(text)
    print(f"wrote {args.output}")


if __name__ == "__main__":
    main()
