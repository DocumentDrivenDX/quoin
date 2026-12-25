"""What batten's Databricks preparation reads, written from the same declarations the local host uses.

    python -m novirhyza_quoin.release OUT [--workflows engagement-qa ...] [--page DIST] \
        [--notify FILE] [--fabricated] [--no-document-search]

It writes `quoin.bab` (the model and who may call what), `capabilities.json` and, when a chosen
workflow runs on a schedule, `jobs.json`. With `--page` it also copies the built page, set to offer
those workflows and to show who the workspace signed in. The packaging is the same for one workflow or all three.
Nothing here is an operator's secret, a workspace's name or a person's address.

The model has no row. `--fabricated` adds the operation that loads the fabricated ones, for a test
deployment only. `--no-document-search` leaves the search out where its store cannot be installed:
the documents are still listed and read.

The bundle names Quoin's own operations and what each is about, in the form batten reads.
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
from typing import Any, cast

from batten.contracts import Operation

from . import (
    access,
    alerts,
    collect,
    fabricated,
    operations,
    public_web,
    research,
    search,
    watch,
)
from .app import ID
from .collect import CollectHooks
from .model import deployed
from .research import WebHooks
from .research_agent import AGENT as RESEARCH
from .watch import WatchHooks
from .watch_agent import AGENT as TOPIC_WATCH
from .workflows import AGENT as ENGAGEMENT_QA
from .workflows import MODEL_SETTINGS, SCREENING, WITHOUT_SEARCH

MEMBER = (
    collect.MEMBER
)  # the role of every person; the row rules decide which records they see
# The role of the identity that scheduled runs have. The manifest marks their operations as jobs,
# and batten still wants that identity to hold one of their roles.
RUNNERS = "watch_runner"
ACCESS_ADMIN = "access_admin"  # who may change access, where a `manage` row names them
LOADER = "loader"  # who may load the fabricated records, in a release that can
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
    administered: tuple[Operation, ...] = ()


WEB = {"connections": ()}  # `write` declares them from `public_web.settings()`
WORKFLOWS = {
    str(part.agent["id"]): part
    for part in (
        Workflow(
            ENGAGEMENT_QA,
            (*operations.OPERATIONS, access.REFRESH),
            (*search.HOOKS, *access.AccessHooks().hooks()),
            {"vector_search": search.SETTINGS, "batch_tables": access.BATCH_TABLES},
            ("vector",),
            administered=(access.CHANGE,),
        ),
        Workflow(RESEARCH, research.OPERATIONS, tuple(WebHooks().hooks()), WEB),
        Workflow(
            TOPIC_WATCH,
            watch.OPERATIONS,
            (*WatchHooks().hooks(), *CollectHooks().hooks()),
            {
                **WEB,
                "channels": alerts.SETTINGS,
                "people": collect.PEOPLE,
                "batch_tables": collect.BATCH_TABLES,
            },
            ("notify",),
            collect.OPERATIONS,
            {"jobs": collect.JOBS, "schedules": collect.SCHEDULES},
        ),
    )
}


def without_search(part: Workflow) -> Workflow:
    """The same workflow with no search: its tool, operation, hook, settings and store."""
    if "vector_search" not in part.settings:
        return part
    agent = cast("dict[str, Any]", part.agent)
    kept = {
        **agent,
        "version": WITHOUT_SEARCH,
        "tools": [t for t in agent["tools"] if t["operation"] not in search.HOOKS],
        "states": [
            {**state, "tools": [t for t in state["tools"] if t not in search.HOOKS]}
            for state in agent["states"]
        ],
    }
    return replace(
        part,
        agent=kept,
        operations=tuple(o for o in part.operations if o.id not in search.HOOKS),
        hooks=tuple(hook for hook in part.hooks if hook not in search.HOOKS),
        settings={k: v for k, v in part.settings.items() if k != "vector_search"},
        stores=tuple(store for store in part.stores if store != "vector"),
    )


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


def manifest(
    parts: Iterable[Workflow], model: bytes, *, loads: bool = False
) -> dict[str, object]:
    """An operation that no chosen workflow has is not in the release, so nobody can call it."""
    declared: list[dict[str, object]] = []
    for part in parts:
        declared += _declared(part.operations, MEMBER)
        declared += _declared(part.administered, ACCESS_ADMIN)
        declared += _declared(part.scheduled, RUNNERS, job=True)
    if loads:
        declared += _declared((fabricated.OPERATION,), LOADER)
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


def _has_alert_channel(notify: Mapping[str, object]) -> bool:
    """The file names the alerts' channel, and that channel has the alerts' template."""
    channels = notify.get("channels")
    channel = channels.get(alerts.CHANNEL) if isinstance(channels, Mapping) else None
    templates = channel.get("templates") if isinstance(channel, Mapping) else None
    return (
        isinstance(templates, Mapping | list | tuple) and alerts.TEMPLATE in templates
    )


def capabilities(
    parts: Iterable[Workflow],
    notify: Mapping[str, object] | None,
    *,
    loads: bool = False,
) -> dict[str, object]:
    """`notify` is the operator's mail channel. Only the topic watch sends mail, and needs it."""
    parts = tuple(parts)
    components = [*STORES, *(name for part in parts for name in part.stores)]
    if ("notify" in components) != (notify is not None):
        raise ValueError("a mail channel goes with topic-watch, and only with it")
    if notify is not None and not _has_alert_channel(notify):
        raise ValueError(
            f"the mail channel file names no channel `{alerts.CHANNEL}` with the template "
            f"`{alerts.TEMPLATE}`, which the alerts of topic-watch are sent through"
        )
    settings = {name: value for part in parts for name, value in part.settings.items()}
    hooks = [hook for part in parts for hook in part.hooks]
    batch = [
        cast("Mapping[str, list[str]]", part.settings["batch_tables"])
        for part in parts
        if "batch_tables" in part.settings
    ]
    if loads:
        if ENGAGEMENT_QA["id"] not in {part.agent["id"] for part in parts}:
            raise ValueError("the fabricated records are for engagement-qa")
        hooks.append(fabricated.OPERATION.id)
        batch.append({"writes": list(fabricated.WRITES)})
    if batch:  # two parts may each have some
        settings["batch_tables"] = access.merged(*batch)
    return {
        "hooks": hooks,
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
    *,
    loads: bool = False,
    searches: bool = True,
) -> list[str]:
    """Write the documents into a new or empty folder, and say which. With `loads` the release
    can fill its own empty tables with the fabricated records."""
    names = set(chosen)
    if not names or not names <= set(WORKFLOWS):
        raise ValueError(f"choose from {', '.join(WORKFLOWS)}")
    parts = [
        replace(part, settings={**part.settings, "connections": public_web.settings()})
        if "connections" in part.settings
        else part
        for name, part in WORKFLOWS.items()
        if name in names
    ]
    if (
        any("connections" in part.settings for part in parts)
        and public_web.HOST == public_web.PLACEHOLDER_HOST
        and not loads
    ):
        raise ValueError(
            "no research provider is chosen, so company-research and topic-watch cannot be "
            "released; --fabricated builds them for a test deployment"
        )
    if not searches:
        parts = [without_search(part) for part in parts]
    documents: dict[str, object] = {
        "capabilities.json": capabilities(parts, notify, loads=loads)
    }
    jobs = {name: value for part in parts for name, value in part.jobs.items()}
    if jobs:
        documents["jobs.json"] = {**jobs, "prefix": ID, "resource": f"jobs:{ID}"}
    model = deployed()
    folder.mkdir(parents=True, exist_ok=True)
    if any(folder.iterdir()):
        raise ValueError("the folder is not empty")
    with zipfile.ZipFile(folder / "quoin.bab", "w", zipfile.ZIP_DEFLATED) as bundle:
        for name, content in (
            ("manifest.json", _json(manifest(parts, model, loads=loads))),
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
        "--fabricated",
        action="store_true",
        help="let the release load the fabricated records; never for real use",
    )
    parser.add_argument(
        "--no-document-search",
        action="store_true",
        help="for a database where the search store cannot be installed",
    )
    parser.add_argument("--page", type=Path, help="the built page, web/dist")
    parser.add_argument("--notify", type=Path, help="the mail channel, for topic-watch")
    args = parser.parse_args()
    notify = json.loads(args.notify.read_text()) if args.notify else None
    try:
        written = write(
            args.folder,
            args.workflows,
            notify,
            loads=args.fabricated,
            searches=not args.no_document_search,
        )
        print("\n".join(written))
        if args.page:
            write_page(args.folder, args.page, args.workflows)
            print("page/")
    except ValueError as error:
        raise SystemExit(str(error)) from None


if __name__ == "__main__":
    main()
