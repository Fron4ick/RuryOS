import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.storage import storage
from installer.formats import formats


class StorageProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        packages = storage.read_profile()
        self.assertEqual(set(packages), storage.PACKAGE_IDS)
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            data = tomllib.load(stream)
        ids = set(data["requirements"]["M07-T02"]) | set(data["requirements"]["M07-T03"])
        self.assertTrue(set(packages) <= ids)

    def test_coverage(self):
        actual = storage.coverage({"R7-1-018": ["udisks2"]}, {"udisks2"}, lambda name, path: False)
        self.assertEqual(actual["missing_commands"], ["udisksctl"])
        self.assertEqual(actual["missing"], [])

    def test_bad_profile(self):
        path = self.root / "bad.toml"
        original = storage.PROFILE.read_text(encoding="utf-8")
        for old, new in [("schema = 1", "schema = 2"), ("R7-1-018", "R7-1-999")]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    storage.read_profile(path)

    def test_cli_packages(self):
        with patch.object(storage, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(storage.main(["packages"]), 0)
            run.assert_not_called()
            self.assertIn("udisks2", out.getvalue().split())

    def test_versions_probe_commands(self):
        calls = []

        def run(*args, **kwargs):
            calls.append((args, kwargs))
            return "exfatprogs version : 1.4.5" if args[0] == "mkfs.exfat" else ""

        storage.versions(None, run)
        self.assertEqual(calls[0][0], ("udisksctl", "dump"))
        self.assertTrue(calls[1][0][0].endswith("gvfsd"))
        self.assertEqual(calls[1][0][1], "--version")
        self.assertEqual([item[0][0] for item in calls[2:]], ["cryptsetup", "btrfs", "mkfs.exfat"])
        self.assertEqual(calls[-1][1], {"check": False})

    def test_failure_reaches_cli(self):
        total = len(storage.read_profile())
        good = {"complete": total, "total": total, "incomplete": [], "missing": [], "missing_commands": []}
        with patch.object(storage.sys, "platform", "linux"), patch.object(
                storage.os, "geteuid", return_value=1000, create=True), patch.object(
                storage, "invoke", return_value="x"), patch.object(
                storage, "coverage", return_value=good), patch.object(
                storage, "smoke", return_value={"versions": "x exit 1"}), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(storage.main(["smoke"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])


class FormatsProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        packages = formats.read_profile()
        self.assertEqual(set(packages), {"R8-018"})
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M07-T04"])
        self.assertIn("R8-018", ids)

    def test_coverage(self):
        actual = formats.coverage({"R8-018": ["7zip"]}, {"7zip"}, lambda name, path: False)
        self.assertEqual(actual["missing_commands"], ["7z"])

    def test_bad_profile(self):
        path = self.root / "bad.toml"
        original = formats.PROFILE.read_text(encoding="utf-8")
        for old, new in [("schema = 1", "schema = 2"), ("R8-018", "R8-999")]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    formats.read_profile(path)

    def test_cli_packages(self):
        with patch.object(formats, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(formats.main(["packages"]), 0)
            run.assert_not_called()
            self.assertIn("ffmpeg", out.getvalue().split())
