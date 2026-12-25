# Quoin

Quoin runs governed AI workflows for professional-services work. A person works on an engagement
through an agent; Quoin checks that they may, scopes every tool call to that engagement, and records
what happened. Workflows are declared agent workflows whose state decides which tools the agent
may use. The catalog is three general business workflows: questions over an engagement's
documents, company research, and watching public sources for a topic.

Quoin is the successor to praxis-harness ("praxis 2.0"). It is a
[Batten](https://github.com/DocumentDrivenDX/batten) application: Batten supplies the host
(identity, authorization hooks, the permission ledger, operations, stores, jobs, model access and
audit export) and Tether supplies the agent loop. Quoin supplies the domain policy and content:
engagements, exclusions, personas, workflows, prompts and evaluation suites.

**Status: prototype in progress.** The first workflow is being built on a local host; nothing is
released. The design records live in
[docs/helix](docs/helix/README.md); start with the
[product vision](docs/helix/00-discover/product-vision.md) and the
[implementation plan](docs/helix/04-build/implementation-plan.md).

The working distribution name is `novirhyza-quoin`; the final name is not decided.

## Run the prototype

It serves fabricated people, engagements and documents, and a rule-based demo model, to this
machine only. It needs [uv](https://docs.astral.sh/uv/) and [bun](https://bun.sh/).

```sh
uv sync --frozen --python 3.11
bun install --frozen-lockfile
bun run build
uv run python -m novirhyza_quoin init     # once; installs PostgreSQL data in .local/quoin
uv run python -m novirhyza_quoin serve    # http://127.0.0.1:8300/apps/quoin/
```

Close the page before you stop the server with Ctrl-C: while a page is open the server waits for
it (batten gap 7 in the [implementation plan](docs/helix/04-build/implementation-plan.md)).

To send a copy of the audit log and spans to an OpenTelemetry collector, set `BATTEN_OTLP_ENDPOINT`
(https, or http on this machine) before `serve`.

To try company research, choose "Research a company" and ask: `Research Example Industries
(example-industries.example), a private company.` It reads fabricated pages, and nothing leaves the
machine.

To try a topic watch, choose "Watch a topic", start it, and ask: `Watch for warehouse:
https://shelf-trade.example/news.xml`. Then confirm the draft.

Confirmed watches run by themselves while the server runs, at 06:00 UTC. To run them once now,
as a platform's scheduler would, stop the server and use `uv run python -m novirhyza_quoin daily`.
It prints the alerts it would send.

## Checks

With [uv](https://docs.astral.sh/uv/) installed:

```sh
uv sync --frozen --python 3.11
python3 scripts/check_docs.py
uv run scripts/check_build.py
uv run pytest
uv run pytest -m integration       # on a local PostgreSQL it starts itself
bun run test:native               # the page in a browser, after `bun run build`
```

Batten's four packages come from git at one commit, the one the App's wheels are built from, named in `pyproject.toml` (`[tool.uv.sources]`) and `uv.lock`, until batten publishes that code.

## License

Licensed under either of [Apache License 2.0](LICENSE-APACHE) or [MIT](LICENSE-MIT), at your
option. Copyright 2026 Synaptiq.
