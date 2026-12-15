import copy
import json
from pathlib import Path
import tempfile
import unittest

from installer.workstation import export_config as config


class ConfigurationTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "settings"
        self.path.write_text('TIMELINE_CREATE="yes"\nUSER="private"\nFREE_LIMIT="0.2"\n')

    @staticmethod
    def query(tool, *args):
        return {"pacman": "restic 0.18.1-1\nlocal-private 3\nfish 2/private",
                "systemctl": "enabled", "findmnt": "btrfs"}[tool]

    def test_allowlist(self):
        data = config.collect(self.query, self.path)
        self.assertNotIn("private", json.dumps(data))
        self.assertIsNone(data["packages"]["fish"])
        self.assertEqual(data["packages"]["restic"], "0.18.1-1")
        self.assertEqual(data["packages"]["zed"], "absent")
        self.assertEqual(data["snapper"]["FREE_LIMIT"], "0.2")

    def test_unknown_is_not_disabled(self):
        self.path.unlink()
        data = config.collect(lambda tool, *args: "restic 1" if tool == "pacman" else None,
                              self.path)
        for section in ("snapper", "units", "filesystems"):
            self.assertTrue(all(v is None for v in data[section].values()))
        with self.assertRaises(ValueError):
            config.collect(lambda *args: None, self.path)

    def test_no_shell_or_ambiguous_values(self):
        self.path.write_text('TIMELINE_CREATE="yes"\nTIMELINE_CREATE="no"\nFREE_LIMIT="$(id)"')
        self.assertTrue(all(v is None for v in config.snapper_options(self.path).values()))

    def test_snapper_ranges(self):
        self.path.write_text('TIMELINE_LIMIT_HOURLY="2-5"\nTIMELINE_LIMIT_DAILY="7-2"')
        options = config.snapper_options(self.path)
        self.assertEqual(options["TIMELINE_LIMIT_HOURLY"], "2-5")
        self.assertIsNone(options["TIMELINE_LIMIT_DAILY"])

    def test_exclusive_output(self):
        with self.assertRaises(FileExistsError):
            config.save(self.path, {})
        self.assertIn("TIMELINE_CREATE", self.path.read_text())

    def test_comparison(self):
        data = config.collect(self.query, self.path)
        old = copy.deepcopy(data)
        old["units"]["snapper-timeline.timer"] = "disabled"
        changed, unknown = config.compare(old, data)
        self.assertEqual(changed, ["units.snapper-timeline.timer"])
        self.assertIn("packages.fish", unknown)
        old["units"]["other"] = "private"
        with self.assertRaises(ValueError):
            config.compare(old, data)
