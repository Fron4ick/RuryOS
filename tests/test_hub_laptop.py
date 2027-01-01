import tempfile
import unittest
from pathlib import Path

from hub import laptop


class LaptopDataTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def write(self, filename, value):
        path = self.root / filename
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(value, encoding="utf-8")

    def test_model_prefers_product_with_family(self):
        self.write("sys/class/dmi/id/product_name", "GIGABYTE GAMING A16 3VH\n")
        self.write("sys/class/dmi/id/product_family", "GIGABYTE GAMING\n")
        self.assertEqual(laptop.model(self.root), "GIGABYTE GAMING A16 3VH")

    def test_model_appends_family_when_not_in_product(self):
        self.write("sys/class/dmi/id/product_name", "Gaming A16\n")
        self.write("sys/class/dmi/id/product_family", "GIGABYTE GAMING\n")
        self.assertEqual(laptop.model(self.root), "Gaming A16 (GIGABYTE GAMING)")

    def test_cpu_and_ram(self):
        self.write("proc/cpuinfo", "processor : 0\nmodel name : AMD Ryzen 7 260\n")
        self.write("proc/meminfo", "MemTotal:       32859680 kB\n")
        self.assertEqual(laptop.cpu_model(self.root), "AMD Ryzen 7 260")
        self.assertAlmostEqual(laptop.ram_gib(self.root), 31.3, delta=0.1)

    def test_gpus_with_lspci_and_driver(self):
        for card, slot, driver in (("card0", "0000:01:00.0", "nvidia"), ("card1", "0000:65:00.0", "amdgpu")):
            self.write(f"sys/class/drm/{card}/device/uevent", f"PCI_SLOT_NAME={slot}\n")
            driver_dir = self.root / f"sys/class/drm/{card}/device/driver"
            driver_dir.mkdir(parents=True)
            (driver_dir).resolve()  # resolve creates no link; create symlink instead
        # symlink driver -> ../../drivers/amdgpu
        import os
        for card, driver in (("card0", "nvidia"), ("card1", "amdgpu")):
            target = self.root / "sys/bus/pci/drivers" / driver
            target.mkdir(parents=True, exist_ok=True)
            link = self.root / f"sys/class/drm/{card}/device/driver"
            link.rmdir()
            os.symlink(target, link)
        def fake_lspci():
            return ("01:00.0 VGA compatible controller [0300]: NVIDIA GB206M [GeForce RTX 5060 Max-Q]\n"
                    "65:00.0 VGA compatible controller [0300]: AMD Radeon 780M\n"
                    "66:00.0 Display controller [0380]: Intel Placeholder\n")
        rows = laptop.gpus(self.root, fake_lspci)
        self.assertEqual(len(rows), 3)
        self.assertIn("GeForce RTX 5060", rows[0][0])
        self.assertIn("nvidia", rows[0][1])
        self.assertIn("amdgpu", rows[1][1])
        self.assertIn("не загружен", rows[2][1])

    def test_temperatures_valid_only(self):
        self.write("sys/class/thermal/thermal_zone0/type", "k10temp\n")
        self.write("sys/class/thermal/thermal_zone0/temp", "45500\n")
        self.write("sys/class/thermal/thermal_zone1/type", "acpitz\n")
        self.write("sys/class/thermal/thermal_zone1/temp", "invalid\n")
        rows = laptop.temperatures(self.root)
        self.assertEqual(rows, [("k10temp", 45)])

    def test_battery_health_and_cycles(self):
        self.write("sys/class/power_supply/BAT1/type", "Battery\n")
        self.write("sys/class/power_supply/BAT1/capacity", "62\n")
        self.write("sys/class/power_supply/BAT1/status", "Charging\n")
        self.write("sys/class/power_supply/BAT1/cycle_count", "142\n")
        self.write("sys/class/power_supply/BAT1/charge_full", "4569000\n")
        self.write("sys/class/power_supply/BAT1/charge_full_design", "4890000\n")
        bat = laptop.battery(self.root)
        self.assertEqual(bat["capacity"], "62")
        self.assertEqual(bat["cycles"], "142")
        self.assertAlmostEqual(bat["health"], 93.4, delta=0.1)

    def test_wifi_requires_wireless_flag(self):
        self.write("sys/class/net/wlp1s0/device/uevent", "DRIVER=rtw89_8852ce\n")
        (self.root / "sys/class/net/wlp1s0/wireless").mkdir(parents=True)
        self.write("sys/class/net/wlp1s0/carrier", "1\n")
        self.write("sys/class/net/enp2s0/device/uevent", "DRIVER=r8169\n")
        target = self.root / "sys/bus/pci/drivers/rtw89_8852ce"
        target.mkdir(parents=True, exist_ok=True)
        import os
        os.symlink(target, self.root / "sys/class/net/wlp1s0/device/driver")
        rows = laptop.wifi(self.root)
        self.assertEqual(rows, [("wlp1s0", "rtw89_8852ce", True)])

    def test_report_aggregates_rows(self):
        self.write("sys/class/dmi/id/product_name", "GIGABYTE GAMING A16 3VH\n")
        self.write("proc/cpuinfo", "model name : AMD Ryzen 7 260\n")
        self.write("proc/meminfo", "MemTotal: 32859680 kB\n")
        data = laptop.report(self.root, lambda: "")
        self.assertEqual(data["model"], "GIGABYTE GAMING A16 3VH")
        self.assertEqual(data["cpu"], "AMD Ryzen 7 260")
        self.assertIsInstance(data["ram_gib"], float)
        self.assertIsInstance(data["gpus"], list)
        self.assertFalse(data["mux"]["detected"])
        self.assertTrue(data["notes"])


if __name__ == "__main__":
    unittest.main()