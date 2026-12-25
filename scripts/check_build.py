# /// script
# requires-python = ">=3.11"
# dependencies = ["PyYAML==6.0.3"]
# ///
"""Check ADR-003 imports and CI coverage. Run with uv run scripts/check_build.py."""

import ast
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]

# Add public entry points here as slices adopt them. Use Tether via batten.tether; its client
# types, which batten.tether does not re-export, are the one exception.
TETHER = {"tether.client", "tether.client.postgres"}
PUBLIC = TETHER | {
    "batten",
    "batten.agent",
    "batten.asgi",
    "batten.capabilities",
    "batten.contracts",
    "batten.entitlements",
    "batten.hosting",
    "batten.hosting.databricks.embedded",
    "batten.hosting.local",
    "batten.jobs",
    "batten.model",
    "batten.network.egress",
    "batten.network.egress.address",
    "batten.network.egress.https",
    "batten.notify",
    "batten.notify.memory",
    "batten.secrets",
    "batten.tables",
    "batten.tables.batch",
    "batten.tether",
    "batten.vector",
    "batten.vector.sqlite",
}


def forbidden(tree):
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules = [alias.name for alias in node.names]
        elif isinstance(node, ast.ImportFrom) and not node.level:
            modules = [node.module]
            for alias in node.names:
                if (
                    alias.name.startswith("_")
                    or alias.name == "*"
                    or node.module in {"batten", "batten.hosting"}
                ):
                    modules.append(f"{node.module}.{alias.name}")
        else:
            continue
        for module in modules:
            root = module.split(".")[0]
            if (
                root == "pydantic_ai"
                or root in {"batten", "tether"}
                and module not in PUBLIC
            ):
                yield node.lineno, module


def commands(workflow, job):
    """Only count unconditional, blocking steps on pull requests."""
    if "pull_request" not in workflow["on"]:
        return set()
    spec = workflow["jobs"].get(job, {})
    if "if" in spec or "continue-on-error" in spec:
        return set()
    return {
        step["run"].strip()
        for step in spec.get("steps", [])
        if "run" in step and "if" not in step and "continue-on-error" not in step
    }


def errors(paths, workflow):
    if "uv run scripts/check_build.py" not in commands(workflow, "check"):
        yield "missing build gate in check job"
    native = set()
    configs = set()
    for path in paths:
        if path.match("tsconfig*.json"):
            configs.add(path)
        if path.suffix != ".py":
            continue
        tree = ast.parse(path.read_bytes(), filename=str(path))
        for line, module in forbidden(tree):
            yield f"{path}:{line}: forbidden import {module}"
        if path.parts[0] == "tests" and any(
            (isinstance(node, ast.Attribute) and node.attr == "integration")
            or (isinstance(node, ast.Name) and node.id == "integration")
            for node in ast.walk(tree)
        ):
            native.add(path.parent)

    for directory in sorted(native):
        command = f"uv run pytest -m integration {directory}"
        if command not in commands(workflow, "native"):
            yield f"missing native step: {command}"
    for config in sorted(configs):
        command = f"bun run tsc --noEmit -p {config}"
        if command not in commands(workflow, "web"):
            yield f"missing web step: {command}"


if __name__ == "__main__":
    files = subprocess.check_output(
        ["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"],
        cwd=ROOT,
        text=True,
    )
    paths = [Path(name) for name in files.split("\0") if name and Path(name).is_file()]
    workflow = yaml.load(
        Path(".github/workflows/docs.yml").read_text(), Loader=yaml.BaseLoader
    )
    failures = list(errors(paths, workflow))
    if failures:
        sys.exit("\n".join(failures))
