"""Check the HELIX design records: frontmatter, unique ids, resolvable links, traceability from
every feature spec to a praxis capability or an owner requirement, and public-safety patterns.

Standard library only. Run from the repository root: ``python3 scripts/check_docs.py``.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HELIX = ROOT / "docs" / "helix"
LINK = re.compile(r"\[[^\]]*\]\(([^)\s]+)\)")
FENCE = re.compile(r"```.*?```", re.S)
FRONT = re.compile(r"\A---\n(.*?)\n---\n", re.S)
NAMED = {"FEAT": "01-frame/features", "ADR": "02-design/adr", "SD": "02-design/solution-designs"}
ACTIVITIES = {"discover", "frame", "design", "test", "build", "deploy", "iterate"}
INVENTORY = "quoin.inventory.praxis"
PARITY = "SD-001"
REGISTRY = "quoin.feature-registry"
PRD = "quoin.prd"

# Generic patterns that must never appear in a published file.
UNSAFE = {
    "local path": re.compile(r"/Users/[A-Za-z]"),
    "internal git host": re.compile(r"\b[\w-]+\.ghe\.com\b"),
    "workspace host": re.compile(r"\b[\w-]+\.(cloud\.databricks\.com|azuredatabricks\.net)\b"),
    "email address": re.compile(r"\b[\w.+-]+@(?!example\.)[\w.-]+\.[A-Za-z]{2,}\b"),
    "access token": re.compile(r"\b(dapi[0-9a-f]{32}|gh[pousr]_[A-Za-z0-9]{36}|sk-[A-Za-z0-9]{20,})\b"),
    "private key": re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
}


def tracked() -> list[Path]:
    out = subprocess.run(
        ["git", "ls-files", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT, check=True, capture_output=True, text=True,
    ).stdout.split()
    return [ROOT / name for name in out]


def frontmatter(text: str) -> dict[str, object] | None:
    """Parse the small YAML subset the records use: ddx.id/type/activity/authoring.home/links."""
    match = FRONT.match(text)
    if match is None:
        return None
    meta: dict[str, object] = {"links": []}
    section = None
    link: dict[str, str] | None = None
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if not stripped or stripped.startswith("#"):
            continue
        indent = len(line) - len(line.lstrip())
        if indent == 0:
            section = None
            continue
        if indent == 2 and stripped.endswith(":"):
            section = stripped[:-1]
            continue
        if indent == 2:
            section = None
            key, _, value = stripped.partition(":")
            meta[key] = value.strip().strip("'\"")
        elif section == "authoring" and stripped.startswith("home:"):
            meta["home"] = stripped.partition(":")[2].strip()
        elif section == "links":
            if stripped.startswith("- "):
                link = {}
                meta["links"].append(link)  # type: ignore[union-attr]
                stripped = stripped[2:]
            if link is not None and ":" in stripped:
                key, _, value = stripped.partition(":")
                link[key.strip()] = value.strip().strip("'\"")
    return meta


def main() -> int:
    problems: list[str] = []
    files = [p for p in tracked() if p.is_file()]
    records: dict[str, tuple[Path, dict[str, object], str]] = {}

    for path in files:
        rel = path.relative_to(ROOT)
        text = path.read_text(errors="replace")
        for name, pattern in UNSAFE.items():
            if rel.as_posix() == "scripts/check_docs.py":
                break
            for hit in pattern.finditer(text):
                problems.append(f"{rel}: {name}: {hit.group(0)!r}")
        if path.suffix != ".md":
            continue
        body = FENCE.sub("", text)
        for target in LINK.findall(body):
            local = target.split("#")[0]
            if re.match(r"(https?:|mailto:)", target) or not local:
                continue
            if not (path.parent / local).exists():
                problems.append(f"{rel}: broken link {target}")
        if HELIX not in path.parents or path.name == "README.md":
            continue
        meta = frontmatter(text)
        if meta is None:
            problems.append(f"{rel}: no ddx frontmatter")
            continue
        ident = str(meta.get("id", ""))
        for key in ("id", "type", "activity", "home"):
            if not meta.get(key):
                problems.append(f"{rel}: frontmatter lacks ddx {key}")
        if meta.get("activity") and meta["activity"] not in ACTIVITIES:
            problems.append(f"{rel}: unknown activity {meta['activity']}")
        if "**Status**" not in text:
            problems.append(f"{rel}: no **Status** line")
        prefix = ident.split("-")[0]
        if prefix in NAMED:
            if not re.fullmatch(rf"{prefix}-\d{{3}}", ident):
                problems.append(f"{rel}: id {ident} is not {prefix}-NNN")
            if not path.name.startswith(ident + "-"):
                problems.append(f"{rel}: file name does not start with its id {ident}")
            if rel.parent.as_posix() != f"docs/helix/{NAMED[prefix]}":
                problems.append(f"{rel}: {prefix} records belong in docs/helix/{NAMED[prefix]}")
        if ident in records:
            problems.append(f"{ident} is used by {records[ident][0].relative_to(ROOT)} and {rel}")
        records[ident] = (path, meta, text)

    for ident, (path, meta, _) in records.items():
        for link in meta["links"]:  # type: ignore[union-attr]
            target = link.get("id")
            if target not in records:
                problems.append(f"{path.relative_to(ROOT)}: link to unknown id {target}")
            if link.get("kind") not in {"informed_by", "informs", "addresses", "evaluates", "supported_by", "contradicts", "answers"}:
                problems.append(f"{path.relative_to(ROOT)}: link {target} has kind {link.get('kind')}")

    def ids_in(ident: str, pattern: str) -> set[str]:
        if ident not in records:
            problems.append(f"missing record {ident}")
            return set()
        return set(re.findall(pattern, records[ident][2]))

    caps = ids_in(INVENTORY, r"\bCAP-\d{3}\b")
    owners = ids_in(PRD, r"\bOR-\d+\b")
    parity = records.get(PARITY, (None, None, ""))[2]
    registry = records.get(REGISTRY, (None, None, ""))[2]
    if not caps:
        problems.append(f"{INVENTORY} defines no CAP ids")
    for ident, (path, _, text) in sorted(records.items()):
        rel = path.relative_to(ROOT)
        for cap in set(re.findall(r"\bCAP-\d{3}\b", text)) - caps:
            problems.append(f"{rel}: cites {cap}, which the praxis inventory does not define")
        for owner in set(re.findall(r"\bOR-\d+\b", text)) - owners:
            problems.append(f"{rel}: cites {owner}, which the PRD does not define")
        if not ident.startswith("FEAT-"):
            continue
        if not re.search(r"\b(CAP-\d{3}|OR-\d+)\b", text):
            problems.append(f"{rel}: traces to no praxis capability (CAP-*) or owner requirement (OR-*)")
        if ident not in parity:
            problems.append(f"{rel}: {ident} is missing from the parity matrix {PARITY}")
        if ident not in registry:
            problems.append(f"{rel}: {ident} is missing from the feature registry")
    for cap in sorted(caps):
        if cap not in parity:
            problems.append(f"{cap} is missing from the parity matrix {PARITY}")

    for problem in problems:
        print(problem)
    counts: dict[str, int] = {}
    for ident in records:
        key = ident.split("-")[0] if "-" in ident and ident[0].isupper() else "other"
        counts[key] = counts.get(key, 0) + 1
    summary = ", ".join(f"{k} {v}" for k, v in sorted(counts.items()))
    print(f"{len(records)} records ({summary}); {len(caps)} CAP ids; {len(problems)} problems")
    return 1 if problems else 0


if __name__ == "__main__":
    sys.exit(main())
