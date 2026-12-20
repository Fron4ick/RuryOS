import json
from pathlib import Path
import tempfile
import unittest

from hub import monitor


class MonitorTests(unittest.TestCase):
    def test_guest_time_not_counted_twice(self):
        totals = monitor.cpu("cpu  10 0 10 50 10 10 0 10 3 0")
        self.assertEqual(totals, (100, 60))
        self.assertIsNone(monitor.load(None, totals))
        self.assertIsNone(monitor.load(totals, totals))
        self.assertEqual(monitor.load(totals, (200, 125)), 35)

    def test_private_data_not_exported(self):
        raw = {"checks": {"limine_access": None, "drm_driver": False},
               "missing": ["personal"], "location": "personal"}
        report = monitor.decode(raw, False)
        self.assertIsNone(report["checks"]["limine_access"])
        self.assertFalse(report["checks"]["profile"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / monitor.export(report, Path(tmp))
            self.assertNotIn("personal", path.read_text())
            self.assertEqual(json.loads(path.read_text()), report)

    def test_invalid_results(self):
        for invalid in ({}, {"drm_driver": 1}, {"unknown": True}):
            with self.assertRaises(ValueError):
                monitor.decode({"checks": invalid}, True)
