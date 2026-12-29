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


if __name__ == "__main__":
    unittest.main()