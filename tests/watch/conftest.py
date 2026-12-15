"""Each test starts with the usual feeds and demo model, and leaves no watch running."""

from __future__ import annotations

from collections.abc import Iterator
from typing import TYPE_CHECKING

import pytest
from watches import rows

from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.recorded import FEEDS

if TYPE_CHECKING:
    from conftest import Quoin


@pytest.fixture(autouse=True)
def _usual(quoin: Quoin) -> Iterator[None]:
    quoin.switch.model = DemoModel()
    quoin.web.feeds = dict(FEEDS)
    quoin.mail.messages.clear()
    quoin.mail.fail = False
    yield
    rows(quoin, "UPDATE quoin_app.watches SET wat_status = 'paused'")
