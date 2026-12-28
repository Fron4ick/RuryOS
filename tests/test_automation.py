"""Tests for the benchmark harness and CI/release checks."""

import contextlib
import io
import json
import unittest
from pathlib import Path
from unittest.mock import patch

from benchmarks import bench

ROOT = Path(__file__).resolve().parents[1]


class BenchmarkTests(unittest.TestCase):
    def test_probe_registry_covers_requested_categories(self):
        for name in ("boot", "app_start", "file_search", "compile", "memory", "thermal", "battery"):
            self.assertIn(name, bench.PROBES)

    def test_collect_outputs_honest_schema(self):
        with patch.dict(bench.PROBES, {
                "memory": lambda: {"available": False, "reason": "test"},
                "boot": lambda: {"available": False, "reason": "test"},
                "app_start": lambda: {"available": True, "median_ms": 1.0, "runs": 3},
        }, clear=True):
            report = bench.collect("unit")
        self.assertEqual(report["label"], "unit")
        self.assertEqual(report["probes"]["memory"]["available"], False)
        self.assertEqual(report["probes"]["app_start"]["runs"], 3)

    def test_cli_writes_json(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            with patch.object(bench, "collect", return_value={"schema": 1, "label": "ci", "probes": {}}):
                self.assertEqual(bench.main(["--label", "ci"]), 0)
        self.assertEqual(json.loads(out.getvalue())["label"], "ci")


class CiAndReleaseTests(unittest.TestCase):
    def test_ci_workflow_runs_required_gates(self):
        text = (ROOT / ".github/workflows/ci.yml").read_text(encoding="utf-8")
        for token in ("unittest discover", "fron-dev validate", "hub/integration.py check",
                      "scripts/release/release_check.py"):
            self.assertIn(token, text)

    def test_acceptance_and_release_documents_exist(self):
        acceptance = (ROOT / "development/ACCEPTANCE.md").read_text(encoding="utf-8")
        self.assertIn("R24-001", acceptance)
        self.assertIn("HARDWARE_PENDING", acceptance)
        materials = (ROOT / "development/RELEASE-MATERIALS.md").read_text(encoding="utf-8")
        for index in range(1, 20):
            self.assertIn(f"R25-{index:03}", materials)


if __name__ == "__main__":
    unittest.main()
