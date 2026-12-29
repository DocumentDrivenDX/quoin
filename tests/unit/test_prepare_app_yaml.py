"""A prepared `app.yaml` holds nothing marked "fill in" and names no authors (batten 0.1.0a7 takes them from its preparation)."""

from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import prepare_app_yaml as prepare  # scripts/, on the test path
import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "prepare_app_yaml.py"
DIGEST = "a" * 64
GIVEN = [
    "--origin",
    "https://app.example.invalid",
    "--digest",
    DIGEST,
    "--endpoint",
    "projects/p/branches/production/endpoints/primary",
]


def run(template: str, tmp_path: Path, *extra: str) -> subprocess.CompletedProcess[str]:
    out = tmp_path / "app.yaml"
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(ROOT / "deploy" / template),
            str(out),
            *GIVEN,
            *extra,
        ],
        capture_output=True,
        text=True,
    )


def settings(tmp_path: Path) -> dict[str, str]:
    env = yaml.safe_load((tmp_path / "app.yaml").read_text())["env"]
    return {e["name"]: e.get("value", "") for e in env}


@pytest.mark.parametrize("template", ["app.yaml", "shared/app.yaml"])
def test_nothing_marked_fill_in_is_left(template: str, tmp_path: Path) -> None:
    done = run(template, tmp_path)
    assert done.returncode == 0, done.stderr
    assert 'value: "fill in' not in (tmp_path / "app.yaml").read_text()
    assert settings(tmp_path)["BATTEN_ENVIRONMENT_SHA256"] == DIGEST


@pytest.mark.parametrize("template", ["app.yaml", "shared/app.yaml"])
def test_the_authors_are_not_an_app_setting(template: str, tmp_path: Path) -> None:
    """Batten 0.1.0a7 refuses a start that finds the variable: the authors are written into
    the environment document by batten's preparation (`--authors`, or `--no-authors`)."""
    assert "BATTEN_MANIFEST_AUTHORS" not in (ROOT / "deploy" / template).read_text()
    assert run(template, tmp_path).returncode == 0
    assert "BATTEN_MANIFEST_AUTHORS" not in settings(tmp_path)
    refused = run(template, tmp_path, "--author", "user:a@example.invalid")
    assert refused.returncode != 0  # no such option


def test_a_missing_value_stops_the_script() -> None:
    template = (ROOT / "deploy/app.yaml").read_text()
    with pytest.raises(ValueError, match="ENDPOINT_NAME needs a value"):
        prepare.prepare(
            template,
            {
                "BATTEN_APP_ORIGIN": "x",
                "BATTEN_ENVIRONMENT_SHA256": DIGEST,
            },
        )


def test_the_digest_must_be_a_sha256(tmp_path: Path) -> None:
    out = tmp_path / "app.yaml"
    args = [x if x != DIGEST else "xyz" for x in GIVEN]
    done = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            str(ROOT / "deploy/app.yaml"),
            str(out),
            *args,
        ],
        capture_output=True,
        text=True,
    )
    assert done.returncode != 0 and "not a SHA-256" in done.stderr


def test_the_committed_templates_cannot_be_deployed_as_they_are() -> None:
    for name in ("app.yaml", "shared/app.yaml"):
        env = yaml.safe_load((ROOT / "deploy" / name).read_text())["env"]
        marked = [
            e["name"] for e in env if str(e.get("value", "")).startswith("fill in")
        ]
        assert "BATTEN_APP_ORIGIN" in marked and "BATTEN_ENVIRONMENT_SHA256" in marked
