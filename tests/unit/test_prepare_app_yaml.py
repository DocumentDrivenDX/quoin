"""A prepared `app.yaml` cannot be produced without the authors, and holds nothing marked "fill in"."""

from __future__ import annotations

import json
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
def test_without_authors_nothing_is_written(template: str, tmp_path: Path) -> None:
    done = run(template, tmp_path)
    assert done.returncode != 0
    assert "authors" in done.stderr
    assert not (tmp_path / "app.yaml").exists()


def test_both_authors_and_no_authors_is_refused(tmp_path: Path) -> None:
    done = run(
        "app.yaml", tmp_path, "--author", "user:a@example.invalid", "--no-authors"
    )
    assert done.returncode != 0 and not (tmp_path / "app.yaml").exists()


def test_the_authors_are_written_and_nothing_marked_fill_in_is_left(
    tmp_path: Path,
) -> None:
    done = run(
        "app.yaml",
        tmp_path,
        "--author",
        "user:A@example.invalid",
        "--author",
        "user:b@example.invalid",
    )
    assert done.returncode == 0, done.stderr
    text = (tmp_path / "app.yaml").read_text()
    assert 'value: "fill in' not in text
    found = settings(tmp_path)
    assert (
        found["BATTEN_MANIFEST_AUTHORS"]
        == "user:A@example.invalid,user:b@example.invalid"
    )  # case kept
    assert found["BATTEN_ENVIRONMENT_SHA256"] == DIGEST


def test_no_authors_is_a_choice_that_says_the_stop_is_off(tmp_path: Path) -> None:
    file = tmp_path / "quoin-settings.json"
    file.write_text('{"secret_scope": "kept"}')
    done = run("app.yaml", tmp_path, "--no-authors", "--settings", str(file))
    assert done.returncode == 0
    assert "WARNING: no authors" in done.stdout
    found = settings(tmp_path)
    assert "BATTEN_MANIFEST_AUTHORS" not in found
    assert not any("NO_AUTHORS" in name for name in found)
    assert json.loads(file.read_text()) == {
        "secret_scope": "kept",
        "release_has_no_authors": True,
    }


def test_no_authors_needs_the_settings_file_to_say_it_in(tmp_path: Path) -> None:
    done = run("app.yaml", tmp_path, "--no-authors")
    assert done.returncode != 0 and "--settings" in done.stderr
    assert not (tmp_path / "app.yaml").exists()


def test_authors_take_the_statement_out_of_the_settings(tmp_path: Path) -> None:
    file = tmp_path / "quoin-settings.json"
    file.write_text('{"release_has_no_authors": true, "x": 1}')
    done = run(
        "app.yaml",
        tmp_path,
        "--author",
        "user:a@example.invalid",
        "--settings",
        str(file),
    )
    assert done.returncode == 0
    assert json.loads(file.read_text()) == {"x": 1}


@pytest.mark.parametrize(
    "entry",
    [
        "a@example.invalid",
        "user:",
        "user:" + "a" * 124,
        "user:a\x01b@example.invalid",
        "user:a b",
        "user:a,user:b",
        "fill in: user:<email>",
    ],
)
def test_an_author_is_user_colon_and_a_name(entry: str, tmp_path: Path) -> None:
    done = run("app.yaml", tmp_path, "--author", entry)
    assert done.returncode != 0 and not (tmp_path / "app.yaml").exists()


def test_a_missing_value_stops_the_script() -> None:
    template = (ROOT / "deploy/app.yaml").read_text()
    with pytest.raises(ValueError, match="ENDPOINT_NAME needs a value"):
        prepare.prepare(
            template,
            {
                "BATTEN_APP_ORIGIN": "x",
                "BATTEN_ENVIRONMENT_SHA256": DIGEST,
                "BATTEN_MANIFEST_AUTHORS": "user:a",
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
            "--no-authors",
            "--settings",
            str(tmp_path / "s.json"),
        ],
        capture_output=True,
        text=True,
    )
    assert done.returncode != 0 and "not a SHA-256" in done.stderr


def test_the_committed_templates_cannot_be_deployed_as_they_are() -> None:
    for name in ("app.yaml", "shared/app.yaml"):
        env = yaml.safe_load((ROOT / "deploy" / name).read_text())["env"]
        (value,) = [e["value"] for e in env if e["name"] == "BATTEN_MANIFEST_AUTHORS"]
        assert value.startswith("fill in: ") and "@" not in value


def test_what_the_script_writes_passes_the_start_check_and_the_template_does_not(
    tmp_path: Path,
) -> None:
    from novirhyza_quoin import authors

    file = tmp_path / "quoin-settings.json"
    run("app.yaml", tmp_path, "--author", "user:A@example.invalid")
    assert authors.check(settings(tmp_path), {}) == ["user:A@example.invalid"]
    run("app.yaml", tmp_path, "--no-authors", "--settings", str(file))
    assert authors.check(settings(tmp_path), authors.read_settings(tmp_path)) == []
    template = yaml.safe_load((ROOT / "deploy/app.yaml").read_text())["env"]
    with pytest.raises(ValueError, match="scripts/prepare_app_yaml.py"):
        authors.check({e["name"]: e.get("value", "") for e in template}, {})
