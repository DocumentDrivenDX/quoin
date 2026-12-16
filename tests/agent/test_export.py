"""The audit copy an operator's collector receives (ADR-010), over batten's OTLP export."""

from __future__ import annotations

import json
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread

import pytest
from batten.contracts import OperationCall
from conftest import installation

from novirhyza_quoin.demo import DemoModel
from novirhyza_quoin.host import install, opened
from novirhyza_quoin.seed import DOCUMENTS
from novirhyza_quoin.workflows import AGENT_ID, VERSION

pytestmark = pytest.mark.integration


class Collector(ThreadingHTTPServer):
    received: dict[str, list[str]]


class Receive(BaseHTTPRequestHandler):
    def do_POST(self) -> None:
        assert isinstance(self.server, Collector)
        body = self.rfile.read(int(self.headers["content-length"])).decode()
        self.server.received.setdefault(self.path, []).append(body)
        self.send_response(200)
        self.send_header("content-type", "application/json")
        self.end_headers()
        self.wfile.write(b"{}")

    def log_message(self, format: str, *args: object) -> None:
        return None


@pytest.fixture
def collector() -> Iterator[Collector]:
    with Collector(("127.0.0.1", 0), Receive) as server:
        server.received = {}
        Thread(target=server.serve_forever, daemon=True).start()
        yield server
        server.shutdown()


async def test_a_collector_gets_attributes_and_no_document_text(
    tmp_path: Path, collector: Collector, monkeypatch: pytest.MonkeyPatch
) -> None:
    endpoint = f"http://127.0.0.1:{collector.server_port}"
    monkeypatch.setenv("BATTEN_OTLP_ENDPOINT", endpoint)
    app, settings = installation(tmp_path, DemoModel())
    await install(app, settings)
    question = "About eng-harbor: what does the cost summary say?"
    async with opened(app, settings) as host:
        await host.local.host.start()
        assert await host.local.host.admit(app.artifact)
        actor = host.local.identities.resolve(host.local.identities.login("analyst"))
        assert actor is not None
        client = host.agents.client(actor)
        session = await host.agents.start_session(
            actor, AGENT_ID, {"engagement": ["eng-harbor"]}
        )
        hold = {"session_id": session, "engagement_id": "eng-harbor"}
        held = await host.local.host.invoke_scoped(
            OperationCall("hold_engagement", hold, actor, "0" * 32)
        )
        assert held.status == "succeeded", held
        result = await (await client.send(session, question)).result()
        assert "nine percent" in result.messages[-1].content

    logs = [
        {a["key"]: next(iter(a["value"].values())) for a in record["attributes"]}
        for body in collector.received["/v1/logs"]
        for resource in json.loads(body)["resourceLogs"]
        for scope in resource["scopeLogs"]
        for record in scope["logRecords"]
    ]
    calls = [r for r in logs if r["batten.operation"].startswith("model:stream")]
    assert calls
    for record in calls:
        assert record["batten.attribute.engagement"] == "eng-harbor"
        assert record["batten.attribute.workflow"] == AGENT_ID
        assert record["batten.attribute.workflow_version"] == VERSION
    reads = [r for r in logs if r["batten.operation"] == "read_document"]
    assert {r["batten.attribute.document"] for r in reads} == {"doc-harbor-costs"}

    assert collector.received["/v1/traces"]
    sent = "".join(body for bodies in collector.received.values() for body in bodies)
    assert question not in sent
    for document in DOCUMENTS:
        assert document.marker not in sent
        assert document.body.split(" MARKER")[0] not in sent
