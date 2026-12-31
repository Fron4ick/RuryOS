"""Tests for §5 hardware profiles and §6 power profile."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from installer.hardware import hardware
from installer.power import power

ROOT = Path(__file__).resolve().parents[1]


class HardwareProfileTests(unittest.TestCase):
    def test_traceability_against_requirements(self):
        import tomllib
        with (ROOT / "development/requirements.toml").open("rb") as stream:
            req = tomllib.load(stream)["requirements"]
        for name, task in (("graphics", "M04-T01"), ("laptop", "M04-T02"), ("firmware", "M04-T03")):
            self.assertEqual(set(hardware.read_profile(name)), set(req[task]))

    def test_invalid_manifest_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "bad.toml"
            path.write_text("schema = 2\n", encoding="utf-8")
            with self.assertRaises(ValueError):
                hardware.read_profile("graphics", path=path)

    def test_cli_packages_and_report(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(hardware.main(["graphics", "packages"]), 0)
        self.assertIn("mesa", out.getvalue())
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(hardware.main(["firmware", "report"]), 0)
        self.assertIn("R5-3-003", out.getvalue())

    def test_check_refuses_non_linux(self):
        with patch.object(hardware.sys, "platform", "win32"), patch(
                "sys.stderr", new_callable=io.StringIO), patch(
                "sys.stdout", new_callable=io.StringIO):
            self.assertEqual(hardware.main(["graphics", "check"]), 2)


class PowerProfileTests(unittest.TestCase):
    def test_traceability_and_three_profiles(self):
        import tomllib
        data = power.read_profile()
        with (ROOT / "development/requirements.toml").open("rb") as stream:
            req = tomllib.load(stream)["requirements"]
        self.assertEqual(set(data["requirements"]), set(req["M06-T01"]))
        self.assertEqual(set(data["profiles"]), {"Eco", "Balanced", "Performance"})

    def test_plan_is_declarative(self):
        data = power.read_profile()
        plan = power.plan(data)
        self.assertEqual(plan["profiles"]["Eco"]["nvidia_power_mode"], "power-saver")
        self.assertIn("power-profiles-daemon", plan["packages"])
        self.assertIn("Не", plan["policy"])

    def test_cli_check_on_windows_is_rejected(self):
        with patch.object(power.sys, "platform", "win32"), patch(
                "sys.stderr", new_callable=io.StringIO):
            self.assertEqual(power.main(["check"]), 2)


if __name__ == "__main__":
    unittest.main()
