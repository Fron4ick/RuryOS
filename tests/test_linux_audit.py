import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer/preflight"))
import linux_audit as audit


class LinuxAuditTests(unittest.TestCase):
    def setUp(self):
        # Restoring os.environ in place on Windows can drop empty Git values.
        display_env = patch.object(audit.os, "environ", {**audit.os.environ, "WAYLAND_DISPLAY": ""})
        display_env.start()
        self.addCleanup(display_env.stop)
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.sysfs = self.root / "sys"
        self.proc = self.root / "proc"
        self.target = self.root / "reports"

    def attr(self, path, value):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(value if isinstance(value, bytes) else value.encode())

    def fixture(self):
        for folder in ("bus/acpi/devices", "bus/wmi/devices", "class/power_supply", "class/hwmon", "class/drm"):
            (self.sysfs / folder).mkdir(parents=True)
        attributes = {
            "sys/class/dmi/id/product_name": "A16 <fixture>",
            "sys/class/dmi/id/product_serial": "PRIVATE-SERIAL",
            "sys/class/dmi/id/product_uuid": "PRIVATE-UUID",
            "sys/class/dmi/id/board_version": "rev2",
            "sys/class/dmi/id/bios_version": "F1",
            "proc/cpuinfo": "processor : 0\nmodel name : Ryzen fixture\nflags : avx2 sse\nSerial : PRIVATE-CPU\n\n"
                            "processor : 1\nmodel name : Ryzen fixture\nflags : sse avx2\n",
            "sys/bus/usb/devices/1-2/idVendor": "abcd",
            "sys/bus/usb/devices/1-2/idProduct": "1234",
            "sys/bus/usb/devices/1-2/serial": "PRIVATE-USB",
            "sys/class/tpm/tpm0/tpm_version_major": "2",
            "sys/power/state": "freeze mem disk",
            "sys/power/mem_sleep": "[s2idle] deep",
            "sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c":
                bytes([7, 0, 0, 0, 0]),
        }
        for i, (code, vendor) in enumerate([("030000", "1002"), ("030200", "10de"), ("010802", "1234")]):
            base = f"sys/bus/pci/devices/slot{i}/"
            attributes.update({base + "class": "0x" + code, base + "vendor": "0x" + vendor,
                               base + "device": "0xabcd"})
        for key, value in attributes.items():
            self.attr(key, value)
        self.blocks = [{"maj:min": "259:0", "type": "disk", "size": 1024, "pttype": "gpt",
                        "model": "Test NVMe", "tran": "nvme", "serial": "PRIVATE-DISK",
                        "children": [{"maj:min": "259:1", "type": "part", "size": "512",
                                      "start": 2, "fstype": "crypto_LUKS", "label": "PRIVATE-LABEL",
                                      "children": [{"maj:min": "253:0", "type": "crypt", "size": 256,
                                                    "name": "PRIVATE-MAPPER", "fstype": "btrfs"}]},
                                     {"maj:min": "259:2", "type": "part", "size": 256, "fstype": "BitLocker"}]}]

    def collect(self, blocks=None):
        data = json.dumps({"blockdevices": self.blocks if blocks is None else blocks}).encode()
        with patch.object(audit.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, data)) as run:
            report = audit.collect(self.sysfs, self.proc)
        command = run.call_args_list[0].args[0]
        self.assertIn("--tree", command)
        self.assertEqual(command[0], "lsblk")
        self.assertFalse({"LABEL", "SERIAL", "UUID"} & set(command[-1].split(",")))
        return report

    def test_inventory_privacy_and_structure(self):
        self.fixture()
        self.blocks[0]["mountpoints"] = ["/home/PRIVATE-MOUNT"]
        report = self.collect()
        self.assertTrue(report["sections"]["block_devices"]["items"][0]["mounted"])
        s = report["sections"]
        self.assertEqual(report["schema_version"], 1)
        self.assertEqual(report["platform"], "linux")
        self.assertEqual(s["wayland_displays"]["status"], "unavailable")
        self.assertTrue(all(section["status"] == "ok" for k, section in s.items() if k != "wayland_displays"))
        self.assertEqual(s["cpu"]["items"], [{"model": "Ryzen fixture", "flags": ["avx2", "sse"],
                                             "logical_processors": 2}])
        self.assertEqual({gpu["pci_model"] for gpu in s["graphics"]["items"]}, {"10de:abcd", "1002:abcd"})
        self.assertEqual(s["controllers"]["items"][0]["class"], "010802")
        self.assertEqual(s["usb"]["items"][0]["usb_model"], "abcd:1234")
        self.assertIs(s["secure_boot"]["items"][0]["enabled"], False)
        self.assertEqual(s["sleep"]["items"][0]["selected_mem_mode"], "s2idle")
        disk, part, crypt, win = s["block_devices"]["items"]
        self.assertEqual(part["parents"], [disk["ref"]])
        self.assertEqual(crypt["parents"], [part["ref"]])
        self.assertEqual(part["encryption_signature"], "LUKS")
        self.assertEqual(win["encryption_signature"], "BitLocker")
        self.assertIsNone(crypt["encryption_signature"])
        for output in (json.dumps(report), audit.render(report)):
            self.assertNotIn("PRIVATE-", output)
        self.assertIn("&lt;fixture&gt;", audit.render(report))

    def test_smart_metrics_and_degraded_disk(self):
        self.fixture()
        for passed, code in ((True, 0), (False, 8)):
            doc = {"serial_number": "PRIVATE-SERIAL", "smart_status": {"passed": passed},
                   "nvme_smart_health_information_log": {"critical_warning": int(not passed),
                   "temperature": 42, "percentage_used": 17, "media_errors": 3, "private": "PRIVATE-ID"}}
            replies = [subprocess.CompletedProcess([], 0, json.dumps({"blockdevices": self.blocks}).encode()),
                       subprocess.CompletedProcess([], code, json.dumps(doc).encode())]
            with self.subTest(passed=passed), patch.object(audit.subprocess, "run", side_effect=replies) as run:
                report = audit.collect(self.sysfs, self.proc)
                disk = report["sections"]["block_devices"]["items"][0]
                self.assertEqual(disk["smart_result"], "ok")
                self.assertIs(disk["smart_passed"], passed)
                self.assertEqual(disk["media_errors"], 3)
                self.assertNotIn("PRIVATE-", json.dumps(report) + audit.render(report))
                self.assertEqual(run.call_count, 2)

    def test_smart_failure_preserves_disk(self):
        self.fixture()
        for failure in (FileNotFoundError(), subprocess.TimeoutExpired("smartctl", 10),
                        subprocess.CompletedProcess([], 2, b"permission denied"),
                        subprocess.CompletedProcess([], 0, b"broken json")):
            replies = [subprocess.CompletedProcess([], 0, json.dumps({"blockdevices": self.blocks}).encode()), failure]
            with self.subTest(failure=failure), patch.object(audit.subprocess, "run", side_effect=replies):
                rows = audit.block_devices()
                self.assertEqual(rows[0]["smart_result"], "unavailable")
                self.assertNotIn("smart_passed", rows[0])
                self.assertEqual(rows[1]["parents"], [rows[0]["ref"]])

    def test_firmware_interface_ids(self):
        self.fixture()
        guid = "01234567-89ab-cdef-0123-456789abcdef"
        self.attr("sys/bus/acpi/devices/fixture/hid", "PNP0C14")
        for suffix in ("-1", "-2"):
            self.attr("sys/bus/wmi/devices/" + guid + suffix + "/data", "PRIVATE-DATA")
        sections = self.collect()["sections"]
        self.assertEqual(sections["acpi"]["items"], [{"interface_id": "PNP0C14"}])
        self.assertEqual(sections["wmi"]["items"], [{"interface_id": guid.upper()}])

    def test_battery_and_fan_controls_read_only(self):
        self.fixture()
        battery = "sys/class/power_supply/BAT0/"
        self.attr(battery + "type", "Battery")
        self.attr(battery + "capacity", "72")
        self.attr(battery + "charge_control_end_threshold", "80")
        self.attr("sys/class/power_supply/AC/type", "Mains")
        self.attr("sys/class/hwmon/hwmon2/fan1_input", "2300")
        self.attr("sys/class/hwmon/hwmon2/pwm1_enable", "2")
        self.attr("sys/class/hwmon/hwmon2/fan1_label", "PRIVATE-LABEL")
        report = self.collect()
        self.assertEqual(report["sections"]["batteries"]["items"], [
            {"capacity": 72, "charge_control_start_threshold": None, "charge_control_end_threshold": 80}])
        self.assertEqual([r["reading"] for r in report["sections"]["cooling"]["items"]], [2300, 2])
        self.assertNotIn("PRIVATE-", audit.render(report))
        self.assertEqual((self.root / (battery + "charge_control_end_threshold")).read_text(), "80")

    def test_drm_modes_without_session(self):
        self.fixture()
        self.attr("sys/class/drm/card1-eDP-1/modes", "1920x1200\n1920x1200\n1280x800")
        self.attr("sys/class/drm/card1-eDP-1/status", "connected")
        report = self.collect()
        self.assertEqual(report["sections"]["drm_displays"]["items"][0]["resolutions"], ["1920x1200", "1280x800"])
        self.assertEqual(report["sections"]["wayland_displays"]["status"], "unavailable")
        self.assertIn("1280x800", audit.render(report))

    def test_drm_reads_edid_without_breaking_modes(self):
        self.fixture()
        edid = self.valid_edid()
        self.attr("sys/class/drm/card1-eDP-1/modes", "1920x1200\n1280x800")
        self.attr("sys/class/drm/card1-eDP-1/status", "connected")
        self.attr("sys/class/drm/card1-eDP-1/edid", edid)
        report = self.collect()
        row = report["sections"]["drm_displays"]["items"][0]
        self.assertEqual(row["resolutions"], ["1920x1200", "1280x800"])
        self.assertIn("preferred_resolution", row)
        self.assertEqual(row["manufacturer_id"], "ABC")
        self.assertEqual(row["width_cm"], 38)
        render = audit.render(report)
        self.assertIn("Версия EDID", render)
        self.assertIn("Ширина по EDID, см", render)

    def valid_edid(self):
        edid = bytearray(128)
        edid[0:8] = bytes.fromhex("00 ff ff ff ff ff ff 00")
        # Manufacturer "ABC" = letters A=1, B=2, C=3 -> code = 1<<10 | 2<<5 | 3 = 0x443
        code = (1 << 10) | (2 << 5) | 3
        edid[9] = code & 0xFF
        edid[8] = (code >> 8) & 0xFF
        edid[10:12] = b"\x34\x12"  # product code 0x1234 little-endian
        edid[18], edid[19] = 0x01, 0x04  # EDID 1.4
        edid[21], edid[22] = 38, 24  # 38 cm x 24 cm
        edid[24] = 0x02  # preferred timing in first detailed block
        # First detailed timing: pixel clock 100 MHz, 1920x1200 with hblank 160, vblank 35
        edid[54:56] = (100000 // 10000).to_bytes(2, "little")
        edid[56] = 1920 & 0xFF
        edid[57] = 1200 & 0xFF
        edid[58] = 160 & 0xFF
        edid[59] = ((1920 >> 8) & 0xF) << 4 | ((160 >> 8) & 0xF)
        edid[60] = (1200 & 0xFF)
        edid[61] = ((1200 >> 8) & 0xF) << 4 | ((35 >> 8) & 0xF)
        edid[62] = 35 & 0xFF
        edid[63] = ((1200 >> 8) & 0xF) << 4 | ((35 >> 8) & 0xF)
        edid[64] = 0
        edid[65] = 0
        edid[66] = 0
        edid[67] = 0
        edid[68:70] = b"\x00\x00"
        edid[70] = 0x1E
        edid[71] = 0x0  # interlace/stereo flags
        edid[127] = (-sum(edid[:127])) & 0xFF
        return bytes(edid)

    def test_edid_invalid_returns_empty(self):
        for bad in (b"", b"\x00" * 128, bytes.fromhex("00 ff ff ff ff ff ff 00") + b"\x00" * 120,
                    b"\x00\xff\xff\xff\xff\xff\xff\x00" + b"\x00" * 120):
            with self.subTest(bad=bad):
                self.assertEqual(audit.edid_properties(bad), {})

    def test_drm_without_edid_file_still_works(self):
        self.fixture()
        self.attr("sys/class/drm/card1-eDP-1/modes", "1920x1200")
        self.attr("sys/class/drm/card1-eDP-1/status", "connected")
        report = self.collect()
        row = report["sections"]["drm_displays"]["items"][0]
        self.assertEqual(row["resolutions"], ["1920x1200"])
        self.assertNotIn("manufacturer_id", row)
        self.assertIn("1920x1200", audit.render(report))

    def test_mount_state_treats_missing_as_unknown(self):
        self.assertEqual(audit.mount_state([]), False)
        self.assertEqual(audit.mount_state(["/home"]), True)
        self.assertEqual(audit.mount_state([None]), False)
        self.assertEqual(audit.mount_state([None, "/var"]), True)
        self.assertIsNone(audit.mount_state(None))
        self.assertIsNone(audit.mount_state("not-a-list"))

    def test_aggregated_mount_remembers_busy_device(self):
        self.fixture()
        busy = {"maj:min": "8:0", "type": "disk", "size": 64, "mountpoints": ["/home"]}
        free = {"maj:min": "8:0", "type": "disk", "size": 64, "mountpoints": [None]}
        blocks = {"blockdevices": [busy, free]}
        with patch.object(audit.subprocess, "run",
                         return_value=subprocess.CompletedProcess([], 0, json.dumps(blocks).encode())):
            rows = audit.block_devices()
        self.assertEqual(len(rows), 1)
        self.assertIs(rows[0]["mounted"], True)

    def test_wayland_current_mode_and_disabled_output(self):
        modes = [{"current": False, "preferred": True, "width": 1920, "height": 1200, "refresh": 165},
                 {"current": True, "width": 1920, "height": 1200, "refresh": 59.94}]
        heads = [{"name": "eDP-1", "modes": modes, "serial": "PRIVATE-ID"},
                 {"name": "PRIVATE-OUTPUT", "modes": modes, "enabled": False}]
        with patch.dict(audit.os.environ, WAYLAND_DISPLAY="fixture"), patch.object(
                audit.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, json.dumps(heads).encode())):
            rows = audit.wayland_displays()
        self.assertEqual(rows[0]["refresh_hz"], 59.94)
        self.assertEqual(rows[0]["active_resolution"], "1920x1200")
        self.assertIsNone(rows[1]["refresh_hz"])
        self.assertNotIn("PRIVATE-", json.dumps(rows))

    def test_multi_parent_devices(self):
        self.fixture()
        multi = {"maj:min": "9:0", "type": "raid1", "size": 42}
        blocks = [{"maj:min": f"8:{n}", "type": "disk", "size": 64, "children": [multi]} for n in (0, 16)]
        rows = self.collect(blocks)["sections"]["block_devices"]["items"]
        self.assertEqual(len(rows), 3)
        self.assertEqual(rows[1]["parents"], [rows[0]["ref"], rows[2]["ref"]])

    def test_unavailable_vs_empty(self):
        (self.sysfs / "class/tpm").mkdir(parents=True)
        for error in (FileNotFoundError("PRIVATE-PATH"), subprocess.TimeoutExpired("lsblk", 15),
                      subprocess.CalledProcessError(1, "lsblk", stderr=b"PRIVATE-ERROR")):
            with self.subTest(error=type(error)), patch.object(audit.subprocess, "run", side_effect=error):
                report = audit.collect(self.sysfs, self.proc)
                self.assertEqual(report["sections"]["tpm"], {"status": "ok", "items": []})
                for k in ("block_devices", "graphics", "secure_boot"):
                    self.assertEqual(report["sections"][k], {"status": "unavailable", "items": []})
                self.assertNotIn("PRIVATE-", json.dumps(report))

    def test_invalid_firmware_and_block_output(self):
        self.fixture()
        self.attr("sys/firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c", b"bad")
        s = self.collect([{"maj:min": "BAD"}])["sections"]
        self.assertEqual(s["secure_boot"]["status"], "unavailable")
        self.assertEqual(s["block_devices"]["status"], "unavailable")
        self.assertEqual(s["cpu"]["status"], "ok")

    def test_report_pair_and_retry(self):
        self.fixture()
        collected = self.collect()
        with patch.object(audit, "collect", return_value=collected):
            audit.export(self.target)
            with self.assertRaises(FileExistsError):
                audit.export(self.target)
        report = json.loads((self.target / "hardware-report.json").read_text(encoding="utf-8"))
        self.assertEqual(report, collected)
        self.assertEqual((self.target / "hardware-report.html").read_text(encoding="utf-8"), audit.render(report))
        self.assertEqual(len(list(self.target.iterdir())), 2)

    def test_second_format_failure_leaves_no_report(self):
        self.fixture()
        with patch.object(audit, "collect", return_value=self.collect()), patch.object(
                audit, "render", side_effect=OSError("test failure")):
            with self.assertRaises(OSError):
                audit.export(self.target)
        self.assertFalse(self.target.exists())
        self.assertFalse(list(self.root.glob(".fron-audit-*")))

    def test_competing_directory_survives(self):
        self.fixture()
        publish = audit.publish

        def concurrent_publish(source, dest):
            dest.mkdir()
            publish(source, dest)

        with patch.object(audit, "collect", return_value=self.collect()), patch.object(audit, "publish", concurrent_publish):
            with self.assertRaises(OSError):
                audit.export(self.target)
        self.assertEqual(list(self.target.iterdir()), [])
        self.assertFalse(list(self.root.glob(".fron-audit-*")))

    @unittest.skipUnless(sys.platform == "linux", "требуется ядро Linux")
    def test_native_entry_point(self):
        cmd = [sys.executable, audit.__file__, "--output", str(self.target)]
        subprocess.run(cmd, check=True, capture_output=True)
        report = json.loads((self.target / "hardware-report.json").read_text(encoding="utf-8"))
        self.assertEqual(report["platform"], "linux")
        self.assertEqual(set(report["sections"]), set(audit.TITLES))
        self.assertEqual(report["sections"]["cpu"]["status"], "ok")
        if shutil.which("lsblk"):
            self.assertEqual(report["sections"]["block_devices"]["status"], "ok")
        self.assertEqual((self.target / "hardware-report.html").read_text(encoding="utf-8"), audit.render(report))
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
