"""Quoin installs batten from one commit, the one the App is built from."""

import json
import re
import subprocess
import tomllib
from importlib.metadata import requires, version
from importlib.resources import files
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text())


BATTEN_PACKAGES = {
    "novirhyza-batten": "packages/batten",
    "novirhyza-batten-storage": "packages/batten-storage",
    "novirhyza-batten-tether": "packages/batten-tether",
    "novirhyza-batten-local": "packages/batten-local",
}
LOCK = tomllib.loads((ROOT / "uv.lock").read_text())


def test_every_batten_package_is_built_from_the_one_pinned_commit() -> None:
    """The build pin: the commit the App's wheels are built from (runbook step 2) and the tests run on.

    This replaces the guard that held every batten package to one published release. Tests and App
    were two different codes under the version 0.1.0a5; now `[tool.uv.sources]` is the one place that
    names the commit, and the lock and the rest of the repository must agree with it, until batten
    publishes that code.
    """
    sources = PROJECT["tool"]["uv"]["sources"]
    assert set(sources) == set(BATTEN_PACKAGES)
    revs = {name: source["rev"] for name, source in sources.items()}
    assert len(set(revs.values())) == 1, revs
    (rev,) = set(revs.values())
    assert re.fullmatch(r"[0-9a-f]{40}", rev), rev
    for name, source in sources.items():
        assert source["subdirectory"] == BATTEN_PACKAGES[name]
        assert source["git"] == "https://github.com/DocumentDrivenDX/batten"
    locked = {
        package["name"]: package["source"]["git"]
        for package in LOCK["package"]
        if package["name"] in BATTEN_PACKAGES
    }
    assert set(locked) == set(BATTEN_PACKAGES)
    for name, url in locked.items():
        assert url.endswith(
            f"?subdirectory={BATTEN_PACKAGES[name].replace('/', '%2F')}&rev={rev}#{rev}"
        ), url


def test_nothing_else_in_the_repository_names_a_batten_commit_for_the_build() -> None:
    """Dated records may cite the abbreviated commit of a past run; none may name one to build from."""
    rev = PROJECT["tool"]["uv"]["sources"]["novirhyza-batten"]["rev"]
    tracked = (
        subprocess.run(
            ["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True
        )
        .stdout.decode()
        .split("\0")
    )
    skip = {"pyproject.toml", "uv.lock", "bun.lock", "tests/unit/test_package.py"}
    found = []
    for name in filter(None, tracked):
        if name in skip or not (ROOT / name).is_file():
            continue
        try:
            text = (ROOT / name).read_text()
        except UnicodeDecodeError:
            continue
        for number, line in enumerate(text.splitlines(), 1):
            full = re.search(r"batten", line, re.I) and re.search(
                r"\b[0-9a-f]{40}\b", line
            )
            if full or re.search(r"BATTEN_COMMIT=[0-9a-f]{7}", line) or rev[:8] in line:
                found.append(f"{name}:{number}")
    assert not found, found


def test_the_constraints_are_batten_own_lock_of_the_databricks_app() -> None:
    """Third-party versions follow the pin: batten-local carries the lock its host checks the App against."""
    raw = (files("batten.hosting") / "locks" / "databricks-apps.json").read_text()
    own = set(BATTEN_PACKAGES)
    expected = {
        f"{item['name']}=={item['version']}"
        for item in json.loads(raw)["distributions"]
        if item["name"] not in own
    }
    assert set(PROJECT["tool"]["uv"]["constraint-dependencies"]) == expected


def test_every_downloaded_file_is_locked_to_a_hash() -> None:
    """uv checks a hash only when the lock file has one. Local sources are exempt, and so are the
    four batten packages: a git source is built from the commit the lock names."""
    for package in LOCK["package"]:
        if package["name"] in BATTEN_PACKAGES:
            assert "git" in package["source"], package["name"]
            continue
        downloads = [*package.get("wheels", ()), *filter(None, [package.get("sdist")])]
        assert all(item["hash"].startswith("sha256:") for item in downloads), package[
            "name"
        ]
        assert downloads or {"editable"} & set(package["source"]), package["name"]


def test_the_installed_tether_is_the_one_batten_pins() -> None:
    declared = requires("novirhyza-batten-tether") or []
    assert f"novirhiza-tether=={version('novirhiza-tether')}" in declared


def test_the_host_and_the_agent_binding_import() -> None:
    from batten.hosting.local import LocalRuntime
    from batten.tether import AgentRuntime

    assert LocalRuntime and AgentRuntime
