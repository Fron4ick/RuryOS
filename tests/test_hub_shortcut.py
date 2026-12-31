"""Tests for the COSMIC global hotkey helper (§16, R16-008)."""

import tempfile
import unittest
from pathlib import Path

from hub import shortcut


class ShortcutTests(unittest.TestCase):
    def test_ron_entry_default_spawns_fron(self):
        entry = shortcut.ron_entry()
        self.assertIn("modifiers: [Super]", entry)
        self.assertIn('key: "f"', entry)
        self.assertIn('Spawn("gtk-launch io.ruryos.Fron")', entry)

    def test_ron_entry_custom_modifiers_and_key(self):
        entry = shortcut.ron_entry("fronctl status", modifiers=("Super", "Ctrl"), key="grave")
        self.assertIn("modifiers: [Super, Ctrl]", entry)
        self.assertIn('key: "grave"', entry)
        self.assertIn('Spawn("fronctl status")', entry)

    def test_fron_command_is_gtk_launch(self):
        self.assertEqual(shortcut.fron_command(), "gtk-launch io.ruryos.Fron")

    def test_availability_missing_tool(self):
        result = shortcut.availability(which=lambda name: None)
        self.assertFalse(result["available"])
        self.assertTrue(any("cosmic-config" in r for r in result["reasons"]))

    def test_availability_present_tool(self):
        result = shortcut.availability(which=lambda name: "/usr/bin/cosmic-config")
        self.assertTrue(result["available"])
        self.assertEqual(result["reasons"], [])

    def test_shortcuts_dir_under_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = shortcut.shortcuts_dir(home=tmp)
        self.assertEqual(path.name, "v1")
        self.assertIn("com.system76.CosmicSettings.Shortcuts", path.parts)


if __name__ == "__main__":
    unittest.main()