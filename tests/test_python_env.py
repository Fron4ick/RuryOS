import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.devtools import python as tools


class PythonProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        system, tools_profile = tools.read_profile()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M09-T02"])
        covered = set(system) | set(tools_profile)
        self.assertEqual(covered, {f"R12-2-{n:03}" for n in range(2, 15)})
        self.assertEqual(ids - covered, {f"R12-2-{n:03}" for n in [1] + list(range(15, 24))})
        self.assertEqual(tools.SYSTEM_IDS, {"R12-2-002"})
        self.assertEqual(tools.TOOL_IDS, {f"R12-2-{n:03}" for n in range(3, 15)})
        self.assertEqual({pkg for row in tools_profile.values() for pkg in row},
                         {"ruff", "polars", "pyright", "pytest", "jupyterlab", "numpy",
                          "matplotlib", "pandas", "scipy", "fastapi", "flask", "torch"})

    def test_bad_package_profile(self):
        path = self.root / "bad.toml"
        original = tools.PROFILE.read_text(encoding="utf-8")
        for old, new in [("R12-2-002", "R12-2-999"), ("R12-2-003", "R12-2-999"),
                         ('"uv"', '"--uv"'), ('"ruff"', '"numpy"'),
                         ('["uv"]', '[]')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_profile(path)

    def test_installed_system_package_with_missing_program(self):
        system = {"R12-2-002": ["uv"]}
        tools_profile = {"R12-2-003": ["ruff"]}
        actual = tools.coverage(system, tools_profile, {"uv"},
                                lambda name, path: False)
        self.assertEqual(actual["missing_commands"], ["uv"])
        self.assertEqual(actual["missing"], [])
        self.assertEqual(actual["complete"], 0)

    def test_tools_reported_through_manager(self):
        system = {"R12-2-002": ["uv"]}
        tools_profile = {"R12-2-003": ["ruff"], "R12-2-004": ["polars"]}
        actual = tools.coverage(system, tools_profile, {"uv"}, lambda name, path: True)
        self.assertEqual(actual["tools"], ["ruff", "polars"])
        self.assertEqual(actual["manager"], "uv")
        self.assertEqual(actual["complete"], 1)
        self.assertEqual(actual["incomplete"], [])

    def test_cli_packages_does_not_query_machine(self):
        with patch.object(tools, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["packages"]), 0)
            run.assert_not_called()
            lines = out.getvalue().splitlines()
            self.assertEqual(lines[0], "system: uv")
            self.assertEqual(lines[1],
                             "uv: ruff polars pyright pytest jupyterlab numpy matplotlib"
                             " pandas scipy fastapi flask torch")

    def test_smoke_refuses_root(self):
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=0, create=True), patch.object(
                tools, "invoke") as run, patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["smoke"])
            run.assert_not_called()

    def test_isolated_environment(self):
        with patch.dict(tools.os.environ, {"PIP_TARGET": "other", "UV_PYTHON": "global"}), patch.object(
                tools.subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["uv"], 0, "ok\n")) as run:
            self.assertEqual(tools.invoke(self.root, "uv", "--version"), "ok")
        args = run.call_args.kwargs
        self.assertEqual(args["env"]["HOME"], str(self.root))
        self.assertEqual(args["env"]["PYTHONNOUSERSITE"], "1")
        self.assertNotIn("PIP_TARGET", args["env"])
        self.assertNotIn("UV_PYTHON", args["env"])
        self.assertEqual(args["cwd"], self.root)
        self.assertTrue(args["check"])
        self.assertEqual(args["stdin"], subprocess.DEVNULL)

    def test_independent_checks_and_sanitized_error(self):
        def failing(project, run):
            raise subprocess.CalledProcessError(1, ["uvx", "secret"], stderr="private")

        def passing(project, run):
            self.assertEqual(project.parent, self.root)
            self.assertTrue(project.is_dir())

        results = tools.smoke(self.root, checks=[failing, passing])
        self.assertEqual(results, {"failing": "uvx exit 1", "passing": "ok"})

    def test_failure_reaches_cli(self):
        good = {"complete": 1, "total": 1, "incomplete": [], "missing": [],
                "missing_commands": [], "tools": [], "manager": "uv"}
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=1000, create=True), patch.object(
                tools, "invoke", return_value="uv"), patch.object(
                tools, "coverage", return_value=good), patch.object(
                tools, "smoke", return_value={"manager_self": "uv exit 1"}), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["smoke"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])
