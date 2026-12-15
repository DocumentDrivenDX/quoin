"""Quoin as a batten application on the local host. Identities and data are fabricated."""

from __future__ import annotations

import hashlib
from collections.abc import Mapping
from pathlib import Path

from batten.asgi import AppListing
from batten.capabilities import ModelBindingConfig, VectorBindingConfig
from batten.contracts import ArtifactRef, OperationCall, OperationOutcome
from batten.hosting.local import LocalApplication
from batten.network.egress import Transport
from batten.tables import TablePort

from . import operations, public_web, research, search, watch
from .model import DATABASE, NATIVE_PEOPLE, PATH
from .operations import EngagementOperations
from .records import Records
from .research import ResearchOperations, WebHooks
from .research_agent import AGENT as RESEARCH
from .seed import GROUPS, PEOPLE
from .watch import WatchHooks, WatchOperations
from .watch_agent import AGENT as TOPIC_WATCH
from .workflows import AGENT as ENGAGEMENT_QA
from .workflows import MODEL_SETTINGS

ID = "quoin"
OPERATIONS = (*operations.OPERATIONS, *research.OPERATIONS, *watch.OPERATIONS)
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


def application(
    assets: Path,
    models: ModelBindingConfig,
    vectors: VectorBindingConfig,
    web: Transport,
) -> LocalApplication:
    web_hooks, watch_hooks = WebHooks(), WatchHooks()

    def execution(tables: TablePort, _subjects: Mapping[str, str]) -> QuoinOperations:
        found = QuoinOperations(tables)
        # A hook gets no table port from batten, and these read the withheld terms first.
        web_hooks.records = watch_hooks.records = found.records
        return found

    # The host refuses every operation a person's list does not name.
    granted = [operation.id for operation in OPERATIONS]
    granted += [f"tables.{command}" for command in TABLE_COMMANDS]
    return LocalApplication(
        AppListing(
            ID,
            "Quoin",
            "Ask questions about the documents of an engagement you work on.",
            "thumbnail.svg",
        ),
        ArtifactRef(ID, _digest(assets)),
        PATH,
        assets,
        OPERATIONS,
        {
            person: {"profile": {"name": name}, "operations": granted}
            for person, name in PEOPLE.items()
        },
        NATIVE_PEOPLE,
        GROUPS,
        DATABASE,
        execution,
        capability_settings={
            "model": MODEL_SETTINGS,
            "agents": AGENTS,
            "connections": public_web.SETTINGS,
            "vector_search": search.SETTINGS,
        },
        models=models,
        vectors=vectors,
        egress=public_web.binding(web),
        hooks={**search.HOOKS, **web_hooks.hooks(), **watch_hooks.hooks()},
    )
