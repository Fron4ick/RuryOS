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

    def test_rejects_non_clean_mode(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "/dev/sda", mode="dual")

    def test_rejects_relative_device(self):
        with self.assertRaises(ValueError):
            execute.sequence(self.layout, "sda")

    def test_rejects_layout_without_root(self):
        bad = {"partitions": [{"type": "boot", "size_gib": 4}]}
        with self.assertRaises(ValueError):
            execute.sequence(bad, "/dev/sda")


if __name__ == "__main__":
    unittest.main()