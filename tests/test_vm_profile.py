"""VirtualBox fixtures only. No device access or installer execution."""
import json
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import linux_audit
import vm_profile


class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.ssd = dict(ref="block-5", type="disk", parents=[], size_bytes=64 * 2**30,
                        model="VBOX HARDDISK", read_only=False, rotational=False,
                        mounted=False, removable=False)
        self.hdd = dict(self.ssd, ref="block-2", read_only=True, rotational=True)
        self.items = [self.hdd, self.ssd]
        self.report = {"platform": "linux", "schema_version": 1,
                       "sections": {"block_devices": {"status": "ok", "items": self.items}}}

    def test_profile(self):
        p = vm_profile.vm_profile(self.report)
        self.assertEqual(p["device"], "/dev/sdb")
        self.assertEqual([r["name"] for r in p["partitions"]], ["/dev/sdb1", "/dev/sdb2"])
        self.assertEqual(p["partitions"][0]["size"], "4G")
        self.assertEqual(p["desktop"], "cosmic")
        self.assertEqual(p["kernel"].split(), ["linux-cachyos", "linux-cachyos-lts"])
        self.assertTrue(all(set(s) == {"mountpoint", "subvolume"} for s in p["subvolumes"]))
        self.assertFalse(set(p) & {"headless_mode", "root_pass", "user_pass", "luks_passphrase"})

    def test_fail_closed(self):
        for disk, key, value in [(self.hdd, "read_only", False), (self.hdd, "rotational", None),
                                 (self.ssd, "mounted", None), (self.ssd, "removable", True),
                                 (self.ssd, "model", None), (self.ssd, "size_bytes", 1),
                                 (self.ssd, "rotational", True)]:
            with self.subTest(key=key), patch.dict(disk, {key: value}), self.assertRaises(ValueError):
                vm_profile.vm_profile(self.report)

    def test_extra_disk(self):
        self.items.append(dict(self.ssd, ref="third"))
        with self.assertRaises(ValueError):
            vm_profile.vm_profile(self.report)

    def test_mounted_child(self):
        self.items.append(dict(self.ssd, ref="p", parents=["block-5"], type="part", mounted=True))
        with self.assertRaises(ValueError):
            vm_profile.vm_profile(self.report)

    def test_zram_is_not_a_disk(self):
        data = {"blockdevices": [{"maj:min": "253:0", "type": "disk", "name": "zram0",
                                  "size": 4096, "mountpoints": ["[SWAP]"]}]}
        result = subprocess.CompletedProcess([], 0, json.dumps(data).encode())
        with patch.object(linux_audit.subprocess, "run", return_value=result):
            row, = linux_audit.block_devices()
        self.assertEqual(row["type"], "zram")
        self.assertTrue(row["mounted"])
        self.items.append(row)
        self.assertEqual(vm_profile.vm_profile(self.report)["device"], "/dev/sdb")

    def test_live_mapping(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as tmp:
            root = Path(tmp)
            paths = root / "dev/disk/by-path"
            paths.mkdir(parents=True)
            (root / "class/dmi/id").mkdir(parents=True)
            (root / "class/dmi/id/product_name").write_text("VirtualBox")
            (root / "firmware/efi").mkdir(parents=True)
            ports = {}
            for port, name, flag in [(1, "sda", "1"), (2, "sdb", "0")]:
                ports[paths / f"pci-0000:00:0d.0-ata-{port}"] = root / "dev" / name
                disk = root / "block" / name
                (disk / "queue").mkdir(parents=True)
                (disk / "ro").write_text(flag)
                (disk / "queue/rotational").write_text(flag)
            with patch.object(Path, "resolve", autospec=True, side_effect=lambda p, **kw: ports[p]):
                vm_profile.check_ports(root, paths)
                ports[paths / "pci-0000:00:0d.0-ata-2"] = root / "dev/sda"
                with self.assertRaises(ValueError):
                    vm_profile.check_ports(root, paths)

    def test_cosmic_fallback(self):
        import vm_packages
        pkgs = ["cosmic-comp", "cosmic-session", "cosmic-greeter", "xorg-xwayland", "cosmic-greeter"]
        profile = {"desktop": {"cosmic": {"packages": pkgs}}}
        resolved = vm_packages.resolve(profile)
        self.assertEqual(resolved.count("cosmic-greeter"), 1)
        self.assertTrue({"fish", "zed", "ghostty", "virtualbox-guest-utils"}.issubset(resolved))
        for invalid in ["--root", "a b", "bad;command", None]:
            with patch.dict(profile["desktop"]["cosmic"], packages=pkgs+[invalid]), self.assertRaises(ValueError):
                vm_packages.resolve(profile)
        with self.assertRaises(ValueError):
            vm_packages.resolve({"desktop": {"cosmic": {"packages": []}}})
