"""Quoin installs against one commit of batten main until its wheels are published."""

import tomllib
from importlib.metadata import requires, version
from pathlib import Path

PROJECT = tomllib.loads(
    (Path(__file__).resolve().parents[2] / "pyproject.toml").read_text()
)


def test_every_batten_package_comes_from_the_same_commit() -> None:
    sources = PROJECT["tool"]["uv"]["sources"]
    assert set(sources) == {
        "novirhyza-batten",
        "novirhyza-batten-local",
        "novirhyza-batten-storage",
        "novirhyza-batten-tether",
    }
    (rev,) = {source["rev"] for source in sources.values()}
    assert len(rev) == 40


def test_the_installed_tether_is_the_one_batten_pins() -> None:
    declared = requires("novirhyza-batten-tether") or []
    assert f"novirhiza-tether=={version('novirhiza-tether')}" in declared


def test_the_host_and_the_agent_binding_import() -> None:
    from batten.hosting.local import LocalRuntime
    from batten.tether import AgentRuntime

    assert LocalRuntime and AgentRuntime
