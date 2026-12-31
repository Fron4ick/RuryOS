"""Tests for §14.3 Russian/English localization coverage."""

import re
import unittest

from hub import i18n, nav


CYRILLIC = re.compile(r"[А-Яа-яЁё]")


class I18nTests(unittest.TestCase):
    def test_all_section_names_have_english(self):
        for name in nav.SECTIONS:
            translated = i18n.tr(name, "en")
            self.assertFalse(CYRILLIC.search(translated),
                             f"section {name!r} leaks Russian: {translated!r}")

    def test_section_names_are_unique(self):
        self.assertEqual(len(nav.SECTIONS), len(set(nav.SECTIONS)))

    def test_russian_is_identity(self):
        for name in nav.SECTIONS:
            self.assertEqual(i18n.tr(name, "ru"), name)

    def test_spot_check_catalog_translations(self):
        self.assertEqual(i18n.tr("Обзор", "en"), "Overview")
        self.assertEqual(i18n.tr("Производительность", "en"), "Performance")
        self.assertEqual(i18n.tr("Экспериментальные", "en"), "Experimental")


if __name__ == "__main__":
    unittest.main()