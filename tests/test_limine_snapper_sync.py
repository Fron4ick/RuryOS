"""Tests for the RuryOS Limine menu synchronizer (doctor-compatible convention)."""

import hashlib
import io
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path

from installer.recovery import limine_snapper_sync as sync
from installer.recovery import update_check


RELEASES = {"linux-cachyos": "7.3.9-1-cachyos",
            "linux-cachyos-lts": "6.18.68-1-cachyos-lts"}


class PlaceholderTests(unittest.TestCase):
    def test_substitute_placeholder_replaces_token(self):
        cmdline = "quiet rd.luks.name=<LUKS_UUID>=cryptroot root=/dev/mapper/cryptroot"
        self.assertEqual(
            sync.substitute_placeholder(cmdline, "abc-123"),
            "quiet rd.luks.name=abc-123=cryptroot root=/dev/mapper/cryptroot")

    def test_substitute_placeholder_without_token(self):
        self.assertEqual(sync.substitute_placeholder("quiet root=/", "abc"), "quiet root=/")
        self.assertEqual(sync.substitute_placeholder("quiet rd.luks.name=<LUKS_UUID>=x", None),
                         "quiet rd.luks.name=<LUKS_UUID>=x")

    def test_probe_luks_uuid_parses_mounts(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        mounts = Path(tmp.name) / "mounts"
        mounts.write_text("/dev/mapper/cryptroot / btrfs rw,relatime 0 0\n",
                          encoding="utf-8")
        calls = []

        def fake_run(argv):
            calls.append(argv)
            if argv[0] == "lsblk":
                return "vda2"
            return "1111-2222"

        uuid = sync.probe_luks_uuid("/", mounts_path=str(mounts), run=fake_run)
        self.assertEqual(uuid, "1111-2222")
        self.assertEqual(calls[0][:3], ["lsblk", "-no", "PKNAME"])
        self.assertEqual(calls[1][:4], ["blkid", "-s", "UUID", "-o"])

    def test_probe_luks_uuid_sysfs_fallback(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        mounts = Path(tmp.name) / "mounts"
        mounts.write_text("/dev/mapper/cryptroot / btrfs rw 0 0\n", encoding="utf-8")
        dm = Path(tmp.name) / "sys/block/dm-0"
        (dm / "dm").mkdir(parents=True)
        (dm / "dm/name").write_text("cryptroot", encoding="utf-8")
        (dm / "slaves").mkdir()
        (dm / "slaves/vda2").touch()
        uuid = sync.probe_luks_uuid("/", mounts_path=str(mounts),
                                    sys_path=str(Path(tmp.name) / "sys/block"),
                                    run=lambda argv: None if argv[0] == "lsblk" else "abcd-1234")
        self.assertEqual(uuid, "abcd-1234")

    def test_probe_luks_uuid_no_mapper_returns_none(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        mounts = Path(tmp.name) / "mounts"
        mounts.write_text("/dev/sda1 / btrfs rw 0 0\n", encoding="utf-8")
        self.assertIsNone(sync.probe_luks_uuid("/", mounts_path=str(mounts), run=lambda argv: "x"))


class SyncFixtures(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        self.boot = self.root / "boot"
        self.boot.mkdir()
        for kernel, release in RELEASES.items():
            modules = self.root / "usr/lib/modules" / release
            modules.mkdir(parents=True)
            (modules / "pkgbase").write_text(kernel + "\n", encoding="utf-8")
            (modules / "modules.dep").write_text("dep\n", encoding="utf-8")
            (modules / "vmlinuz").write_bytes(("vmlinuz-" + kernel).encode())
            (self.boot / ("initramfs-" + kernel + ".img")).write_bytes(
                ("initramfs-" + kernel).encode())
        (self.root / "etc").mkdir()
        (self.root / "etc/machine-id").write_text("abc123\n", encoding="utf-8")
        (self.root / "etc/default").mkdir()
        (self.root / "etc/default/limine").write_text(
            'KERNEL_CMDLINE[default]="rd.luks.name=11111111-1111-1111-1111-111111111111=cryptroot '
            'root=/dev/mapper/cryptroot rw rootflags=subvol=/@ quiet"\n',
            encoding="utf-8")
        self.snapshot_root = self.root / ".snapshots" / "3" / "snapshot"
        for kernel, release in RELEASES.items():
            modules = self.snapshot_root / "usr/lib/modules" / release
            modules.mkdir(parents=True)
            (modules / "pkgbase").write_text(kernel + "\n", encoding="utf-8")
            (modules / "modules.dep").write_text("dep\n", encoding="utf-8")
            (modules / "vmlinuz").write_bytes(("snap-" + kernel).encode())
        (self.snapshot_root / "info.xml").write_text("<snapshot/>", encoding="utf-8")
        empty = self.root / ".snapshots" / "9" / "snapshot"
        empty.mkdir(parents=True)
        (empty / "info.xml").write_text("<snapshot/>", encoding="utf-8")

    def report(self):
        return sync.sync(self.root, self.boot)


class ConventionTests(SyncFixtures):
    def test_menu_has_doctor_convention_entries(self):
        menu = self.report()["menu"]
        sections = update_check.entries(menu)
        self.assertEqual(set(sections), {"linux-cachyos", "linux-cachyos-lts"})
        for kernel, section in sections.items():
            self.assertEqual(section["protocol"], "linux")
            vmlinuz = self.root / "usr/lib/modules" / RELEASES[kernel] / "vmlinuz"
            initramfs = self.boot / ("initramfs-" + kernel + ".img")
            self.assertEqual(section["path"],
                             "boot():/abc123/" + kernel + "/vmlinuz")
            self.assertEqual(section["module_path"],
                             "boot():/abc123/" + kernel + "/initramfs")
            self.assertEqual(section["path_hash"],
                             hashlib.blake2b(vmlinuz.read_bytes()).hexdigest())
            self.assertEqual(section["module_path_hash"],
                             hashlib.blake2b(initramfs.read_bytes()).hexdigest())
            self.assertIn("rd.luks.name=11111111-1111-1111-1111-111111111111=cryptroot",
                          menu)

    def test_update_check_bootable_accepts_menu(self):
        report = sync.sync(self.root, self.boot, write=True)
        menu = report["menu"]
        sections = update_check.entries(menu)
        for kernel, section in sections.items():
            installed = self.root / "usr/lib/modules" / RELEASES[kernel] / "vmlinuz"
            self.assertTrue(update_check.bootable(self.boot, kernel, section, installed),
                            kernel)

    def test_write_creates_efi_boot_fallback(self):
        sync.sync(self.root, self.boot, write=True)
        fallback = self.boot / "EFI" / "BOOT" / "limine.conf"
        self.assertTrue(fallback.is_file())
        self.assertEqual(fallback.read_text(encoding="utf-8"),
                         (self.boot / "limine.conf").read_text(encoding="utf-8"))
        self.assertIn("default_entry: CachyOS/linux-cachyos", fallback.read_text(encoding="utf-8"))

    def test_snapshot_entries_nested_one_level_deeper(self):
        menu = self.report()["menu"]
        self.assertIn("  //Snapshots\n", menu)
        self.assertIn("  ///3\n", menu)
        self.assertIn("    ////linux-cachyos\n", menu)
        self.assertIn("    ////linux-cachyos-lts\n", menu)
        self.assertIn("boot():/abc123/snapshots/3/linux-cachyos/vmlinuz\n", menu)
        self.assertIn("rootflags=subvol=/@snapshots/3/snapshot", menu)
        self.assertNotIn("///9", menu)
        sections = update_check.entries(menu)
        self.assertEqual(set(sections), {"linux-cachyos", "linux-cachyos-lts"})

    def test_snapshot_hashes_match_snapshot_images(self):
        report = self.report()
        snap = [s for s in report["snapshots"] if s["number"] == 3
                and s["kernel"] == "linux-cachyos"][0]
        image = (self.root / ".snapshots/3/snapshot/usr/lib/modules"
                 / RELEASES["linux-cachyos"] / "vmlinuz")
        self.assertEqual(snap["vmlinuz_hash"],
                         hashlib.blake2b(image.read_bytes()).hexdigest())
        self.assertIn(snap["vmlinuz_hash"], report["menu"])


class DryRunTests(SyncFixtures):
    def test_dry_run_writes_nothing(self):
        output = io.StringIO()
        with redirect_stdout(output):
            code = sync.main(["--root", str(self.root), "--boot", str(self.boot)])
        self.assertEqual(code, 0)
        self.assertIn("//linux-cachyos", output.getvalue())
        self.assertFalse((self.boot / "limine.conf").exists())
        self.assertFalse((self.boot / "abc123").exists())

    def test_write_copies_images_and_conf(self):
        report = sync.sync(self.root, self.boot, write=True)
        conf = self.boot / "limine.conf"
        self.assertTrue(conf.is_file())
        self.assertEqual(conf.read_text(encoding="utf-8"), report["menu"])
        for kernel in RELEASES:
            vmlinuz = self.boot / "abc123" / kernel / "vmlinuz"
            initramfs = self.boot / "abc123" / kernel / "initramfs"
            self.assertTrue(vmlinuz.is_file())
            self.assertTrue(initramfs.is_file())
            self.assertEqual(vmlinuz.read_bytes(), ("vmlinuz-" + kernel).encode())
            self.assertEqual(initramfs.read_bytes(), ("initramfs-" + kernel).encode())
        snap = (self.boot / "abc123" / "snapshots" / "3"
                / "linux-cachyos-lts" / "vmlinuz")
        self.assertEqual(snap.read_bytes(), b"snap-linux-cachyos-lts")

    def test_cli_write_flag(self):
        code = sync.main(["--root", str(self.root), "--boot", str(self.boot), "--write"])
        self.assertEqual(code, 0)
        self.assertTrue((self.boot / "limine.conf").is_file())

    def test_cli_help(self):
        reply = subprocess.run([sys.executable, "-I", sync.__file__, "--help"],
                               capture_output=True, text=True, timeout=60)
        self.assertEqual(reply.returncode, 0)
        self.assertIn("--write", reply.stdout)
        self.assertIn("--root", reply.stdout)


class FallbackTests(SyncFixtures):
    def test_missing_machine_id_uses_private_id(self):
        (self.root / "etc/machine-id").unlink()
        menu = self.report()["menu"]
        self.assertIn("boot():/private-ID/linux-cachyos/vmlinuz\n", menu)
        self.assertEqual(self.report()["boot_dir"], "private-ID")

    def test_cmdline_append_form(self):
        path = self.root / "etc/default/limine"
        path.write_text('KERNEL_CMDLINE[default]+=rd.luks.name=11111111-1111-1111-1111-111111111111=cryptroot\n'
                        'KERNEL_CMDLINE[default]+="rw rootflags=subvol=/@"\n', encoding="utf-8")
        menu = self.report()["menu"]
        self.assertIn("cmdline: rd.luks.name=11111111-1111-1111-1111-111111111111=cryptroot "
                      "rw rootflags=subvol=/@", menu)

    def test_missing_initramfs_skips_kernel(self):
        (self.boot / "initramfs-linux-cachyos-lts.img").unlink()
        report = self.report()
        self.assertNotIn("//linux-cachyos-lts\n", report["menu"])
        self.assertEqual([e["kernel"] for e in report["entries"]], ["linux-cachyos"])

    def test_duplicate_kernel_versions_raise(self):
        extra = self.root / "usr/lib/modules" / "6.18.99-1-cachyos"
        extra.mkdir()
        (extra / "pkgbase").write_text("linux-cachyos\n", encoding="utf-8")
        (extra / "modules.dep").write_text("dep", encoding="utf-8")
        (extra / "vmlinuz").write_bytes(b"other")
        with self.assertRaises(ValueError):
            self.report()


class TextHelperTests(unittest.TestCase):
    def test_snapshot_kernels_without_snapshots_dir_returns_empty(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.assertEqual(sync.snapshot_kernels(Path(tmp.name)), {})

    def test_snapshot_cmdline_replace_and_append(self):
        self.assertEqual(sync.snapshot_cmdline("rootflags=subvol=/@ quiet rw", 5),
                         "rootflags=subvol=/@snapshots/5/snapshot quiet rw")
        self.assertEqual(sync.snapshot_cmdline("quiet rw", 7),
                         "quiet rw rootflags=subvol=/@snapshots/7/snapshot")

    def test_menu_text_structure(self):
        text = sync.menu_text((), (), boot_dir_name="x1")
        self.assertTrue(text.startswith("# Limine boot loader configuration"))
        self.assertIn("timeout: 10\n", text)
        self.assertIn("default_entry: CachyOS/linux-cachyos\n", text)
        self.assertIn("/CachyOS\n", text)
        self.assertIn("  comment: machine-id=x1\n", text)
        block = sync.entry_text("linux-cachyos", "x1", "a" * 128, "b" * 128, "quiet")
        text = sync.menu_text((block,), (), boot_dir_name="x1")
        self.assertIn("//linux-cachyos\n", text)
        self.assertIn("  protocol: linux\n", text)

    def test_default_cmdline_assign_replaces_append(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        path = root / "etc/default/limine"
        path.parent.mkdir(parents=True)
        path.write_text('KERNEL_CMDLINE[default]+=one\n'
                        'KERNEL_CMDLINE[default]="two"\n', encoding="utf-8")
        self.assertEqual(sync.default_cmdline(root), "two")


if __name__ == "__main__":
    unittest.main()
