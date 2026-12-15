"""Quoin as a batten application on the local host. Identities and data are fabricated."""

from __future__ import annotations

import hashlib
from pathlib import Path

from batten.asgi import AppListing
from batten.capabilities import ModelBindingConfig, VectorBindingConfig
from batten.contracts import ArtifactRef
from batten.hosting.local import LocalApplication

from . import search
from .model import DATABASE, NATIVE_PEOPLE, PATH
from .operations import OPERATIONS, TABLE_COMMANDS, EngagementOperations
from .seed import GROUPS, PEOPLE
from .workflows import MODEL_SETTINGS, SETTINGS

ID = "quoin"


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
    assets: Path, models: ModelBindingConfig, vectors: VectorBindingConfig
) -> LocalApplication:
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
        lambda tables, _subjects: EngagementOperations(tables),
        capability_settings={
            "model": MODEL_SETTINGS,
            "agents": SETTINGS,
            "vector_search": search.SETTINGS,
        },
        models=models,
        vectors=vectors,
        hooks=search.HOOKS,
    )
