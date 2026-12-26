import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.devtools import javascript as tools


class JavaScriptProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        system, tools_profile = tools.read_profile()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M09-T06"])
        covered = set(system) | set(tools_profile)
        self.assertEqual(covered, {f"R12-6-{n:03}" for n in range(2, 13)})
        self.assertEqual(ids - covered, {"R12-6-001", "R12-6-013"})

    def test_command_override(self):
        system = {"R12-6-002": ["nodejs"], "R12-6-006": ["typescript"]}
        actual = tools.coverage(system, {}, {"nodejs", "typescript"},
                                lambda name, path: name not in ("node", "tsc"))
        self.assertEqual(actual["missing_commands"], ["node", "tsc"])
        self.assertEqual(actual["missing"], [])

    def test_bad_package_profile(self):
        path = self.root / "bad.toml"
        original = tools.PROFILE.read_text(encoding="utf-8")
        for old, new in [("R12-6-002", "R12-6-999"), ("R12-6-010", "R12-6-999"),
                         ('"nodejs"', '"--nodejs"'), ('"vite"', '"playwright"'),
                         ('["nodejs"]', '[]')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_profile(path)

    def test_tools_reported_through_manager(self):
        system = {"R12-6-002": ["nodejs"]}
        tools_profile = {"R12-6-010": ["vite"]}
        actual = tools.coverage(system, tools_profile, {"nodejs"}, lambda name, path: True)
        self.assertEqual(actual["tools"], ["vite"])
        self.assertEqual(actual["manager"], "pnpm")
        self.assertEqual(actual["complete"], 1)

    def test_cli_packages_does_not_query_machine(self):
        with patch.object(tools, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["packages"]), 0)
            run.assert_not_called()
            lines = out.getvalue().splitlines()
            self.assertEqual(lines[0], "system: nodejs npm pnpm bun typescript biome eslint prettier chromium")
            self.assertEqual(lines[1], "pnpm: vite playwright")

    def test_smoke_refuses_root(self):
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=0, create=True), patch.object(
                tools, "invoke") as run, patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["smoke"])
            run.assert_not_called()

    def test_isolated_environment(self):
        with patch.dict(tools.os.environ, {"NODE_OPTIONS": "--inspect", "NPM_TOKEN": "secret"}), patch.object(
                tools.subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["node"], 0, "ok\n")) as run:
            self.assertEqual(tools.invoke(self.root, "node", "--version"), "ok")
        args = run.call_args.kwargs
        self.assertEqual(args["env"]["HOME"], str(self.root))
        self.assertNotIn("NODE_OPTIONS", args["env"])
        self.assertNotIn("NPM_TOKEN", args["env"])
        self.assertEqual(args["cwd"], self.root)

    def test_independent_checks_and_sanitized_error(self):
        def failing(project, run):
            raise subprocess.CalledProcessError(1, ["tsc", "secret"], stderr="private")

        def passing(project, run):
            self.assertTrue(project.is_dir())

        results = tools.smoke(self.root, checks=[failing, passing])
        self.assertEqual(results, {"failing": "tsc exit 1", "passing": "ok"})

    def test_failure_reaches_cli(self):
        good = {"complete": 9, "total": 9, "incomplete": [], "missing": [],
                "missing_commands": [], "tools": [], "manager": "pnpm"}
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=1000, create=True), patch.object(
                tools, "invoke", return_value="nodejs"), patch.object(
                tools, "coverage", return_value=good), patch.object(
                tools, "smoke", return_value={"runtime": "node exit 1"}), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["smoke"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])
