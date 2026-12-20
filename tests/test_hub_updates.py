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


class HistoryTests(unittest.TestCase):
    def test_last_transaction(self):
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from hub.history import last_transaction
        with TemporaryDirectory() as folder:
            path = Path(folder) / "pacman.log"
            self.assertIsNone(last_transaction(path))
            prefix = "[2026-12-20T21:00:00+0500] [ALPM] "
            events = ["transaction started", "removed old (1)", "transaction completed",
                      "transaction started", "upgraded linux-cachyos (1 -> 2)", "warning: ignored"]
            path.write_text("".join(prefix + event + chr(10) for event in events))
            result = last_transaction(path)
            self.assertFalse(result["done"])
            self.assertEqual(result["changes"], [("upgraded", "linux-cachyos", "1 -> 2")])
            with path.open("a") as stream:
                stream.write(prefix + "transaction completed" + chr(10))
            self.assertTrue(last_transaction(path)["done"])
