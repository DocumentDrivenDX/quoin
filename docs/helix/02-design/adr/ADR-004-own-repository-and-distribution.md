---
ddx:
  id: ADR-004
  type: adr
  activity: design
  authoring:
    home: repo
  links:
    - id: quoin.prd
      kind: informed_by
    - id: FEAT-018
      kind: informed_by
    - id: ADR-001
      kind: informed_by
    - id: ADR-003
      kind: informed_by
---

# ADR-004: Quoin lives in its own repository

**Status**: Accepted for the repository (owner-directed 2026-12-14, plan question C.2).
Proposed for the distribution name.

## Problem

The plan's prototype needs a home for the domain app (engagement-qa) that runs on batten wheels.
Options were a new repository, a package inside praxis-harness, or batten `examples/`
(plan C.2). The repository will be public (OR-5).

## Decision

1. We will keep Quoin in its own repository, DocumentDrivenDX/quoin.
2. The working distribution name is `novirhyza-quoin`. It is Proposed until the owner confirms
   it.
3. License MIT OR Apache-2.0, copyright Synaptiq. Fabricated fixtures only.
4. Quoin depends on batten and Tether as released wheels, never as path or git dependencies in
   a release.
5. Until batten published its wheels, the prototype took the four batten packages it uses from
   one commit of batten main. Since 2026-12-24 they come from PyPI at 0.1.0a5, pinned with `==` in
   `pyproject.toml` and with hashes in `uv.lock`; the git sources are gone. Tether comes from
   PyPI at the version batten pins.
   **Amendment proposed 2026-12-25, waiting for the owner's acceptance:** until batten publishes the code the App is
   built from, development and CI run on batten at that commit, as git sources of the four packages in `pyproject.toml`
   (the build pin); the sources go when the release exists. What this gives up: (a) the commit is fixed, but uv builds
   the four packages on the spot with the build backend their `pyproject.toml` names (`hatchling==1.33.0`), whose own
   dependencies are neither pinned nor hashed, and no hash covers the result; the App's wheels (runbook step 2) are
   built from the same commit with the same `uv build --wheel`, so that is no new exposure there, only now in
   development and CI too; (b) CI needs GitHub to fetch batten, which PyPI did not need; (c) Quoin's own wheel still
   requires `==0.1.0a5`, which outside the App resolves to the published code, not the code Quoin was tested on.

## Why We Chose This

### Over batten `examples/`
It puts domain vocabulary in batten's tree and CI, against ADR-003 refinement 4. batten proves
mechanism on its existing approval desk instead.

### Over a package inside praxis-harness
praxis-harness carries organization-specific material and history that cannot be published. A clean
repository meets OR-5 from the first commit and makes the retirement of praxis code explicit
rather than incremental edits in place.

## Consequences

**Good**: public-quality hygiene from day one; Quoin's CI runs only against released batten and
Tether wheels, which tests the public surface.

**Trade-offs**: changes that span batten and Quoin need two pull requests and a release in
between. Praxis history and its eval provenance stay in praxis-harness; copies record the source
commit (plan B.4, risk 4).

**Drift signals to watch**: a path dependency on a sibling checkout; an organization name, engagement name or
non-fabricated record in a commit.

## Open questions

- Final distribution name. `novirhyza-quoin` matches batten's `novirhyza-*` wheels; Tether ships
  as `novirhiza-tether` (different spelling).

## Sources

- batten docs/helix/plan-praxis-on-batten.md (draft): B.1, B.3, C.2.
