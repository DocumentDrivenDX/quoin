"""What batten's Databricks preparation reads, written from the same declarations the local host uses.

    python -m novirhyza_quoin.release OUT --people people.json [--workflows engagement-qa ...] \
        [--page DIST] [--notify FILE]

It writes `quoin.bab` (the model and who may call what), `capabilities.json` and, when a chosen
workflow runs on a schedule, `jobs.json`. With `--page` it also copies the built page, set to offer
those workflows and to show who the workspace signed in. The packaging is the same for one workflow or all three.
Nothing here is an operator's secret or a workspace's name, but the model then names the people
of `people.json`, so it stays out of the repository.

The bundle names Quoin's own operations in the form batten PR 130 reads, and what each is about in
the form of PR 132. Neither is merged yet.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import zipfile
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field, replace
from pathlib import Path

from batten.contracts import Operation

from . import alerts, collect, operations, public_web, research, search, watch
from .app import ID
from .collect import CollectHooks
from .model import NATIVE_PEOPLE, PATH, entitlement_rows
from .policy import Entitlement
from .research import WebHooks
from .research_agent import AGENT as RESEARCH
from .seed import ENTITLEMENTS, GROUPS
from .watch import WatchHooks
from .watch_agent import AGENT as TOPIC_WATCH
from .workflows import AGENT as ENGAGEMENT_QA
from .workflows import MODEL_SETTINGS, SCREENING

MEMBER = (
    "member"  # the role of every person; the row rules decide which records they see
)
# The role of the identity that scheduled runs have. The manifest marks their operations as jobs,
# and batten still wants that identity to hold one of their roles.
RUNNERS = "watch_runner"
MODEL_FILE = "application.umf.json"
# The page's own setting for the local host, where a person is chosen from a list.
LOCAL_PAGE = (
    'data-sign-in="local" data-workflows="engagement-qa company-research topic-watch"'
)
STORES = ("audit", "permissions", "model")


@dataclass(frozen=True)
class Workflow:
    """One workflow's share of the release. Settings two workflows share are written once."""

    agent: Mapping[str, object]
    operations: tuple[Operation, ...]
    hooks: tuple[str, ...]
    settings: Mapping[str, object]
    stores: tuple[str, ...] = ()
    scheduled: tuple[Operation, ...] = ()
    jobs: Mapping[str, object] = field(default_factory=dict)


WEB = {"connections": public_web.SETTINGS}
WORKFLOWS = {
    str(part.agent["id"]): part
    for part in (
        Workflow(
            ENGAGEMENT_QA,
            operations.OPERATIONS,
            tuple(search.HOOKS),
            {"vector_search": search.SETTINGS},
            ("vector",),
        ),
        Workflow(RESEARCH, research.OPERATIONS, tuple(WebHooks().hooks()), WEB),
        Workflow(
            TOPIC_WATCH,
            watch.OPERATIONS,
            (*WatchHooks().hooks(), *CollectHooks().hooks()),
            {
                **WEB,
                "channels": alerts.SETTINGS,
                "batch_tables": collect.BATCH_TABLES,
            },
            ("notify",),
            collect.OPERATIONS,
            {"jobs": collect.JOBS, "schedules": collect.SCHEDULES},
        ),
    )
}


def _declared(
    found: Iterable[Operation], role: str, *, job: bool = False
) -> list[dict[str, object]]:
    return [
        {
            "id": operation.id,
            "mutation": operation.mutation,
            "roles": [role],
            **(
                {"attributes": dict(operation.attributes)}
                if operation.attributes
                else {}
            ),
            **(
                {
                    "resource": {
                        "kind": operation.resource.kind,
                        "input": operation.resource.input,
                        "action": operation.resource.action,
                    }
                }
                if operation.resource
                else {}
            ),
            **({"job": True} if job else {}),
        }
        for operation in found
    ]


def manifest(parts: Iterable[Workflow], model: bytes) -> dict[str, object]:
    """An operation that no chosen workflow has is not in the release, so nobody can call it."""
    declared: list[dict[str, object]] = []
    for part in parts:
        declared += _declared(part.operations, MEMBER)
        declared += _declared(part.scheduled, RUNNERS, job=True)
    entitled = any("resource" in operation for operation in declared)
    return {
        "format": "batten.bundle/1",
        "application": {
            "id": json.loads(model)["id"],
            "sha256": hashlib.sha256(model).hexdigest(),
            "path": MODEL_FILE,
        },
        "operations": declared,
        # A release without engagement-qa has no operation to decide about.
        **({"entitlements": operations.ENTITLEMENTS} if entitled else {}),
    }


def for_people(model: bytes, people: Mapping[str, str]) -> bytes:
    """The model with its entitlement rows about `people`, who each stand in for the fabricated
    person whose database role they get. The seeded rows name nobody of a workspace, and a
    workspace has none of the seed's groups, so a group's row becomes one for each member."""
    standing: dict[str, list[str]] = {person: [] for person in NATIVE_PEOPLE}
    persona = {native: person for person, native in NATIVE_PEOPLE.items()}
    for principal, native in sorted(people.items()):
        if native not in persona or not principal.startswith("user:"):
            raise ValueError("people.json gives each user: one of the fabricated roles")
        standing[persona[native]].append(principal)
    rows = [
        replace(row, id=f"{row.id}-{n}", subject_kind="person", subject=principal)
        for row in ENTITLEMENTS
        for n, principal in enumerate(_subjects(row, standing), 1)
    ]
    document = json.loads(model)
    (module,) = document["modules"]
    (seed,) = module["extensions"]["umf.tables"]["seedSets"]
    others = [row for row in seed["rows"] if row["table"] != "entitlements"]
    seed["rows"] = [*others, *entitlement_rows(rows)]
    return (json.dumps(document, indent=1) + "\n").encode()


def _subjects(row: Entitlement, standing: Mapping[str, list[str]]) -> list[str]:
    named = [row.subject] if row.subject_kind == "person" else GROUPS[row.subject]
    return [principal for person in named for principal in standing[person]]


def capabilities(
    parts: Iterable[Workflow], notify: Mapping[str, object] | None
) -> dict[str, object]:
    """`notify` is the operator's mail channel. Only the topic watch sends mail, and needs it."""
    parts = tuple(parts)
    components = [*STORES, *(name for part in parts for name in part.stores)]
    if ("notify" in components) != (notify is not None):
        raise ValueError("a mail channel goes with topic-watch, and only with it")
    settings = {name: value for part in parts for name, value in part.settings.items()}
    return {
        "hooks": [hook for part in parts for hook in part.hooks],
        **settings,
        "model": _model(scheduled=any(part.scheduled for part in parts)),
        "agents": {"agents": [part.agent for part in parts]},
        "stores": {
            "schema": "batten_store",
            "components": components,
            "sharesApplicationData": True,
            "agent": {"schema": "batten_agent"},
            **({"notify": notify} if notify is not None else {}),
        },
    }


def _model(*, scheduled: bool) -> dict[str, object]:
    """Only a scheduled run screens, so the alias is left out of a release without one."""
    aliases = MODEL_SETTINGS["aliases"]
    assert isinstance(aliases, list)
    return {"aliases": [a for a in aliases if scheduled or a["id"] != SCREENING]}


def write(
    folder: Path,
    chosen: Iterable[str],
    notify: Mapping[str, object] | None = None,
    people: Mapping[str, str] | None = None,
) -> list[str]:
    """Write the documents into a new or empty folder, and say which. Without `people` the model
    is the local host's, whose entitlements are for the fabricated people only."""
    names = set(chosen)
    if not names or not names <= set(WORKFLOWS):
        raise ValueError(f"choose from {', '.join(WORKFLOWS)}")
    parts = [part for name, part in WORKFLOWS.items() if name in names]
    documents: dict[str, object] = {"capabilities.json": capabilities(parts, notify)}
    jobs = {name: value for part in parts for name, value in part.jobs.items()}
    if jobs:
        documents["jobs.json"] = {**jobs, "prefix": ID, "resource": f"jobs:{ID}"}
    model = PATH.read_bytes()
    if people is not None:
        model = for_people(model, people)
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError("the folder is not empty")
    with zipfile.ZipFile(folder / "quoin.bab", "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, content in (
            ("manifest.json", _json(manifest(parts, model))),
            (MODEL_FILE, model),
        ):
            # A fixed time, so the same release gives the same bytes and the same digest.
            member = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            bundle.writestr(member, content, zipfile.ZIP_DEFLATED)
    for name, document in documents.items():
        (folder / name).write_bytes(_json(document))
    return ["quoin.bab", *documents]


def write_page(folder: Path, built: Path, chosen: Iterable[str]) -> None:
    """A copy of the built page for this deployment. It only hides: the host decides access."""
    source = (built / "index.html").read_text()
    if source.count(LOCAL_PAGE) != 1:
        raise ValueError("the page is not a fresh build")
    names = " ".join(name for name in WORKFLOWS if name in set(chosen))
    setting = f'data-sign-in="workspace" data-workflows="{names}"'
    shutil.copytree(built, folder / "page")
    (folder / "page/index.html").write_text(source.replace(LOCAL_PAGE, setting))


def _json(document: object) -> bytes:
    return (json.dumps(document, indent=2) + "\n").encode()


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m novirhyza_quoin.release")
    parser.add_argument("folder", type=Path)
    parser.add_argument(
        "--workflows", nargs="+", choices=list(WORKFLOWS), default=["engagement-qa"]
    )
    parser.add_argument(
        "--people", type=Path, required=True, help="the people to install, people.json"
    )
    parser.add_argument("--page", type=Path, help="the built page, web/dist")
    parser.add_argument("--notify", type=Path, help="the mail channel, for topic-watch")
    args = parser.parse_args()
    notify = json.loads(args.notify.read_text()) if args.notify else None
    try:
        people = json.loads(args.people.read_text())["people"]
        print("\n".join(write(args.folder, args.workflows, notify, people)))
        if args.page:
            write_page(args.folder, args.page, args.workflows)
            print("page/")
    except ValueError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
