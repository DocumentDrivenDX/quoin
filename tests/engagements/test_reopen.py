"""A host that opens again writes no seeded person row that somebody removed."""

from __future__ import annotations

from collections.abc import Mapping
from typing import cast

import pytest
from batten.notify.memory import Outbox
from batten.tether import RecordingPort
from conftest import Quoin, Switch, installation
from test_access import HARBOR
from test_change_access import COSTS, PLAN, batch, changed, reads

from novirhyza_quoin.host import install, opened
from novirhyza_quoin.recorded import RecordedWeb

pytestmark = [pytest.mark.integration, pytest.mark.asyncio(loop_scope="module")]

EXCLUSION = (
    "ent-costs-exclusion"  # a seeded person row: the reviewer, from one document
)


async def held(quoin: Quoin) -> set[str]:
    answer = await batch(quoin, "list_engagement_entitlements", doc_engagement=HARBOR)
    table = cast("Mapping[str, list[Mapping[str, str]]]", answer["table"])
    return {row["ent_id"] for row in table["rows"]}


async def test_a_removed_seeded_person_row_is_not_written_again_on_reopening(
    tmp_path_factory: pytest.TempPathFactory,
) -> None:
    switch, web, mail = Switch(), RecordedWeb(), Outbox()
    port = RecordingPort(switch)
    app, settings = installation(tmp_path_factory.mktemp("reopened"), port, web, mail)
    await install(app, settings)
    async with opened(app, settings) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        quoin = Quoin(host, switch, port, web, mail)
        assert EXCLUSION in await held(quoin)
        await changed(
            quoin,
            change="remove",
            engagement_id=HARBOR,
            person="reviewer",
            document_id=COSTS,
        )
        assert EXCLUSION not in await held(quoin)
        assert await reads(quoin, "reviewer") == {HARBOR: {PLAN, COSTS}}
    async with opened(app, settings) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        quoin = Quoin(host, switch, port, web, mail)
        assert EXCLUSION not in await held(quoin)
        assert await reads(quoin, "reviewer") == {HARBOR: {PLAN, COSTS}}
