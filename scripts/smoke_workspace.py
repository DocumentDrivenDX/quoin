"""Check a deployed Quoin from outside, as the people who use it would reach it.

    QUOIN_TOKEN=... python3 scripts/smoke_workspace.py https://the-app-host

The token is one person's own workspace token (`databricks auth token`). A second person's, in
QUOIN_SECOND_TOKEN, adds two checks: they are refused a document that the first person reads, and
the first person's session. Give the two people the roles of `deploy/people.example.json`, in its
order. Tokens are read from the environment only and are never printed.

It prints one line for each check, with codes and ids but no record text and no name, and ends with
status 1 when one fails. It starts one agent session, asks one question in it, and changes nothing
else. Standard library only, so it runs on any machine that reaches the App. See the runbook.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any
from urllib.parse import urlsplit

QUESTION = "Which documents does this engagement have? List them."
TABLE_COMMAND = "get_watch"  # a command of the model, which nobody may call by name
DOCUMENT = "doc-harbor-costs"  # the first person reads it; a rule refuses the second
SCHEDULED = "run-watch"  # what only the application's own identity may run
PAGE = 100  # entries of a session's history in one answer
LOCAL = {"127.0.0.1", "localhost"}


class Failed(Exception):
    """A check did not hold. The text holds codes and ids only."""


class NotRun(Exception):
    """A check that this run could not make, and why."""


@dataclass(frozen=True)
class Answer:
    status: int
    body: Any  # None when it is not JSON

    def get(self, *path: str) -> Any:
        value = self.body
        for name in path:
            value = value.get(name) if isinstance(value, dict) else None
        return value


class _Stay(urllib.request.HTTPRedirectHandler):
    """A sign-in page is an answer too, and a token must not follow a redirect."""

    def redirect_request(self, *_: object) -> None:
        return None


class App:
    """One person's view of the App, or a stranger's when there are no headers."""

    def __init__(self, url: str, headers: Mapping[str, str]) -> None:
        parts = urlsplit(url)
        if parts.scheme != "https" and parts.hostname not in LOCAL:
            raise SystemExit("the App's address must start with https://")
        self._api = url.rstrip("/") + "/api/"
        self._headers = {"origin": f"{parts.scheme}://{parts.netloc}", **headers}
        self._open = urllib.request.build_opener(_Stay).open

    def ask(self, method: str, path: str, body: object = None) -> Answer:
        request = urllib.request.Request(
            self._api + path,
            None if body is None else json.dumps(body).encode(),
            {"content-type": "application/json", **self._headers},
            method=method,
        )
        try:
            with self._open(request, timeout=60) as reply:
                status, raw = reply.status, reply.read()
        except urllib.error.HTTPError as error:
            status, raw = error.code, error.read()
        except (OSError, ValueError) as error:
            raise Failed(f"no answer: {type(error).__name__}") from None
        try:
            return Answer(status, json.loads(raw))
        except ValueError:
            return Answer(status, None)

    def operation(
        self, name: str, inputs: Mapping[str, object], *, change: bool = False
    ) -> Answer:
        key = {"key": uuid.uuid4().hex} if change else {}
        body = {"inputs": inputs, "phase": "invoke", **key}
        return self.ask("POST", f"operations/{name}", body)


def needs(condition: object, problem: str) -> None:
    if not condition:
        raise Failed(problem)


def refused(answer: Answer, what: str) -> str:
    """A refusal by the host. A failure of the host is not one."""
    needs(400 <= answer.status < 500, f"{what} was answered with {answer.status}")
    needs(answer.get("status") != "succeeded", f"{what} succeeded")
    return f"{answer.status} {answer.get('code') or ''}".strip()


class Smoke:
    def __init__(
        self,
        person: App,
        stranger: App,
        second: App | None = None,
        *,
        wait: float = 180.0,
        pause: float = 1.0,
    ) -> None:
        self.person, self.stranger, self.second = person, stranger, second
        self.wait, self.pause = wait, pause
        self.session: str | None = None

    def signed_out(self) -> str:
        """Nobody gets an answer without signing in."""
        answer = self.stranger.ask("GET", "session")
        needs(answer.status != 200 or answer.body is None, "answered without sign-in")
        return str(answer.status)

    def readiness(self) -> str:
        """The host is running, its audit record and agent store are there, and the workspace
        vouches for each person."""
        answer = self.person.ask("GET", "readiness")
        found = {
            name: answer.get(name)
            for name in ("host", "audit", "agent_store", "identity")
        }
        told = " ".join(f"{name}={value}" for name, value in found.items())
        needs(answer.status == 200 and answer.get("ready") is True, told)
        needs(found["agent_store"] == "open", told)
        needs(found["identity"] == "token", told)
        return told

    def signed_in(self) -> str:
        answer = self.person.ask("GET", "session")
        needs(answer.status == 200 and answer.get("actor"), f"{answer.status}")
        return "a person on the roster"

    def model_scope(self) -> str:
        """The person's token may call the model. `unknown` is a normal answer: the workspace
        does not say how a token lists its scopes."""
        answer = self.person.ask("GET", "credentials")
        found = answer.get("purposes", "model", "status")
        needs(answer.status == 200 and found, f"{answer.status}: no model purpose")
        needs(found != "missing", "the token has no model scope")
        return str(found)

    def operations(self) -> str:
        answer = self.person.operation("list_engagements", {})
        needs(answer.get("status") == "succeeded", self._code(answer))
        return f"{len(answer.get('result', 'engagements'))} engagements"

    def table_commands(self) -> str:
        """The model's own commands are not operations, so no call skips Quoin's checks."""
        inputs = {"wat_id": {"string": "smoke-test"}}
        return refused(self.person.operation(TABLE_COMMAND, inputs), "a table command")

    def scheduled_operation(self) -> str:
        inputs = {"watch_id": "smoke-test"}
        answer = self.person.operation(SCHEDULED, inputs, change=True)
        return refused(answer, "a scheduled operation")

    def unknown_document(self) -> str:
        answer = self.person.operation("read_document", {"document_id": "smoke-test"})
        return refused(answer, "a document that does not exist")

    def refused_document(self) -> str:
        """Two people on one engagement, and one document that only the first may read."""
        second = self._two()
        inputs = {"document_id": DOCUMENT}
        read = self.person.operation("read_document", inputs)
        needs(
            read.get("status") == "succeeded", f"the first person: {self._code(read)}"
        )
        listed = second.operation("list_engagements", {})
        found = listed.get("result", "engagements")
        needs(
            found, "the second person reads no engagement, so a refusal shows nothing"
        )
        return refused(second.operation("read_document", inputs), "the document")

    def agent_turn(self) -> str:
        """One question, answered by the model after it used a tool."""
        engagement = self._engagement()
        session = self._begin(engagement)
        path = f"agent/sessions/{session}"
        text = f"About {engagement}: {QUESTION}"  # the page names it like this too
        asked = {"request_id": str(uuid.uuid4()), "text": text}
        sent = self.person.ask("POST", f"{path}/turns", asked)
        needs(sent.status == 202, f"the question was answered with {sent.status}")
        self._finish(path)
        turn = self.person.ask("GET", f"{path}/turns/{sent.get('turn_id')}")
        reason = turn.get("stop_reason")
        needs(reason == "final", f"session {session} stopped: {reason or turn.status}")
        messages = self._messages(path)
        tools = [m for m in messages if m["role"] == "tool"]
        needs(tools, f"session {session}: the model called no tool")
        needs(
            not any(m["is_error"] for m in tools), f"session {session}: a tool failed"
        )
        needs(messages[-1]["content"], f"session {session}: an empty answer")
        return f"session {session}"

    def other_peoples_sessions(self) -> str:
        second = self._two()
        if self.session is None:
            raise NotRun("there is no session to try")
        path = f"agent/sessions/{self.session}/snapshot"
        return refused(second.ask("GET", path), "another person's session")

    def run(self, show: Callable[[str], None] = print) -> bool:
        """Every check, in order. Whether all that could be made held."""
        held = True
        for name, check in (
            ("signed out", self.signed_out),
            ("readiness", self.readiness),
            ("signed in", self.signed_in),
            ("model scope", self.model_scope),
            ("operations", self.operations),
            ("table commands", self.table_commands),
            ("scheduled operation", self.scheduled_operation),
            ("unknown document", self.unknown_document),
            ("refused document", self.refused_document),
            ("agent turn", self.agent_turn),
            ("other people's sessions", self.other_peoples_sessions),
        ):
            try:
                show(f"pass     {name}: {check()}")
            except NotRun as error:
                show(f"not run  {name}: {error}")
            except Failed as error:
                held = False
                show(f"FAIL     {name}: {error}")
            except (AttributeError, KeyError, TypeError) as error:
                held = False
                show(f"FAIL     {name}: unexpected answer ({type(error).__name__})")
        return held

    def _two(self) -> App:
        """The second person, when there is one and it is somebody else."""
        if self.second is None:
            raise NotRun("QUOIN_SECOND_TOKEN is not set")
        both = [app.ask("GET", "session") for app in (self.person, self.second)]
        needs(both[1].status == 200, f"the second person got {both[1].status}")
        if both[0].get("actor") == both[1].get("actor"):
            raise NotRun("both tokens belong to the same person")
        return self.second

    def _engagement(self) -> str:
        answer = self.person.operation("list_engagements", {})
        found = answer.get("result", "engagements")
        needs(found, "the person reads no engagement to ask about")
        return str(found[0]["id"])

    def _begin(self, engagement: str) -> str:
        wanted = {"request_id": str(uuid.uuid4()), "engagement_id": engagement}
        made = self.person.ask("POST", "engagement-sessions", wanted)
        needs(made.status == 201, f"a session was answered with {made.status}")
        self.session = str(made.get("id"))
        return self.session

    def _finish(self, path: str) -> None:
        ends = time.monotonic() + self.wait
        while True:
            now = self.person.ask("GET", f"{path}/snapshot")
            status = now.get("view", "summary", "status")
            needs(now.status == 200, f"the session was answered with {now.status}")
            if status != "running":
                return
            needs(time.monotonic() < ends, f"still running after {self.wait:.0f} s")
            time.sleep(self.pause)

    def _messages(self, path: str) -> list[dict[str, Any]]:
        """Every message of the session. One turn can fill more than one page."""
        found: list[dict[str, Any]] = []
        start: object = 0
        while start is not None:
            page = self.person.ask("GET", f"{path}/history?start={start}&limit={PAGE}")
            needs(page.status == 200, f"the history was answered with {page.status}")
            records = [item["value"].get("record") or {} for item in page.get("items")]
            found += [one["message"] for one in records if one.get("message")]
            start = page.get("next_start")
        return found

    @staticmethod
    def _code(answer: Answer) -> str:
        return f"{answer.status} {answer.get('code') or answer.get('status')}"


def main() -> None:
    parser = argparse.ArgumentParser(description="Check a deployed Quoin from outside.")
    parser.add_argument(
        "url", help="the App's address, for example https://quoin.example"
    )
    url = parser.parse_args().url
    token = os.environ.get("QUOIN_TOKEN")
    if not token:
        sys.exit("QUOIN_TOKEN is not set")
    other = os.environ.get("QUOIN_SECOND_TOKEN")

    def signed(value: str) -> App:
        return App(url, {"authorization": f"Bearer {value}"})

    smoke = Smoke(signed(token), App(url, {}), signed(other) if other else None)
    if not smoke.run():
        sys.exit(1)


if __name__ == "__main__":
    main()
