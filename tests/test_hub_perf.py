"""Tests for §14.6 Fron Hub performance targets."""

import unittest
from pathlib import Path

from hub import perf
from hub.assistant import config as assistant_config
from hub.assistant.rag import LocalIndex


ROOT = Path(__file__).resolve().parents[1]


class PerformanceTargetTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.index = LocalIndex(ROOT)

    def test_doc_search_within_target(self):
        measurement = perf.search_latency(self.index, "обновление системы снимок btrfs")
        # §14.6: local documentation search up to 100 ms. A 2x ceiling absorbs
        # machine load while still catching order-of-magnitude regressions.
        self.assertLessEqual(measurement["median_ms"], perf.TARGETS["doc_search_ms"] * 2)
        self.assertLessEqual(measurement["max_ms"], perf.TARGETS["doc_search_ms"] * 5)

    def test_meets_doc_search_reports_true_within_ceiling(self):
        measurement = perf.search_latency(self.index, "mpv аппаратное декодирование")
        self.assertTrue(perf.meets_doc_search(measurement, ceiling_ms=500))

    def test_offline_first_default(self):
        self.assertTrue(perf.offline_first(assistant_config.default_config()))

    def test_no_daemon_in_pkgbuild(self):
        pkgbuild = (ROOT / "hub" / "PKGBUILD").read_text(encoding="utf-8")
        self.assertTrue(perf.no_daemon(pkgbuild))


if __name__ == "__main__":
    unittest.main()