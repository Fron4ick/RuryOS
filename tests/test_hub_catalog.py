"""Tests for the Fron Hub catalog module (§14.4, §17)."""

import unittest

from hub import catalog


class ReserveCatalogTests(unittest.TestCase):
    def test_reserve_cards_count(self):
        self.assertEqual(len(catalog.reserve_cards()), 23)

    def test_reserve_cards_sorted_by_name(self):
        names = [card["name"] for _, card in catalog.reserve_cards()]
        self.assertEqual(names, sorted(names, key=str.casefold))

    def test_format_card_has_fields(self):
        _, card = catalog.reserve_cards()[0]
        text = catalog.format_card(card)
        self.assertIn(card["name"], text)
        self.assertIn("Установка:", text)
        self.assertIn("Удаление:", text)

    def test_format_reserve_lists_all(self):
        text = catalog.format_reserve()
        self.assertIn("KDE Plasma", text)
        self.assertIn("Niri", text)
        self.assertIn("Hyprland", text)

    def test_format_reserve_filter(self):
        text = catalog.format_reserve("niri")
        self.assertIn("Niri", text)
        self.assertNotIn("KDE Plasma", text)

    def test_format_reserve_empty_when_no_match(self):
        self.assertEqual(catalog.format_reserve("неттакогоинструмента"), "")


class WikiCatalogTests(unittest.TestCase):
    def test_wiki_topics_group_sources(self):
        topics = catalog.wiki_topics()
        self.assertIn("CachyOS", topics)
        self.assertIn("COSMIC", topics)
        self.assertIn("Восстановление", topics)

    def test_format_wiki_lists_sources(self):
        text = catalog.format_wiki()
        self.assertIn("CachyOS", text)
        self.assertIn("https://wiki.archlinux.org/", text)

    def test_format_wiki_filter(self):
        text = catalog.format_wiki("ghostty")
        self.assertIn("Терминал", text)
        self.assertNotIn("CachyOS", text)

    def test_format_wiki_empty_when_no_match(self):
        self.assertEqual(catalog.format_wiki("неттакойтемы"), "")


class MultimediaCatalogTests(unittest.TestCase):
    def test_format_multimedia_lists_profiles(self):
        text = catalog.format_multimedia()
        self.assertIn("Профили изображения", text)
        self.assertIn("Native", text)
        self.assertIn("Anime", text)
        self.assertIn("HDR", text)

    def test_format_multimedia_lists_scripts_and_codecs(self):
        text = catalog.format_multimedia()
        self.assertIn("uosc", text)
        self.assertIn("thumbfast", text)
        self.assertIn("ffmpeg", text)

    def test_format_multimedia_filter(self):
        text = catalog.format_multimedia("anime")
        self.assertIn("Anime", text)
        self.assertNotIn("Native", text)

    def test_format_multimedia_empty_when_no_match(self):
        self.assertEqual(catalog.format_multimedia("неттакого"), "")


if __name__ == "__main__":
    unittest.main()