"""Tests for the dry-run storage command generator (§4.4, M03-T04/T05)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import install_execute as execute
import install_plan


class PartitionPathTests(unittest.TestCase):
    def test_sata_naming(self):
        self.assertEqual(execute.partition_path("/dev/sda", 3), "/dev/sda3")

    def test_nvme_naming(self):
        self.assertEqual(execute.partition_path("/dev/nvme0n1", 3), "/dev/nvme0n1p3")

    def test_install_mountpoint(self):
        self.assertEqual(execute.install_mountpoint("/"), "/mnt")
        self.assertEqual(execute.install_mountpoint("/home"), "/mnt/home")
        self.assertEqual(execute.install_mountpoint("/var/log"), "/mnt/var/log")


class SequenceTests(unittest.TestCase):
    def setUp(self):
        self.layout = install_plan.storage_layout(500 * 2**30)

    def test_layout_has_boot_and_root(self):
        types = [part["type"] for part in self.layout["partitions"]]
        self.assertIn("boot", types)
        self.assertIn("root", types)

    def test_sequence_contains_irreversible_operations(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        commands = [step["command"] for step in steps]
        self.assertIn("sgdisk --zap-all /dev/sda", commands)
        self.assertTrue(any(c.startswith("cryptsetup luksFormat") for c in commands))
        self.assertTrue(any(c.startswith("mkfs.btrfs") for c in commands))
        self.assertTrue(any(c.startswith("mkfs.vfat") for c in commands))

    def test_subvolumes_created_and_mounted(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        commands = [step["command"] for step in steps]
        self.assertIn("btrfs subvolume create /mnt/@home", commands)
        self.assertIn("btrfs subvolume create /mnt/@snapshots", commands)
        self.assertTrue(any(c.startswith("mount -o subvol=/@home,") and c.endswith(" /mnt/home") for c in commands))
        self.assertIn("mkdir -p /mnt/boot", commands)
        self.assertIn("mount /dev/sda1 /mnt/boot", commands)

    def test_swap_adds_mkswap_and_swapon(self):
        layout = install_plan.storage_layout(500 * 2**30, swap_gib=16)
        steps = execute.sequence(layout, "/dev/sda")
        commands = [step["command"] for step in steps]
        self.assertTrue(any(c.startswith("mkswap /dev/sda2") for c in commands))
        self.assertTrue(any(c.startswith("swapon /dev/sda2") for c in commands))

    def test_nvme_partition_paths(self):
        steps = execute.sequence(self.layout, "/dev/nvme0n1")
        commands = [step["command"] for step in steps]
        self.assertTrue(any(c.startswith("cryptsetup luksFormat --type luks2 /dev/nvme0n1p2") for c in commands))

    def test_irreversible_only_marks_destructive_steps(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        irrev = execute.irreversible(steps)
        commands = [step["command"] for step in irrev]
        self.assertTrue(any(c.startswith("sgdisk --zap-all") for c in commands))
        self.assertTrue(any(c.startswith("cryptsetup luksFormat") for c in commands))
        self.assertFalse(any(c.startswith("cryptsetup open") for c in commands))
        self.assertFalse(any(c.startswith("btrfs subvolume create") for c in commands))

    def test_render_marks_confirmation(self):
        steps = execute.sequence(self.layout, "/dev/sda")
        text = execute.render(steps)
        self.assertIn("[confirm]", text)
        self.assertIn("sgdisk --zap-all /dev/sda", text)

    def test_dual_requires_extent(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", mode="dual")

    def test_rejects_relative_device(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "sda")

    def test_rejects_layout_without_root(self):
        bad = {"partitions": [{"type": "boot", "size_gib": 4}]}
        with self.assertRaises(ValueError):
            execute.sequence(bad, "/dev/sda")

    def test_second_mode_matches_clean(self):
        clean = execute.sequence(self.layout, "/dev/sda", mode="clean")
        second = execute.sequence(self.layout, "/dev/sda", mode="second")
        self.assertEqual([step["command"] for step in clean],
                         [step["command"] for step in second])

    def test_dual_preserves_existing_table(self):
        steps = execute.sequence(self.layout, "/dev/sda", mode="dual",
                                 extent={"first_sector": 2048, "sector_count": 100 * 2097152},
                                 start_number=5)
        commands = [step["command"] for step in steps]
        self.assertNotIn("sgdisk --zap-all /dev/sda", commands)
        self.assertNotIn("sgdisk --clear /dev/sda", commands)
        self.assertIn("sgdisk -n 5:2048:+8388608 -t 5:ef00 -c 5:EFI /dev/sda", commands)

    def test_dual_uses_shifted_partition_numbers(self):
        steps = execute.sequence(self.layout, "/dev/sda", mode="dual",
                                 extent={"first_sector": 2048, "sector_count": 100 * 2097152},
                                 start_number=5)
        commands = [step["command"] for step in steps]
        self.assertTrue(any(c.startswith("cryptsetup luksFormat --type luks2 /dev/sda6") for c in commands))
        self.assertTrue(any(c.startswith("mkfs.vfat -F 32 /dev/sda5") for c in commands))

    def test_dual_rejects_non_positive_start(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", mode="dual",
                             extent={"first_sector": 2048, "sector_count": 100 * 2097152},
                             start_number=0)


class FstabTests(unittest.TestCase):
    def setUp(self):
        import install_plan
        self.layout = install_plan.storage_layout(500 * 2**30)

    def test_fstab_covers_all_subvolumes(self):
        lines = execute.fstab_lines(self.layout, "/dev/sda")
        mounts = {line.split()[1] for line in lines if "btrfs" in line}
        self.assertEqual(mounts, {s["mountpoint"] for s in self.layout["subvolumes"]})

    def test_fstab_boot_is_vfat(self):
        lines = execute.fstab_lines(self.layout, "/dev/sda")
        boot = [line for line in lines if "/boot" in line.split()[1]]
        self.assertEqual(len(boot), 1)
        self.assertIn("vfat", boot[0])

    def test_fstab_swap_when_swap_requested(self):
        import install_plan
        layout = install_plan.storage_layout(500 * 2**30, swap_gib=16)
        lines = execute.fstab_lines(layout, "/dev/sda")
        self.assertTrue(any("swap" in line for line in lines))

    def test_fstab_passes_check_target_validator(self):
        import check_target
        text = execute.fstab_text(self.layout, "/dev/sda")
        self.assertEqual(check_target.check_fstab(text), [])


class ExecuteTests(unittest.TestCase):
    def setUp(self):
        import install_plan
        self.layout = install_plan.storage_layout(500 * 2**30)
        self.steps = execute.sequence(self.layout, "/dev/sda")
        self.calls = []

    def make_run(self):
        def run(argv):
            self.calls.append(argv)
        return run

    def test_skips_irreversible_without_confirm(self):
        results = execute.execute(self.steps, run=self.make_run())
        ran = [r for r in results if r["ran"]]
        skipped = [r for r in results if not r["ran"]]
        self.assertTrue(ran)
        self.assertTrue(skipped)
        self.assertTrue(all(r["skipped_reason"] == "requires confirmation" for r in skipped))
        self.assertTrue(all(not execute.sequence(self.layout, "/dev/sda")[i]["irreversible"]
                            for i, r in enumerate(results) if r["ran"]))

    def test_confirm_allows_irreversible(self):
        results = execute.execute(self.steps, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(all(r["ran"] for r in results))
        self.assertEqual(len(self.calls), len(self.steps))

    def test_selective_confirm(self):
        results = execute.execute(self.steps, run=self.make_run(),
                                  confirm=lambda s: s["command"].startswith("sgdisk"))
        ran_cmds = [r["command"] for r in results if r["ran"]]
        self.assertTrue(any(c.startswith("sgdisk") for c in ran_cmds))
        self.assertTrue(any(c.startswith("cryptsetup luksFormat") for c in
                            [r["command"] for r in results if not r["ran"]]))

    def test_runner_gets_arg_list(self):
        execute.execute(self.steps, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(self.calls)
        self.assertTrue(all(isinstance(argv, list) and argv for argv in self.calls))
        self.assertTrue(any("sgdisk" in argv[0] for argv in self.calls))


class StagedTests(unittest.TestCase):
    def setUp(self):
        import tempfile
        import install_plan
        import install_journal
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.layout = install_plan.storage_layout(500 * 2**30)
        self.steps = execute.sequence(self.layout, "/dev/sda")
        self.calls = []
        self.journal = install_journal.Journal.create(
            Path(self.tmp.name) / "journal.json", execute.journal_stages())

    def make_run(self):
        def run(argv):
            self.calls.append(argv)
        return run

    def test_stage_summary_covers_five_stages(self):
        totals = execute.stage_summary(self.steps)
        self.assertEqual(set(totals), {"partition", "encrypt", "filesystem", "subvolumes", "mount"})
        self.assertEqual(totals["encrypt"], 2)
        self.assertGreaterEqual(totals["partition"], 4)

    def test_group_steps_are_contiguous_and_ordered(self):
        groups = execute.group_steps(self.steps)
        flattened = [step for _, group in groups for step in group]
        self.assertEqual(flattened, self.steps)
        for name, group in groups:
            self.assertTrue(all(step["stage"] == name for step in group))

    def test_journal_stages_have_dag(self):
        stages = execute.journal_stages()
        self.assertEqual(set(stages), {"partition", "encrypt", "filesystem", "subvolumes", "mount"})
        self.assertIn("partition", stages["encrypt"]["depends"])
        self.assertIn("subvolumes", stages["mount"]["depends"])

    def test_run_staged_resumes_done_stage(self):
        self.journal.set("partition", "DONE")
        results = execute.run_staged(self.steps, self.journal, run=self.make_run(), confirm=lambda s: True)
        skipped = [r for r in results if r["skipped_reason"] == "already done"]
        self.assertTrue(skipped)
        self.assertTrue(all(r["command"].startswith("sgdisk") for r in skipped))

    def test_run_staged_fails_without_confirm(self):
        results = execute.run_staged(self.steps, self.journal, run=self.make_run())
        self.assertEqual(self.journal.data["stages"]["partition"]["status"], "FAILED")
        self.assertFalse(any(r["ran"] for r in results))
        self.assertEqual(self.journal.data["stages"]["mount"]["status"], "PENDING")

    def test_run_staged_completes_all_stages(self):
        results = execute.run_staged(self.steps, self.journal, run=self.make_run(), confirm=lambda s: True)
        self.assertTrue(all(r["ran"] for r in results))
        self.assertEqual(len(self.calls), len(self.steps))
        for name in ("partition", "encrypt", "filesystem", "subvolumes", "mount"):
            self.assertEqual(self.journal.data["stages"][name]["status"], "DONE")


if __name__ == "__main__":
    unittest.main()