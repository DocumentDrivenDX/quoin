"""Negative controls for the pre-feature build gate."""

import ast
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from contextlib import chdir

from check_build import GATE_COMMAND, SUITE_COMMAND, errors, forbidden


class BuildGate(unittest.TestCase):
    def test_imports(self):
        for statement in (
            "import os, pydantic_ai as ai",
            "from tether.internal import loop",
            "import tether",
            "from tether.client._composition import Client",
            "from tether.client import _composition",
            "import batten.contracts._impl",
            "from batten import _private",
            "from batten import internal",
            "def f():\n    from batten.internal import host",
        ):
            with self.subTest(statement=statement):
                self.assertTrue(list(forbidden(ast.parse(statement))))
        for statement in (
            "from batten.tether import Workflow",
            "from tether.client import ModelRequest",
        ):
            with self.subTest(statement=statement):
                self.assertFalse(list(forbidden(ast.parse(statement))))

    def test_unlisted_files_fail_until_wired(self):
        with TemporaryDirectory() as directory, chdir(directory):
            test = Path("tests/access/test_rows.py")
            test.parent.mkdir(parents=True)
            test.write_text("pytestmark = pytest.mark.integration")
            config = Path("tsconfig.app.json")
            check = {"steps": [{"run": "uv run scripts/check_build.py"}]}
            workflow = {"on": ["pull_request"], "jobs": {"check": check}}
            paths = [test, config]
            self.assertEqual(len(list(errors(paths, workflow))), 3)
            workflow["jobs"] = {
                "check": check,
                "native-suite": {
                    "strategy": {"matrix": {"suite": ["access"]}},
                    "steps": [{"run": SUITE_COMMAND}],
                },
                "native": {
                    "needs": "native-suite",
                    "if": "${{ always() }}",
                    "steps": [{"run": GATE_COMMAND}],
                },
                "web": {
                    "steps": [{"run": "bun run tsc --noEmit -p tsconfig.app.json"}]
                },
            }
            self.assertEqual(list(errors(paths, workflow)), [])
            workflow["jobs"]["native-suite"]["if"] = "false"
            self.assertEqual(len(list(errors(paths, workflow))), 1)
            del workflow["jobs"]["native-suite"]["if"]
            workflow["jobs"]["native"]["if"] = "${{ success() }}"
            self.assertEqual(len(list(errors(paths, workflow))), 1)
            workflow["jobs"]["native"]["if"] = "${{ always() }}"
            workflow["jobs"]["native-suite"]["strategy"]["matrix"]["suite"] = ["x"]
            self.assertEqual(len(list(errors(paths, workflow))), 1)


if __name__ == "__main__":
    unittest.main()
