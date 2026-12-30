"""Tests for COSMIC accent color inheritance (§14.3)."""

import tempfile
import unittest
from pathlib import Path

from hub import accent


class AccentTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)

    def test_missing_config_tool_returns_none(self):
        self.assertIsNone(accent.accent_color(home=self.home, which=lambda n: None))

    def test_missing_config_dir_returns_none(self):
        self.assertIsNone(accent.accent_color(home=self.home, which=lambda n: "/usr/bin/cosmic-config"))

    def test_finds_accent_in_appearance_ron(self):
        root = accent.config_root(home=self.home)
        root.mkdir(parents=True)
        (root / "com.system76.CosmicSettings.Appearance_v1.ron").write_text(
            "accent_color: #ff8800\n", encoding="utf-8")
        self.assertEqual(accent.accent_color(home=self.home, which=lambda n: "/usr/bin/cosmic-config"), "#ff8800")

    def test_ignores_non_appearance_files(self):
        root = accent.config_root(home=self.home)
        root.mkdir(parents=True)
        (root / "shortcuts.ron").write_text("#123456\n", encoding="utf-8")
        self.assertIsNone(accent.accent_color(home=self.home, which=lambda n: "/usr/bin/cosmic-config"))

    def test_resolve_falls_back(self):
        self.assertEqual(accent.resolve(home=self.home, which=lambda n: None), accent.FALLBACK)


if __name__ == "__main__":
    unittest.main()