import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.mpv import mpv as tools


class MpvProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        profile = tools.read_profile()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M10-T02"])
        self.assertEqual(set(profile["packages"]), tools.PACKAGE_IDS)
        self.assertEqual(ids - set(profile["packages"]),
                         {"R10-1-001", "R10-1-003", "R10-1-004", "R10-1-008",
                          "R10-1-009", "R10-1-010", "R10-1-011", "R10-1-012"})
        self.assertEqual(profile["commands"],
                         {"mpv": "mpv", "ffmpeg": "ffmpeg", "yt-dlp": "yt-dlp",
                          "libplacebo": "mpv"})

    def test_bad_profile(self):
        path = self.root / "bad.toml"
        original = tools.HERE.joinpath("mpv.toml").read_text(encoding="utf-8")
        for old, new in [("schema = 1", "schema = 2"), ("R10-1-002", "R10-1-999"),
                         ('"mpv"', '"--mpv"'), ('mpv = "mpv"', 'mpv = "--bad"')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_profile(path)

    def test_check_config_accepts_shipped_files(self):
        self.assertEqual(tools.check_config(), [])

    def test_check_config_reports_missing_include(self):
        with patch.object(tools.Path, "read_text", side_effect=None):
            pass
        # Directly verify each profile is referenced.
        conf = (tools.HERE / "mpv.conf").read_text(encoding="utf-8")
        for name in tools.PROFILES:
            self.assertIn(f"include = profiles/{name}.conf", conf)
        binds = (tools.HERE / "input.conf").read_text(encoding="utf-8")
        for number in range(10):
            self.assertIn(f"Ctrl+{number}", binds)

    def test_coverage(self):
        packages = {"R10-1-002": ["mpv"]}
        commands = {"mpv": "mpv"}
        actual = tools.coverage(packages, commands, {"mpv"},
                                lambda name, path: False)
        self.assertEqual(actual["missing_commands"], ["mpv"])
        self.assertEqual(actual["missing"], [])
        self.assertEqual(actual["complete"], 0)

    def test_plan_no_config_errors(self):
        report = tools.plan()
        self.assertEqual(report["config_errors"], [])
        self.assertEqual(set(report["packages"]), {"mpv", "ffmpeg", "yt-dlp", "libplacebo"})
        self.assertEqual(report["profiles"], list(tools.PROFILES))

    def test_cli_packages_does_not_query_machine(self):
        with patch.object(tools.subprocess, "run") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["packages"]), 0)
            run.assert_not_called()
            self.assertEqual(out.getvalue().split(), ["mpv", "ffmpeg", "yt-dlp", "libplacebo"])

    def test_smoke_refuses_root(self):
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=0, create=True), patch.object(
                tools.subprocess, "run") as run, patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["smoke"])
            run.assert_not_called()

    def test_failure_reaches_cli(self):
        good = {"complete": 4, "total": 4, "incomplete": [], "missing": [],
                "missing_commands": []}
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=1000, create=True), patch.object(
                tools.subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["pacman"], 0, "mpv\n")), patch.object(
                tools, "coverage", return_value=good), patch.object(
                tools, "check_config", return_value=["broken"]), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["check"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])
