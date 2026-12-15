import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.terminal import terminal


class TerminalProfileTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.config = Path(temp.name) / "home" / ".config"
        self.profile = terminal.HERE / "terminal.toml"
        self.fish = self.config / "fish/conf.d/fron.fish"

    def test_requirements_and_executables(self):
        data = terminal.read_profile(self.profile)
        self.assertEqual(len(data["packages"]), 23)
        self.assertEqual(data["packages"]["R11-015"], ["git-delta"])
        for package, command in {"bottom": "btm", "tealdeer": "tldr",
                                 "git-delta": "delta", "ripgrep": "rg"}.items():
            self.assertEqual(data["commands"][package], command)
        with (terminal.HERE / "starship.toml").open("rb") as stream:
            self.assertIn("$git_branch", tomllib.load(stream)["format"])

    def test_reject_untrusted_package_names_and_duplicates(self):
        raw = self.profile.read_text(encoding="utf-8")
        path = self.config.parent.parent / "profile.toml"
        for old, new in (("R11-002", "R11-025"), ("fish", "--root"),
                         ('["fish"]', '["duf"]'), ('"delta"', '"rg"')):
            with self.subTest(new=new):
                path.write_text(raw.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    terminal.read_profile(path)

    def test_plan_distinguishes_packages_and_binaries_without_writing(self):
        data = terminal.read_profile(self.profile)
        packages = set(data["commands"]) | set(data["compatibility"])
        with patch.object(terminal.subprocess, "check_output", return_value="\n".join(packages - {"mise"})), \
             patch.object(terminal.shutil, "which", side_effect=lambda name: name != "delta"):
            result = terminal.plan(self.config)
        self.assertEqual(result["missing"], ["mise"])
        self.assertEqual(result["commands_missing"], ["delta"])
        self.assertEqual(set(result["files"].values()), {"create"})
        self.assertFalse(self.config.exists())
        self.assertNotIn(str(self.config), json.dumps(result))

    def test_unchanged_files_preserve_identity_and_custom_config(self):
        custom = self.config / "fish/config.fish"
        custom.parent.mkdir(parents=True)
        custom.write_bytes(b"set -g mine 1\n")
        terminal.install(self.config)
        before = [p.stat().st_mtime_ns for p in self.config.rglob("*") if p.is_file()]
        with patch.object(terminal.os, "link", side_effect=AssertionError("duplicate write")):
            terminal.install(self.config)
        self.assertEqual(before, [p.stat().st_mtime_ns for p in self.config.rglob("*") if p.is_file()])
        self.assertEqual(custom.read_bytes(), b"set -g mine 1\n")
        self.assertEqual(set(terminal.files(self.config).values()), {"current"})

    def test_conflict_blocks_all_writes(self):
        self.fish.parent.mkdir(parents=True)
        self.fish.write_bytes(b"user changes\n")
        with self.assertRaisesRegex(ValueError, "conflict"):
            terminal.install(self.config)
        self.assertEqual(self.fish.read_bytes(), b"user changes\n")
        self.assertFalse((self.config / "fish/fron/starship.toml").exists())

    def test_redirected_directories_and_relative_paths_rejected(self):
        with self.assertRaises(ValueError):
            terminal.files(Path("user"))
        redirected = self.config / "fish"
        original = Path.is_symlink
        with patch.object(Path, "is_symlink", lambda p: p == redirected or original(p)):
            with self.assertRaisesRegex(ValueError, "conflict"):
                terminal.install(self.config)
        self.assertFalse(self.config.exists())
