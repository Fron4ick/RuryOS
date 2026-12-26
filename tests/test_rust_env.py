import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.devtools import rust as tools


class RustProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        system, toolchain = tools.read_profile()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M09-T03"])
        covered = set(system) | set(toolchain)
        self.assertEqual(covered, {f"R12-3-{n:03}" for n in range(2, 14)})
        self.assertEqual(ids - covered, {f"R12-3-{n:03}" for n in (1, 14, 15)})
        self.assertEqual(tools.SYSTEM_IDS, {f"R12-3-{n:03}" for n in (2, 7, 8, 9, 10, 11, 12, 13)})
        self.assertEqual(tools.TOOLCHAIN_IDS, {f"R12-3-{n:03}" for n in range(3, 7)})

    def test_bad_package_profile(self):
        path = self.root / "bad.toml"
        original = tools.PROFILE.read_text(encoding="utf-8")
        for old, new in [("R12-3-002", "R12-3-999"), ("R12-3-003", "R12-3-999"),
                         ('"rustup"', '"--rustup"'), ('"stable"', '"cargo"'),
                         ('["rustup"]', '[]')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_profile(path)

    def test_installed_system_package_with_missing_program(self):
        system = {"R12-3-002": ["rustup"]}
        toolchain = {"R12-3-003": ["stable"]}
        actual = tools.coverage(system, toolchain, {"rustup"}, lambda name, path: False)
        self.assertEqual(actual["missing_commands"], ["rustup"])
        self.assertEqual(actual["missing"], [])
        self.assertEqual(actual["complete"], 0)

    def test_toolchain_reported_through_manager(self):
        system = {"R12-3-002": ["rustup"]}
        toolchain = {"R12-3-003": ["stable"], "R12-3-004": ["cargo"]}
        actual = tools.coverage(system, toolchain, {"rustup"}, lambda name, path: True)
        self.assertEqual(actual["toolchain"], ["stable", "cargo"])
        self.assertEqual(actual["manager"], "rustup")
        self.assertEqual(actual["complete"], 1)

    def test_cli_packages_does_not_query_machine(self):
        with patch.object(tools, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["packages"]), 0)
            run.assert_not_called()
            lines = out.getvalue().splitlines()
            self.assertEqual(lines[0], "system: rustup rust-analyzer cargo-nextest cargo-watch "
                                       "cargo-audit cargo-deny sccache mold")
            self.assertEqual(lines[1], "rustup: stable cargo rustfmt clippy")

    def test_smoke_refuses_root(self):
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=0, create=True), patch.object(
                tools, "invoke") as run, patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["smoke"])
            run.assert_not_called()

    def test_isolated_environment(self):
        with patch.dict(tools.os.environ, {"CARGO_HOME": "/other", "RUSTUP_HOME": "/other"}), patch.object(
                tools.subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["cargo"], 0, "ok\n")) as run:
            self.assertEqual(tools.invoke(self.root, "cargo", "--version"), "ok")
        args = run.call_args.kwargs
        self.assertEqual(args["env"]["HOME"], str(self.root))
        self.assertEqual(args["env"]["CARGO_HOME"], str(self.root / "cargo"))
        self.assertEqual(args["env"]["RUSTUP_HOME"], str(self.root / "rustup"))
        self.assertEqual(args["cwd"], self.root)

    def test_independent_checks_and_sanitized_error(self):
        def failing(project, run):
            raise subprocess.CalledProcessError(1, ["cargo", "secret"], stderr="private")

        def passing(project, run):
            self.assertTrue(project.is_dir())

        results = tools.smoke(self.root, checks=[failing, passing])
        self.assertEqual(results, {"failing": "cargo exit 1", "passing": "ok"})

    def test_failure_reaches_cli(self):
        good = {"complete": 8, "total": 8, "incomplete": [], "missing": [],
                "missing_commands": [], "toolchain": [], "manager": "rustup"}
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=1000, create=True), patch.object(
                tools, "invoke", return_value="rustup"), patch.object(
                tools, "coverage", return_value=good), patch.object(
                tools, "smoke", return_value={"project": "cargo exit 1"}), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["smoke"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])
