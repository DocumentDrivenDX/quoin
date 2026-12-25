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
- the screening model, as the application and never as a person;
- the mail channel the release declares (decision D4), reached through the secret scope. With
  none configured an alert is recorded and kept, and the run says that nothing was sent;
- `BATTEN_LEDGER_KEY` and `BATTEN_HOST_MATERIAL`, read from the secret scope when the compute
  has not set them, because a serverless task cannot carry them as parameters.

Settings are read from the environment, then from the secret scope under the key in brackets,
because a serverless task cannot set environment variables: `QUOIN_MODEL_ENDPOINT` (`model-endpoint`),
`QUOIN_MODEL_TOKENS` (`model-tokens`, a day's budget), `QUOIN_SECRET_SCOPE` (the scope's name,
only from the environment; `quoin` when unset) and `QUOIN_OWNER_CHECK` (`owner-check`): `yes`
lets a run ask whether its watch's owner is still admitted. Anything else, and nothing, does not,
and every run is skipped as `owner_not_active` (decision D8, not yet made).
"""

from __future__ import annotations

import asyncio
import base64
import os
import sys
from collections.abc import Callable, Mapping, Sequence
from pathlib import Path
from typing import Any

from batten.capabilities import ModelBindingConfig, SecretsBinding
from batten.contracts import Execution
from batten.hosting.databricks.embedded import (
    DatabricksBindings,
    job_main,
    serving_alias,
)
from batten.model import Budget
from batten.network.egress.https import HttpsTransport
from batten.secrets import SecretSource
from batten.tables import TablePort

from . import databricks, fabricated, public_web, search
from .app import ID, Hooks
from .limits import model_limits
from .workflows import SCREENING

SCOPE = "QUOIN_SECRET_SCOPE"
DEFAULT_SCOPE = ID  # the runbook's default name for the scope
ENDPOINT = databricks.ENDPOINT  # the App's setting of the same name
TOKENS = databricks.TOKENS
OWNER_CHECK = "QUOIN_OWNER_CHECK"
ENTRY = (
    "novirhyza-quoin",
    "novirhyza-quoin-job",
)  # package and script of pyproject.toml
MODEL_SECONDS = databricks.MODEL_SECONDS
# environment name -> key in the secret scope
KEYS = {
    ENDPOINT: "model-endpoint",
    TOKENS: "model-tokens",
    OWNER_CHECK: "owner-check",
    "BATTEN_LEDGER_KEY": "ledger-key",
    "BATTEN_HOST_MATERIAL": "host-material",
}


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


def setting(name: str, read: Callable[[str], str | None]) -> str:
    """The environment's value, else the scope's. Raises `Missing`, naming both."""
    found = os.environ.get(name) or read(KEYS[name])
    if not found:
        raise Missing(f"{name} is not set, and the secret scope has no `{KEYS[name]}`")
    return found


def _no_definitions(_name: str, _function: str) -> dict[str, object]:
    """Batten wants a task binding to start jobs; only `job-definitions` makes the definitions,
    from the operator's machine, with `--entry-point novirhyza-quoin:novirhyza-quoin-job`."""
    raise ValueError("a job does not define jobs")


def bindings(
    *,
    workspace: str,
    endpoint: str,
    tokens: int,
    owner_check: bool,
    source: SecretSource,
    api: object,
    declared: frozenset[str],
    transport: Any = None,
) -> DatabricksBindings:
    """Everything a scheduled run is bound to. `workspace` is the bare host name; `declared`
    is the set of operations the release declares, which batten wants hooks for exactly."""
    parts = Hooks(asks_admission=owner_check)
    loader = fabricated.Loader(indexes=declared >= set(search.HOOKS))
    hooks = {**parts.hooks(), **loader.hooks()}

    def execution(tables: TablePort, people: Mapping[str, str]) -> Execution:
        loader.people = people
        return parts.execution(tables, people)

    screening = serving_alias(
        endpoint,
        Budget(tokens),
        model_limits(MODEL_SECONDS),
        workspace=workspace,
        identity="application",  # a scheduled run has no person's token, and never borrows one
        transport=transport,
    )
    return DatabricksBindings(
        execution=execution,
        hooks={n: h for n, h in hooks.items() if n in declared},
        egress=public_web.binding(HttpsTransport()),
        secrets=SecretsBinding({}, source),
        model=ModelBindingConfig({SCREENING: screening}),
        jobs_api=api,
        jobs_task=_no_definitions,
    )


def configured(argv: Sequence[str]) -> DatabricksBindings:
    """The bindings of this job, from its arguments and where it runs. Refuses plainly."""
    if len(argv) < 2:
        raise Missing(
            "the job needs the bundle and the deployment folder as its arguments"
        )
    bundle = Path(argv[0])
    from databricks.sdk import WorkspaceClient

    client = WorkspaceClient()
    source = WorkspaceSecrets(os.environ.get(SCOPE) or DEFAULT_SCOPE, client)

    def read(key: str) -> str | None:
        return asyncio.run(source.read(key))

    # Batten reads these two from the environment after it has the bindings.
    for name in ("BATTEN_LEDGER_KEY", "BATTEN_HOST_MATERIAL"):
        os.environ[name] = setting(name, read)
    host = client.config.host
    if not host:
        raise Missing("the workspace host is not known")
    count = setting(TOKENS, read)
    if not count.isdecimal():
        raise Missing(f"{TOKENS} is not a number")
    tokens = int(count)
    return bindings(
        workspace=host.removeprefix("https://").rstrip("/"),
        endpoint=setting(ENDPOINT, read),
        tokens=tokens,
        owner_check=(os.environ.get(OWNER_CHECK) or read(KEYS[OWNER_CHECK])) == "yes",
        source=source,
        api=client.jobs,
        declared=databricks.declared(bundle),
    )


def main(argv: Sequence[str] | None = None) -> None:
    given = list(sys.argv[1:] if argv is None else argv)
    job_main(lambda: configured(given), given)


__all__ = ["Missing", "bindings", "configured", "main"]
