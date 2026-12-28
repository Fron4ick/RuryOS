import io
import json
import unittest
from unittest.mock import patch

from hub import integration as tools


class HubIntegrationTests(unittest.TestCase):
    def test_desktop_entry_valid(self):
        self.assertEqual(tools.check_desktop_entry(), [])

    def test_metainfo_valid(self):
        self.assertEqual(tools.check_metainfo(), [])

    def test_pkgbuild_valid(self):
        self.assertEqual(tools.check_pkgbuild(), [])

    def test_icon_valid(self):
        self.assertEqual(tools.check_icon(), [])

    def test_desktop_name_matches_spec(self):
        text = (tools.HERE / "io.ruryos.Fron.desktop").read_text(encoding="utf-8")
        self.assertIn("Name=Fron Hub", text)

    def test_cli_check_passes(self):
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["check"]), 0)
            self.assertTrue(json.loads(out.getvalue())["ok"])

    def test_pkgbuild_covers_all_shipped_sources(self):
        self.assertEqual(tools.check_package_files(), [])
        with patch.object(tools, "check_package_files", return_value=["missing"]):
            self.assertIn("missing", tools.check_package_files())
