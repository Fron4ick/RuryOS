import unittest

from hub.monitor import review_updates
from installer.recovery.update_check import CRITICAL


class ReviewTests(unittest.TestCase):
    def test_priority_and_versions(self):
        items = ["firefox 1 -> 2", "linux-cachyos 1 -> 2", "demo 1:1 -> 2:1 [ignored]"]
        result = review_updates(items, CRITICAL, {"linux-cachyos", "firefox"})
        self.assertEqual(list(result.values()), [[items[1]], [items[0]], [items[2]]])

    def test_unknown_format(self):
        with self.assertRaises(ValueError):
            review_updates(["sync failed"], CRITICAL, set())

    def test_empty(self):
        self.assertFalse(any(review_updates([], CRITICAL, set()).values()))
