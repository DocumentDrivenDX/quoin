"""The entry point of Quoin's scheduled work on Databricks: `novirhyza-quoin-job`.

One entry point serves every scheduled task Quoin has (`run-watch` and the schedules that start
it). A job's parameters are batten's (`BUNDLE DEPLOYMENT --function ...`); this gives batten's job
command, `job_main`, the bindings a run needs and nothing else. Below it the code is the local
host's: `collect.py`, `alerts.py` and the hooks of `app.Hooks`.

What a run is bound to, and where each comes from:

- the jobs API (the workspace client's) and a task binding that makes no definitions: batten's
  `job-definitions` does that, naming this entry point;
- public web: batten's HTTPS transport, which refuses non-public addresses. No research provider
  is chosen (decision D3), so a run fails to collect from `public_web.HOST` until the provider's
  adapter is bound here;
- the screening model, as the application and never as a person. The `assistant` alias, which
  every release with the topic watch declares, is bound with the caller's identity: nobody is
  present in a job, so batten refuses every call to it, and scheduled code can never run the
  interactive assistant as the application;
- the mail channel the release declares (decision D4), reached through the secret scope. The
  release writer refuses a release with the topic watch whose channel file names no `watch-alerts`;
  an alert that is recorded and not sent within 14 days expires;
- the ledger key and the host material, the two secrets: from `BATTEN_LEDGER_KEY` and
  `BATTEN_HOST_MATERIAL` if the compute set them, else from the secret scope (`ledger-key`,
  `host-material`), because a serverless task cannot carry them as parameters.

The settings that are not secrets are read from `quoin-settings.json` in the deployment folder,
where an operator can read them back. Batten 0.1.0a5 takes job settings only for its own fixed
names, so this is a stopgap until batten lets an application declare its own:

    {"model_endpoint": "...", "model_tokens": 100000,
     "secret_scope": "..."}

`secret_scope` is the name of the scope that holds the two secrets, and is required: there is no default.

A run always asks whether its watch's owner is still on the roster. The approval of the roster
lookup (`people`, `read`, `roster`) in the approval ledger is the only switch: it carries the
owner's decision on whether scheduled runs may look a person up, which is still open. While it is
not approved, or once it is revoked, every run fails with batten's code, and does nothing else.
"""

from __future__ import annotations

import asyncio
import base64
import json
import os
import sys
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from batten.capabilities import SecretsBinding
from batten.hosting.databricks.embedded import (
    DatabricksBindings,
    job_main,
)
from batten.network.egress.https import HttpsTransport
from batten.secrets import SecretSource

from . import authors, databricks, public_web

SETTINGS = "quoin-settings.json"
SECRETS = {"BATTEN_LEDGER_KEY": "ledger-key", "BATTEN_HOST_MATERIAL": "host-material"}
MODEL_SECONDS = databricks.MODEL_SECONDS


class WorkspaceSecrets:
    """A Databricks secret scope as batten's secret source. It reads with the job's own
    identity, the application's."""

    def __init__(self, scope: str, client: Any = None) -> None:
        self._scope, self._client = scope, client

    async def read(self, key: str) -> str | None:
        return await asyncio.to_thread(self._read, key)

    def _read(self, key: str) -> str | None:
        if self._client is None:
            from databricks.sdk import WorkspaceClient

            self._client = WorkspaceClient()
        try:
            found = self._client.secrets.get_secret(self._scope, key).value
        except Exception:  # not there, or not readable: both mean no value
            return None
        return base64.b64decode(found).decode() if found else None


class Missing(ValueError):
    """A binding the entry point needs is not there."""


def _settings(deployment: Path) -> dict[str, Any]:
    path = deployment / SETTINGS
    try:
        found = json.loads(path.read_text())
    except OSError:
        raise Missing(f"{path} is not there") from None
    except ValueError:
        raise Missing(f"{path} is not JSON") from None
    if not isinstance(found, dict):
        raise Missing(f"{path} is not an object")
    return found


def _need(found: Mapping[str, Any], name: str, kind: type) -> Any:
    value = found.get(name)
    if not isinstance(value, kind) or isinstance(value, bool) or not value:
        raise Missing(f"{SETTINGS} has no `{name}` as {kind.__name__}")
    return value


PLACEHOLDER = (
    "no research provider is chosen: the public-web host is still the placeholder, so a"
    " scheduled run would be bound to a host that is nobody's"
)


def bindings(
    *,
    workspace: str,
    endpoint: str,
    tokens: int,
    source: SecretSource,
    api: object,
    declared: frozenset[str],
    transport: Any = None,
) -> DatabricksBindings:
    """Everything a scheduled run is bound to: the App's builder, with the jobs API, the
    secrets for the mail channel and public web over batten's HTTPS transport (public addresses
    only). `workspace` is the bare host name; `declared` is the release's operations."""
    if public_web.HOST == public_web.PLACEHOLDER_HOST:
        raise Missing(PLACEHOLDER)
    return databricks.bindings(
        workspace,
        endpoint,
        tokens,
        operations=declared,
        transport=transport,
        web=HttpsTransport(),
        scheduled=databricks.Scheduled(api, SecretsBinding({}, source)),
    )


def configured(argv: Sequence[str]) -> DatabricksBindings:
    """The bindings of this job, from its arguments and where it runs. Refuses plainly."""
    if len(argv) < 2:
        raise Missing(
            "the job needs the bundle and the deployment folder as its arguments"
        )
    try:
        authors.check(
            os.environ
        )  # before anything is submitted: batten records the authors for good
    except ValueError as error:
        raise Missing(str(error)) from None
    bundle, found = Path(argv[0]), _settings(Path(argv[1]))
    endpoint, tokens = (
        _need(found, "model_endpoint", str),
        _need(found, "model_tokens", int),
    )
    scope = _need(found, "secret_scope", str)
    from databricks.sdk import WorkspaceClient

    client = WorkspaceClient()
    source = WorkspaceSecrets(scope, client)
    # Batten reads these two from the environment after it has the bindings.
    for name, key in SECRETS.items():
        value = os.environ.get(name) or asyncio.run(source.read(key))
        if not value:
            raise Missing(f"{name} is not set, and the secret scope has no `{key}`")
        os.environ[name] = value
    host = client.config.host
    if not host:
        raise Missing("the workspace host is not known")
    return bindings(
        workspace=host.removeprefix("https://").rstrip("/"),
        endpoint=endpoint,
        tokens=tokens,
        source=source,
        api=client.jobs,
        declared=databricks.declared(bundle),
    )


def main(argv: Sequence[str] | None = None) -> None:
    given = list(sys.argv[1:] if argv is None else argv)
    job_main(lambda: configured(given), given)


__all__ = ["Missing", "bindings", "configured", "main"]
