"""Quoin installs batten from one published release."""

import re
import tomllib
from importlib.metadata import requires, version
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PROJECT = tomllib.loads((ROOT / "pyproject.toml").read_text())


def test_every_batten_package_is_pinned_to_one_published_release() -> None:
    assert "sources" not in PROJECT["tool"]["uv"]
    pins = set(
        re.findall(r"novirhyza-batten[\w-]*(?:\[[^\]]*\])?==([\w.]+)", str(PROJECT))
    )
    assert pins == {"0.1.0a5"}
    locked = {
        package["name"]: package["version"]
        for package in tomllib.loads((ROOT / "uv.lock").read_text())["package"]
        if package["name"].startswith("novirhyza-batten")
    }
    assert set(locked.values()) == {"0.1.0a5"}


def test_every_downloaded_file_is_locked_to_a_hash() -> None:
    """uv checks a hash only when the lock file has one. Local sources are exempt."""
    for package in tomllib.loads((ROOT / "uv.lock").read_text())["package"]:
        files = [*package.get("wheels", ()), *filter(None, [package.get("sdist")])]
        assert all(file["hash"].startswith("sha256:") for file in files), package[
            "name"
        ]
        assert files or {"editable"} & set(package["source"]), package["name"]


def test_the_installed_tether_is_the_one_batten_pins() -> None:
    declared = requires("novirhyza-batten-tether") or []
    assert f"novirhiza-tether=={version('novirhiza-tether')}" in declared


def test_the_host_and_the_agent_binding_import() -> None:
    from batten.hosting.local import LocalRuntime
    from batten.tether import AgentRuntime

    assert LocalRuntime and AgentRuntime
