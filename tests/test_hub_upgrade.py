import runpy
import unittest
from pathlib import Path
from unittest.mock import patch


class UpgradeTests(unittest.TestCase):
    def setUp(self):
        with patch.dict("sys.modules", {"fcntl": object()}):
            self.helper = runpy.run_path(str(Path(__file__).resolve().parents[1] / "hub/fron-upgrade"))

    def test_menu(self):
        check = self.helper["synchronized"]
        line = "cmdline: rw rootflags=subvol=/@snapshots/14/snapshot ro"
        menu = f"////linux-cachyos\n{line}\n////linux-cachyos-lts\n{line}"
        self.assertTrue(check(menu, 14))
        self.assertFalse(check(menu, 1))
        self.assertFalse(check(menu.replace("14/", "15/", 1), 14))
        self.assertFalse(check(menu.replace("////", "//"), 14))
        self.assertFalse(check(menu.replace("snapshot ro", "snapshot2 ro"), 14))

    def test_missing(self):
        missing = self.helper["missing"]
        required = missing({})
        self.assertIn("pacman_consistent", required)
        checks = dict.fromkeys(required, True)
        self.assertEqual(missing(checks), [])
        checks["boot_reserve"] = None
        self.assertEqual(missing(checks), ["boot_reserve"])

    @patch("subprocess.run")
    def test_extra_arguments(self, run):
        with patch("os.getuid", return_value=0, create=True), patch("sys.argv", ["helper", "full", "--ignore"]):
            self.assertEqual(self.helper["main"](), 64)
        run.assert_not_called()
