# Quoin

Quoin runs governed AI workflows for professional-services work. A person works on a matter
through an agent; Quoin checks that they may, scopes every tool call to that matter, and records
what happened. Workflows are plug-ins.

Quoin is the successor to praxis-harness ("praxis 2.0"). It is a
[Batten](https://github.com/DocumentDrivenDX/batten) application: Batten supplies the host
(identity, authorization ports, the permission ledger, operations, stores, jobs, model access and
audit export) and Tether supplies the agent loop. Quoin supplies the domain policy and content:
matters, ethical walls, personas, workflows, prompts and evaluation suites.

**Status: design only.** Nothing is built. The design records live in
[docs/helix](docs/helix/README.md); start with the
[product vision](docs/helix/00-discover/product-vision.md) and the
[implementation plan](docs/helix/04-build/implementation-plan.md).

The working distribution name is `novirhyza-quoin`; the final name is not decided.

## Checks

```sh
python3 scripts/check_docs.py
```

## License

Licensed under either of [Apache License 2.0](LICENSE-APACHE) or [MIT](LICENSE-MIT), at your
option. Copyright 2026 Synaptiq.
