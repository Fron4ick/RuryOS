import sys
import unittest
from pathlib import Path
from unittest.mock import patch
from subprocess import CompletedProcess
from tempfile import TemporaryDirectory

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import check_target as target


class TargetTests(unittest.TestCase):
    def setUp(self):
        subs = target.storage_layout(64 * 2**30)["subvolumes"]
        self.text = "# preview\nESP /boot vfat defaults 0 2\n" + "".join(
            f"UUID=test {s['mountpoint']} btrfs rw,compress=zstd:3,subvol={s['subvolume']} 0 0\n"
            for s in subs)

    def test_fstab(self):
        self.assertEqual(target.check_fstab(self.text), [])
        for text in (self.text.replace("zstd:3", "zstd:1", 1), self.text.replace("/@home", "/@"),
                     self.text.replace("vfat", "ext4"), self.text + self.text,
                     self.text.replace(" /home ", " /other "), "broken", ""):
            with self.subTest(text=text):
                self.assertTrue(target.check_fstab(text))

    def test_mount_required(self):
        with TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            target.inspect(Path(tmp))

    def test_target(self):
        result = CompletedProcess([], 0, "\n".join(target.BASE))
        with TemporaryDirectory() as tmp, patch.object(Path, "is_mount", return_value=True), patch.object(
                target.subprocess, "run", return_value=result):
            root = Path(tmp)
            for path in (".", "usr", "etc", "home", "var", "var/lib", "var/lib/pacman/local"):
                (root / path).mkdir(parents=True, exist_ok=True)
                (root / path).chmod(0o755)
            (root / "etc/fstab").write_text(self.text)
            boot = root / "boot"
            (boot / "EFI/BOOT").mkdir(parents=True)
            (boot / "EFI/BOOT/BOOTX64.EFI").write_bytes(b"test")
            for kernel in target.BASE[:2]:
                (boot / ("vmlinuz-" + kernel)).write_bytes(b"test")
                (boot / ("initramfs-" + kernel + ".img")).write_bytes(b"test")
            self.assertFalse(target.inspect(root))
            (root / "home").rmdir()
            self.assertIn("not traversable by regular users: home", target.inspect(root))
            self.assertIn("missing package zed", target.inspect(root, tools=True))
            (boot / "vmlinuz-linux-cachyos-lts").write_bytes(b"")
            self.assertIn("missing image vmlinuz-linux-cachyos-lts", target.inspect(root))
