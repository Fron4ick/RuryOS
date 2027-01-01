import hashlib
import io
import json
from pathlib import Path
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from installer.recovery import update_check as update


class UpdateChecks(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.write("proc/sys/kernel/osrelease", "7.3.7-cachyos")
        self.write("sys/class/drm/card0/device/driver/module/builtin", "yes")
        self.menu = ""
        for package, release in zip(update.KERNELS, ("7.3.7-cachyos", "6.18-cachyos-lts")):
            self.write(f"usr/lib/modules/{release}/pkgbase", package)
            self.write(f"usr/lib/modules/{release}/modules.dep", "test")
            self.write(f"usr/lib/modules/{release}/vmlinuz", "vmlinuz" + package)
            self.menu += f"  //{package}\n  protocol: linux\n"
            for field, file, hash_key in (("module_path", "initramfs", "comment: initramfs-hash="),
                                          ("path", "vmlinuz", "comment: vmlinuz-hash=")):
                data = file + package
                hash_ = hashlib.blake2b(data.encode()).hexdigest()
                path = f"private-ID/{package}/{file}"
                self.write("boot/" + path, data)
                self.menu += f"  {hash_key}{hash_}\n"
                self.menu += f"  {field}: boot():/{path}\n"
        self.write("boot/limine.conf", self.menu)
        self.calls = []
        self.pending = ""
        self.free = 10 * 1024**3

    def write(self, filename, value):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")

    def query(self, *args):
        self.calls.append(args)
        if args == ("pacman-conf", "--repo-list"):
            return "\n".join(update.REPOS)
        if args == ("pacman-conf", "DBPath"):
            return "/var/lib/pacman/"
        if args[:2] == ("pacman-conf", "-r") and args[3] == "Server":
            return "https://repo.example.org/" + args[2]
        if args == ("pacman", "-Dk"):
            return "ok"
        if args == ("pacman", "-Quq"):
            return self.pending
        if args[0] == "findmnt":
            return "vfat"
        if args[0] == "systemctl":
            return "active"
        if args[0] == "curl":
            return "200"
        self.fail("unexpected command")

    def audit(self, online=False):
        return update.audit(online, root=self.root, run=self.query, usage=lambda _:
                            SimpleNamespace(free=self.free, total=40 * 1024**3))

    def test_no_network_or_updates_by_default(self):
        result = self.audit()
        self.assertTrue(all(result["checks"].values()))
        self.assertFalse(result["reboot_required"])
        self.assertIn("news_review", result["skipped"])
        self.assertIn("snapshot_creation", result["skipped"])
        self.assertFalse(any(call[0] == "curl" for call in self.calls))
        self.assertNotIn("private-ID", json.dumps(result))

    def test_snapshot_entry_cannot_replace_regular_kernel(self):
        self.write("boot/limine.conf", self.menu.replace("//linux-cachyos-lts",
                                                         "//Snapshots\n///9\n////linux-cachyos-lts"))
        self.assertFalse(self.audit()["checks"]["limine_linux-cachyos-lts"])

    def test_hash_mismatch_and_outside_path(self):
        self.write("boot/private-ID/linux-cachyos/initramfs", "corrupt")
        self.assertFalse(self.audit()["checks"]["limine_linux-cachyos"])
        self.write("boot/limine.conf", self.menu.replace("boot():/private-ID/", "boot():/../"))
        self.assertFalse(self.audit()["checks"]["limine_linux-cachyos-lts"])

    def test_stale_esp_image_fails_even_if_menu_digest_matches(self):
        self.write("usr/lib/modules/7.3.7-cachyos/vmlinuz", "new image")
        checks = self.audit()["checks"]
        self.assertFalse(checks["limine_linux-cachyos"])
        self.assertTrue(checks["limine_linux-cachyos-lts"])

    def test_reboot_detection(self):
        self.write("proc/sys/kernel/osrelease", "7.2-cachyos")
        self.assertTrue(self.audit()["reboot_required"])
        self.write("proc/sys/kernel/osrelease", "6.18-cachyos-lts")
        self.assertFalse(self.audit()["reboot_required"])
        self.write("run/reboot-required", "")
        self.assertTrue(self.audit()["reboot_required"])

    def test_database_lock_blocks_pacman(self):
        self.write("var/lib/pacman/db.lck", "")
        self.assertFalse(self.audit()["checks"]["database_unlocked"])
        self.assertFalse(any(call[0] == "pacman" for call in self.calls))

    def test_cached_critical_warning_and_disk_pressure(self):
        self.pending = "limine\ncryptsetup\nprivate-package"
        self.free = 1024**2
        report = self.audit()
        self.assertEqual(report["critical_pending_cached"], ["cryptsetup", "limine"])
        self.assertNotIn("private", json.dumps(report))
        for check in ("root_reserve", "boot_reserve", "critical_review_clear"):
            self.assertFalse(report["checks"][check])

    def test_explicit_network_checks_only_https(self):
        report = self.audit(True)
        self.assertTrue(all(report["checks"].values()))
        calls = [c for c in self.calls if c[0] == "curl"]
        self.assertEqual(len(calls), 6)
        for call in calls:
            self.assertIn("--max-time", call)
            self.assertIn("--head", call)
            self.assertTrue(call[-1].startswith("https://"))
        for url in ("file:///tmp/path", "https://user:password@host/path", "https://host/?private",
                    "http://example.org/core", "https://host/$repo"):
            self.assertIsNone(update.mirror_url(url, "core"))

    def test_network_error_does_not_hide_offline_results(self):
        def failed(*args):
            return None if args[0] == "curl" else self.query(*args)

        results = update.online_checks(failed, update.REPOS)
        self.assertTrue(all(x is False for x in results.values()))

    def test_exit_status_and_sanitized_failure(self):
        for status, expected in ((True, 0), (False, 1), (None, 2)):
            with patch.object(update, "audit", return_value={"checks": {"condition": status}}), \
                    patch("sys.stdout", new_callable=io.StringIO):
                self.assertEqual(update.main([]), expected)
        with patch.object(update, "audit", side_effect=OSError("private")), \
                patch("sys.stdout", new_callable=io.StringIO) as output:
            self.assertEqual(update.main([]), 2)
            self.assertNotIn("private", output.getvalue())


if __name__ == "__main__":
    unittest.main()
