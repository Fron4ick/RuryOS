import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import install_plan as install


class InstallPlanTests(unittest.TestCase):
    def setUp(self):
        self.disk = dict(ref="block-1", type="disk", parents=[], model="Fixture SSD", size_bytes=32 * 2**30,
                         partition_table="gpt", logical_sector_bytes=512, read_only=False,
                         removable=False, rotational=False, mounted=False)
        self.part = dict(ref="block-2", type="part", parents=["block-1"], start_sector=2048,
                         size_bytes=2**30, filesystem="BitLocker", mounted=False)
        self.other = dict(self.disk, ref="block-3")
        self.rows = [self.disk, self.part, self.other]
        self.report = {"platform":"linux", "schema_version":1,
                       "sections":{"block_devices":{"status":"ok","items":self.rows}}}

    def test_clean_and_second(self):
        clean = install.plan(self.report, "clean", "block-1")
        self.assertEqual(clean["existing"][0]["action"], "replace")
        second = install.plan(self.report, "second", "block-3", keep="block-1")
        self.assertEqual(second["preserved_disks"], ["block-1"])
        for keep in (None, "block-3", "block-2"):
            with self.assertRaises(ValueError):
                install.plan(self.report, "second", "block-3", keep=keep)

    def test_dual_protects_partitions(self):
        last = dict(self.part, ref="block-4", start_sector=12*2097152)
        self.rows.append(last)
        r = install.plan(self.report, "dual", "block-1", space=8)
        self.assertEqual(r["free_extent"]["sector_count"], 8*2097152)
        self.assertEqual([x["action"] for x in r["existing"]], ["preserve"]*2)
        with self.assertRaises(ValueError):
            install.plan(self.report, "dual", "block-1", space=20)
        last["start_sector"] = 2049
        with self.assertRaises(ValueError):
            install.plan(self.report, "dual", "block-1", space=1)

    def test_tail_needs_matching_geometry(self):
        layout = {"partitiontable":{"label":"gpt", "sectorsize":512, "unit":"sectors", "firstlba":2048,
                  "lastlba":32*2097152-34, "partitions":[{"start":2048,"size":2097152}]}}
        with self.assertRaises(ValueError):
            install.plan(self.report, "dual", "block-1", space=5)
        r = install.plan(self.report, "dual", "block-1", space=5, layout=layout)
        self.assertEqual(r["free_extent"]["first_sector"], 2097152+2048)
        layout["partitiontable"]["partitions"][0]["size"] += 1
        with self.assertRaises(ValueError):
            install.plan(self.report, "dual", "block-1", space=5, layout=layout)

    def test_busy_legacy_or_shared(self):
        for value in (True, None):
            self.part["mounted"] = value
            with self.assertRaises(ValueError):
                install.plan(self.report, "clean", "block-1")
        self.part["mounted"] = False
        for parents in (["block-1","block-3"], ["missing"], ["block-2"]):
            self.part["parents"] = parents
            with self.assertRaises(ValueError):
                install.plan(self.report, "clean", "block-1")

    def test_cli_and_duplicate(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "hardware-report.json"
            path.write_text(json.dumps(self.report))
            listing = subprocess.check_output([sys.executable, install.__file__, str(path), "list"])
            self.assertIn(b"Fixture SSD", listing)
            cmd = [sys.executable, install.__file__, str(path), "second", "--target", "block-3", "--keep", "block-1"]
            self.assertEqual(json.loads(subprocess.check_output(cmd))["stage"], "preview_only")
            self.rows.append(self.disk)
            path.write_text(json.dumps(self.report))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
