"""Tests for Fron Hub context help (§16, R16-009) and first-login welcome (§16, R16-012)."""

import tempfile
import unittest
from pathlib import Path

from hub import help as help_text
from hub import welcome

ROOT = Path(__file__).resolve().parents[1]


class HelpTests(unittest.TestCase):
    def test_every_nav_section_has_help(self):
        for section in help_text.SECTIONS:
            with self.subTest(section=section):
                self.assertTrue(help_text.covers(section))
                self.assertIn(section, help_text.title(section))

    def test_text_is_selectable_plain_lines(self):
        text = help_text.text_for("Снимки")
        self.assertIn("Snapper", text)
        self.assertTrue(text.startswith("• "))

    def test_unknown_section_falls_back(self):
        self.assertIn("недоступна", help_text.text_for("Нет такого раздела"))
        self.assertEqual(help_text.title("Нет такого раздела"), "Справка")

    def test_english_text(self):
        text = help_text.text_for("Снимки", lang="en")
        self.assertIn("Btrfs root subvolume", text)
        self.assertNotIn("Снимки корневого", text)

    def test_english_title(self):
        self.assertEqual(help_text.title("Пакеты", lang="en"), "Help · Packages")
        self.assertEqual(help_text.title("Снимки", lang="en"), "Help · Snapshots")


class WelcomeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name)

    def test_should_show_until_marked(self):
        self.assertTrue(welcome.should_show(home=self.home))
        welcome.mark_shown(home=self.home)
        self.assertFalse(welcome.should_show(home=self.home))

    def test_marker_is_under_ruryos_config(self):
        path = welcome.mark_shown(home=self.home)
        self.assertTrue(path.is_file())
        self.assertIn("ruryos", path.parts)
        self.assertEqual(path.name, welcome.MARKER_NAME)

    def test_guide_lists_all_sections(self):
        text = welcome.guide_text()
        for section in ("Обзор", "Помощник", "Снимки", "Диагностика"):
            self.assertIn(section, text)

    def test_build_welcome_without_doctor(self):
        text = welcome.build_welcome(1853, {"Приложения": ["a", "b"]}, "")
        self.assertIn("Добро пожаловать", text)
        self.assertIn("1853", text)
        self.assertIn("Приложения: 2", text)
        self.assertIn("Диагностика ещё не выполнялась", text)

    def test_build_welcome_with_doctor(self):
        text = welcome.build_welcome(10, {}, "проверок пройдено 7/8")
        self.assertIn("проверок пройдено 7/8", text)

    def test_guide_english(self):
        text = welcome.guide_text(lang="en")
        self.assertIn("Overview", text)
        self.assertNotIn("Обзор", text)

    def test_welcome_english(self):
        text = welcome.build_welcome(10, {}, "", lang="en")
        self.assertIn("Welcome to Fron Hub", text)
        self.assertIn("Panel sections", text)


if __name__ == "__main__":
    unittest.main()
