"""Tests for Fron Hub navigation state (§14.3): history and favorites."""

import tempfile
import unittest
from pathlib import Path

from hub import nav


class HistoryTests(unittest.TestCase):
    def test_visit_and_back(self):
        history = nav.History()
        history.visit("Обзор")
        history.visit("Пакеты")
        self.assertEqual(history.back(), "Обзор")
        self.assertEqual(history.current, "Обзор")

    def test_back_empty_returns_none(self):
        history = nav.History()
        history.visit("Обзор")
        self.assertIsNone(history.back())

    def test_same_section_not_pushed(self):
        history = nav.History()
        history.visit("Обзор")
        history.visit("Обзор")
        self.assertIsNone(history.back())

    def test_bounded_stack(self):
        history = nav.History(maxlen=3)
        for name in ("A", "B", "C", "D"):
            history.visit(name)
        history.visit("E")
        self.assertEqual(history.back(), "D")
        self.assertEqual(history.back(), "C")
        self.assertEqual(history.back(), "B")
        self.assertIsNone(history.back())


class FavoritesTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "favorites.txt"

    def test_add_remove_list(self):
        fav = nav.Favorites(self.path)
        fav.add("fronctl status")
        fav.add("fronctl doctor")
        self.assertEqual(fav.list(), ["fronctl doctor", "fronctl status"])
        self.assertTrue(fav.contains("fronctl status"))
        fav.remove("fronctl status")
        self.assertFalse(fav.contains("fronctl status"))

    def test_persists_across_instances(self):
        nav.Favorites(self.path).add("fronctl status")
        reloaded = nav.Favorites(self.path)
        self.assertTrue(reloaded.contains("fronctl status"))

    def test_remove_last_deletes_file(self):
        fav = nav.Favorites(self.path)
        fav.add("fronctl status")
        fav.remove("fronctl status")
        self.assertFalse(self.path.exists())


if __name__ == "__main__":
    unittest.main()