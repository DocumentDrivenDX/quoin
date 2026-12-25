# Working in Quoin

Quoin is praxis 2.0: governed AI workflows for professional-services work, built as a Batten
application with Tether as the agent loop. Code is in `src/novirhyza_quoin`, tests in `tests/`.

- Design records follow HELIX under `docs/helix/` (marker `.helix.yml`). Keep `ddx` frontmatter
  (`id`, `type`, `activity`, `authoring`, `links`) intact; put status in the body
  (`**Status**: ...`). Link only to ids that exist in this repository; cite Batten and Tether
  records as plain text ("batten CONTRACT-033"), never as `ddx.links`. Cite only adopted batten
  records, ROADMAP items or the batten feature requests in the architecture's dependency register
  (BFR-nn); a Quoin need with none of these is either a new feature request or Quoin code.
- Ownership boundary (ADR-003): mechanism another application would reuse belongs in Batten (host) or
  Tether (agent); Quoin owns domain policy and content. Do not build a second agent loop, host,
  queue, packaging path or identity layer here.
- Workflows are general business workflows declared as batten CONTRACT-033 agent workflows
  (states with `when` facts, a tool subset and a prompt section each). Keep industry-specific
  workflows, vocabulary and examples out of this repository (OR-7).
- Every feature spec traces to a praxis capability (`CAP-*` in the praxis inventory) or an owner
  requirement (`OR-*` in the PRD). Keep the parity matrix (SD-001) in step.
- Checks, all run by CI: `python3 scripts/check_docs.py` (links, ids, frontmatter, traceability),
  `uv run scripts/check_build.py` (imports; every integration test directory and TypeScript config
  has a CI step), `uv run ruff check src tests`, `uv run ty check`, `uv run pytest`,
  `uv run pytest -m integration`, and for the page (`web/`, tests in `tests/web`) `bun run build` then
  `bun run test:native`.
- Batten comes from git at one commit, the build pin: the `rev` of the four `[tool.uv.sources]` in `pyproject.toml` (also `uv.lock`, and the `constraint-dependencies`, which copy batten's own lock). Move the `rev` once, run `uv lock`, regenerate the constraints; `tests/unit/test_package.py` checks that they agree. The App does not use them: it installs the `requirements.txt` that batten's `prepare_databricks_app.py --wheels` writes (batten ADR-024).
- Fabricated data only. No client, organization or personal names, credentials or operational data:
  the repository will be published. MIT OR Apache-2.0, Copyright Synaptiq.
- praxis-harness is reference material only; do not copy its handling banners, organization-specific text or
  industry vocabulary.
- Do not commit evidence, receipts or verification JSON.
