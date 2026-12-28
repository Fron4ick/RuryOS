import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.devtools import neural as tools


class NeuralProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        packages = tools.read_profile()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M13-T01"])
        self.assertEqual(set(packages), tools.PACKAGE_IDS)
        self.assertEqual(ids - set(packages),
                         {"R13-001", "R13-006", "R13-009", "R13-010", "R13-011",
                          "R13-012", "R13-013", "R13-014", "R13-015", "R13-016",
                          "R13-017", "R13-018"})

    def test_coverage_missing_command(self):
        packages = {"R13-002": ["cuda"]}
        actual = tools.coverage(packages, {"cuda"}, lambda name, path: False)
        self.assertEqual(actual["missing_commands"], ["nvcc"])
        self.assertEqual(actual["missing"], [])
        self.assertEqual(actual["complete"], 0)

    def test_library_packages_checked_by_presence(self):
        packages = {"R13-003": ["python-pytorch-cuda"]}
        actual = tools.coverage(packages, {"python-pytorch-cuda"}, lambda name, path: True)
        self.assertEqual(actual["missing_commands"], [])
        self.assertEqual(actual["complete"], 1)

    def test_bad_profile(self):
        path = self.root / "bad.toml"
        original = tools.PROFILE.read_text(encoding="utf-8")
        for old, new in [("schema = 1", "schema = 2"), ("R13-002", "R13-999"),
                         ('"cuda"', '"--cuda"')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_profile(path)

    def test_cli_packages_does_not_query_machine(self):
        with patch.object(tools, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["packages"]), 0)
            run.assert_not_called()
            self.assertEqual(out.getvalue().split(),
                             ["cuda", "python-pytorch-cuda", "python-cupy", "llama-cpp",
                              "python-onnxruntime-cuda", "vulkan-tools"])

    def test_smoke_refuses_root(self):
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=0, create=True), patch.object(
                tools, "invoke") as run, patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["smoke"])
            run.assert_not_called()

    def test_failure_reaches_cli(self):
        total = len(tools.read_profile())
        good = {"complete": total, "total": total, "incomplete": [], "missing": [],
                "missing_commands": []}
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=1000, create=True), patch.object(
                tools, "invoke", return_value="x"), patch.object(
                tools, "coverage", return_value=good), patch.object(
                tools, "smoke", return_value={"versions": "nvcc exit 1"}), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["smoke"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])
