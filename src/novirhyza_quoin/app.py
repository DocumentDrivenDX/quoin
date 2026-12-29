"""Quoin as a batten application on the local host. Identities and data are fabricated."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from pathlib import Path

from batten.asgi import AppListing
from batten.capabilities import Hook, ModelBindingConfig, VectorBindingConfig
from batten.contracts import (
    ArtifactRef,
    InstalledPerson,
    Operation,
    OperationCall,
    OperationOutcome,
)
from batten.hosting.local import LocalApplication
from batten.network.egress import Transport
from batten.notify import Backend
from batten.tables import TablePort

from . import access, alerts, collect, operations, public_web, research, search, watch
from .access import AccessHooks, merged
from .collect import CollectHooks
from .model import DATABASE, NATIVE_PEOPLE, PATH, SERVICE
from .operations import EngagementOperations
from .records import Records
from .research import ResearchOperations, WebHooks
from .research_agent import AGENT as RESEARCH
from .seed import ADMINISTRATORS, GROUPS, PEOPLE
from .watch import WatchHooks, WatchOperations
from .watch_agent import AGENT as TOPIC_WATCH
from .workflows import AGENT as ENGAGEMENT_QA
from .workflows import MODEL_SETTINGS

ID = "quoin"
OPERATIONS = (
    *operations.OPERATIONS,
    *research.OPERATIONS,
    *watch.OPERATIONS,
    access.REFRESH,
)  # people's
TABLE_COMMANDS = (
    *operations.TABLE_COMMANDS,
    *research.TABLE_COMMANDS,
    *watch.TABLE_COMMANDS,
)
AGENTS: dict[str, object] = {"agents": [ENGAGEMENT_QA, RESEARCH, TOPIC_WATCH]}


class QuoinOperations:
    """`batten.contracts.Execution`: each operation goes to the part that owns it."""

    def __init__(self, tables: TablePort) -> None:
        self._tables, self.records = tables, Records(tables)
        self._owners = {
            operation.id: part
            for part, declared in (
                (EngagementOperations(self.records), operations.OPERATIONS),
                (ResearchOperations(self.records), research.OPERATIONS),
                (WatchOperations(self.records), watch.OPERATIONS),
            )
            for operation in declared
        }

    async def prepare(self) -> None:
        await self._tables.prepare()

    async def aclose(self) -> None:
        await self._tables.aclose()

    async def invoke(self, call: OperationCall) -> OperationOutcome:
        return await self._owners[call.operation].invoke(call)


class Hooks:
    """The hooks of Quoin's operations and the execution that gives them their tables: one
    definition for the local host, the App and the jobs."""

    def __init__(self) -> None:
        self.web, self.watch = WebHooks(), WatchHooks()
        self.collecting, self.access = CollectHooks(), AccessHooks()

    def execution(
        self, tables: TablePort, installed: Mapping[str, InstalledPerson]
    ) -> QuoinOperations:
        # Batten hands over each role's person id and login; Quoin's readers are keyed by login.
        people = {role: person.login for role, person in installed.items()}
        found = QuoinOperations(tables)
        self.access.people = people
        self.collecting.admission.people = people
        # A hook gets no table port from batten, and these read the withheld terms first.
        self.web.records = self.watch.records = found.records
        return found

    def hooks(self) -> dict[str, Hook]:
        return {
            **search.HOOKS,
            **self.web.hooks(),
            **self.watch.hooks(),
            **self.collecting.hooks(),
            **self.access.hooks(),
        }


def _digest(assets: Path) -> str:
    """What runs: the package's own files and the page's."""
    digest = hashlib.sha256()
    package = Path(__file__).parent
    sources = sorted(
        p for p in package.rglob("*") if p.suffix in {".py", ".json", ".jsonl"}
    )
    for path in [*sources, *sorted(p for p in assets.iterdir() if p.is_file())]:
        digest.update(path.name.encode() + b"\0" + path.read_bytes())
    return digest.hexdigest()


@dataclass(frozen=True)
class QuoinApplication(LocalApplication):
    collecting: CollectHooks = field(default_factory=CollectHooks)
    access: AccessHooks = field(default_factory=AccessHooks)


def _granted(operations: Sequence[Operation], commands: Sequence[str]) -> list[str]:
    """The host refuses every operation that a person's list does not name."""
    return [o.id for o in operations] + [f"tables.{c}" for c in commands]


def application(
    assets: Path,
    models: ModelBindingConfig,
    vectors: VectorBindingConfig,
    web: Transport,
    mail: Backend,
) -> QuoinApplication:
    parts = Hooks()

    granted = _granted(OPERATIONS, TABLE_COMMANDS)
    return QuoinApplication(
        AppListing(
            ID,
            "Quoin",
            "Ask questions about the documents of an engagement you work on.",
            "thumbnail.svg",
        ),
        ArtifactRef(ID, _digest(assets)),
        PATH,
        assets,
        (*OPERATIONS, access.CHANGE, *collect.OPERATIONS),
        {
            **{
                person: {
                    "profile": {"name": name},
                    "operations": [*granted, access.CHANGE.id]
                    if person in ADMINISTRATORS
                    else granted,
                }
                for person, name in PEOPLE.items()
            },
            SERVICE: {
                "profile": {"name": "Scheduled runs"},
                "operations": _granted(collect.OPERATIONS, ()),
            },
        },
        NATIVE_PEOPLE,
        GROUPS,
        DATABASE,
        parts.execution,
        entitlements=operations.ENTITLEMENTS,
        capability_settings={
            "model": MODEL_SETTINGS,
            "agents": AGENTS,
            "connections": public_web.settings(),
            "vector_search": search.SETTINGS,
            "jobs": collect.JOBS,
            "schedules": collect.SCHEDULES,
            "channels": alerts.SETTINGS,
            "people": collect.PEOPLE,
            "batch_tables": merged(access.BATCH_TABLES, collect.BATCH_TABLES),
        },
        models=models,
        vectors=vectors,
        egress=public_web.binding(web),
        notify=alerts.binding(mail),
        hooks=parts.hooks(),
        job_subject=SERVICE,
        collecting=parts.collecting,
        access=parts.access,
    )
