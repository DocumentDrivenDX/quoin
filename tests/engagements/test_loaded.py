"""The deployed model starts empty. One operation fills it, as the application's batch role."""

from __future__ import annotations

from collections.abc import AsyncGenerator, Mapping
from dataclasses import replace
from typing import Any, cast

import pytest
from batten.contracts import Execution, InstalledPerson
from batten.hosting.local import LocalRuntime
from batten.notify.memory import Outbox
from batten.tables import TablePort
from batten.tether import RecordingPort
from conftest import Quoin, Switch, installation
from test_access import HARBOR, READS, ids

from novirhyza_quoin import fabricated
from novirhyza_quoin.host import opened
from novirhyza_quoin.model import deployed
from novirhyza_quoin.recorded import RecordedWeb
from novirhyza_quoin.seed import DOCUMENTS

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]
LOAD = fabricated.OPERATION.id


@pytest.fixture(scope="module")
async def empty(tmp_path_factory: pytest.TempPathFactory) -> AsyncGenerator[Quoin]:
    """The local host on a release's model, with the loader as a test release has it. The lead
    may load. Nothing filled the tables or the search index."""
    root = tmp_path_factory.mktemp("deployed")
    switch, web, mail = Switch(), RecordedWeb(), Outbox()
    port = RecordingPort(switch)
    app, settings = installation(root, port, web, mail)
    model = root / "application.umf.json"
    model.write_bytes(deployed())
    loader, execute = fabricated.Loader(), app.execution

    def execution(
        tables: TablePort, people: Mapping[str, InstalledPerson]
    ) -> Execution:
        loader.people = {role: person.login for role, person in people.items()}
        return execute(tables, people)

    batch = cast("dict[str, list[str]]", app.capability_settings["batch_tables"])
    people: dict[str, Any] = {**app.people}
    people["lead"] = {
        **people["lead"],
        "operations": [*people["lead"]["operations"], LOAD],
    }
    app = replace(
        app,
        model=model,
        execution=execution,
        operations=(*app.operations, fabricated.OPERATION),
        people=people,
        hooks={**app.hooks, **loader.hooks()},
        capability_settings={
            **app.capability_settings,
            "batch_tables": {
                **batch,
                "writes": [*batch["writes"], *fabricated.WRITES],
            },
        },
    )
    await LocalRuntime(app, settings).initialize()
    async with opened(app, settings) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        yield Quoin(host, switch, port, web, mail)


async def test_the_loaded_records_are_read_like_the_seeded_ones(empty: Quoin) -> None:
    for person in READS:
        found = await empty.call(person, "list_engagements")
        assert ids(found, "engagements") == set()

    refused = await empty.change("analyst", LOAD)
    assert refused.status == "denied"
    assert ids(await empty.call("analyst", "list_engagements"), "engagements") == set()

    first = await empty.change("lead", LOAD)
    assert first.status == "succeeded", first
    assert first.result["documents_indexed"] == len(DOCUMENTS)
    for person, reads in READS.items():
        found = await empty.call(person, "list_engagements")
        assert ids(found, "engagements") == set(reads)
        for document in DOCUMENTS:
            read = await empty.call(person, "read_document", document_id=document.id)
            if document.id in reads.get(document.engagement, set()):
                assert read.result["text"] == document.body
            else:
                assert (read.status, read.code) == ("denied", "not_entitled")

    for person, wanted in (("lead", {"doc-harbor-costs"}), ("reviewer", set())):
        hit = await empty.call(
            person, "search_documents", engagement_id=HARBOR, text="overtime"
        )
        documents = cast("list[Mapping[str, str]]", hit.result["documents"])
        assert {row["id"] for row in documents} == wanted

    again = await empty.change("lead", LOAD)
    assert again == replace(first, invocation=again.invocation)


async def test_nobody_writes_these_tables_as_themselves(empty: Quoin) -> None:
    """The host refuses the command, and so would the row rules behind it."""
    answer = await empty.local.tables.provider.execute(
        empty.person("lead"),
        "add_engagement",
        {"eng_id": {"string": "eng-own"}, "eng_title": {"string": "Mine"}},
        key="own",
        phase="invoke",
        mutation=True,
    )
    assert "error" in answer
    with_input = await empty.change("lead", LOAD, engagement="eng-own")
    assert (with_input.status, with_input.code) == ("invalid", "invalid")
    assert "MARKER" not in empty.recorded()
