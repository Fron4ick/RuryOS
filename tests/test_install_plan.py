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

    def test_resume_only_for_matching_preview(self):
        with tempfile.TemporaryDirectory() as tmp:
            journal = Path(tmp) / "journal.json"
            report = Path(tmp) / "report.json"
            report.write_text(json.dumps(self.report))
            cmd = [sys.executable, install.__file__, str(report), "clean", "--target", "block-1",
                   "--journal", str(journal)]
            subprocess.run(cmd, check=True, capture_output=True)
            book = install.Journal.load(journal)
            self.assertTrue(book.data["dry_run"])
            with self.assertRaises(ValueError):
                book.set("review", "DONE")
            book.set("target", "DONE")
            saved = journal.read_bytes()
            subprocess.run(cmd, check=True, capture_output=True)
            self.assertEqual(journal.read_bytes(), saved)
            self.assertNotEqual(subprocess.run(cmd + ["--swap-gib", "4"], capture_output=True).returncode, 0)
            self.part["start_sector"] += 2048
            report.write_text(json.dumps(self.report))
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(journal.read_bytes(), saved)

    def test_storage_layout_from_spec(self):
        layout = install.plan(self.report, "clean", "block-1")["storage_layout"]
        self.assertEqual(layout["bootloader"], "limine")
        self.assertEqual(layout["fs_name"], "btrfs")
        self.assertEqual(layout["partitions"][0], {"mountpoint": "/boot", "size_gib": 4,
                                                  "fs_name": "vfat", "type": "boot"})
        self.assertEqual(layout["partitions"][-1]["encryption"], "LUKS2")
        self.assertIn("/@home", [s["subvolume"] for s in layout["subvolumes"]])
        self.assertIn("/.snapshots", [s["mountpoint"] for s in layout["subvolumes"]])
        self.assertEqual([s["snapshots"] for s in layout["subvolumes"] if s["mountpoint"] == "/var/lib/containers"],
                         [False])
        self.assertEqual(sum(p["size_gib"] for p in layout["partitions"]), 32)
        self.assertFalse(layout["hibernation_candidate"])

    def test_swap_and_size_guards(self):
        with_swap = install.plan(self.report, "clean", "block-1", swap_gib=8)["storage_layout"]
        self.assertEqual(with_swap["partitions"][1]["type"], "swap")
        self.assertEqual(with_swap["partitions"][1]["size_gib"], 8)
        self.assertTrue(with_swap["hibernation_candidate"])
        self.assertEqual(sum(p["size_gib"] for p in with_swap["partitions"]), 32)
        for swap in (0, -1):
            with self.assertRaises(ValueError):
                install.plan(self.report, "clean", "block-1", swap_gib=swap)
        tiny = dict(self.disk, size_bytes=3 * 2**30)
        self.report["sections"]["block_devices"]["items"] = [tiny, self.part, self.other]
        with self.assertRaises(ValueError):
            install.plan(self.report, "clean", "block-1")

    def test_dual_layout_uses_free_extent(self):
        last = dict(self.part, ref="block-4", start_sector=12 * 2097152)
        self.rows.append(last)
        layout = install.plan(self.report, "dual", "block-1", space=8)["storage_layout"]
        self.assertEqual(sum(p["size_gib"] for p in layout["partitions"]), 8)
        self.assertEqual(layout["partitions"][0]["type"], "boot")

    def test_clean_and_second(self):
        clean = install.plan(self.report, "clean", "block-1")
        self.assertEqual(clean["existing"][0]["action"], "replace")
        second = install.plan(self.report, "second", "block-3", keep="block-1")
        self.assertEqual(second["preserved_disks"], ["block-1"])
        for keep in (None, "block-3", "block-2"):
            with self.assertRaises(ValueError):
                install.plan(self.report, "second", "block-3", keep=keep)

    def test_second_requires_unmounted_target(self):
        self.other["mounted"] = True
        with self.assertRaises(ValueError):
            install.plan(self.report, "second", "block-3", keep="block-1")

    def test_second_accepts_explicit_mountpoint_absence(self):
        self.other["mounted"] = False
        plan = install.plan(self.report, "second", "block-3", keep="block-1")
        self.assertEqual(plan["preserved_disks"], ["block-1"])
        self.assertEqual(plan["target"], "block-3")

    def test_second_rejects_missing_mountpoint_info(self):
        del self.other["mounted"]
        with self.assertRaises(ValueError):
            install.plan(self.report, "second", "block-3", keep="block-1")

    def test_second_rejects_unexpected_mount_info(self):
        self.other["mounted"] = None
        with self.assertRaises(ValueError):
            install.plan(self.report, "second", "block-3", keep="block-1")

    def test_second_requires_explicit_ssd_rotational(self):
        del self.other["rotational"]
        self.other["mounted"] = False
        with self.assertRaises(ValueError):
            install.plan(self.report, "second", "block-3", keep="block-1")

    def test_second_result_fields(self):
        plan = install.plan(self.report, "second", "block-3", keep="block-1")
        self.assertEqual(plan["mode"], "second")
        self.assertEqual(plan["stage"], "preview_only")
        self.assertEqual(plan["preserved_disks"], ["block-1"])
        self.assertEqual(plan["current_table"], "gpt")
        self.assertEqual(plan["whole_disk_filesystem"], None)
        self.assertEqual(plan["planned"], ["EFI", "LUKS2", "Btrfs", "Limine",
                                           "linux-cachyos", "linux-cachyos-lts"])
        self.assertIs(plan["requires_live_revalidation"], True)

    def test_clean_rejects_geometry_flags(self):
        for kwargs in ({"space": 8}, {"layout": {"partitiontable": {}}}):
            with self.subTest(**kwargs), self.assertRaises(ValueError):
                install.plan(self.report, "clean", "block-1", **kwargs)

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
