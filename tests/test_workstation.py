import json
from pathlib import Path
import sys
import tempfile
import tomllib
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "installer/workstation"))
import workstation as ws


class WorkstationTests(unittest.TestCase):
    def test_requirements(self):
        req = tomllib.loads((ROOT / "development/requirements.toml").read_text(encoding="utf-8"))
        lines = (ROOT / "SPECIFICATION.md").read_text(encoding="utf-8").splitlines()
        ids = {rid for rid, (start, end) in req["requirements"]["M07-T05"].items()
               if start == end and lines[start-1].startswith("|")}
        self.assertEqual(ids, set(ws.PROFILE))
        self.assertEqual(len(ws.coverage({})["missing"]), 42)

    def test_partial(self):
        audit = ws.coverage({"firefox": "1", "ghostty": "1"})
        self.assertEqual(audit["complete"], 1)
        self.assertFalse(audit["rows"]["R9-008"]["complete"])
        self.assertIn("zen-browser-bin", audit["missing"])
        self.assertNotIn("firefox", audit["missing"])
        json.dumps(audit)

    def test_idempotent(self):
        all_installed = dict.fromkeys(ws.coverage({})["missing"], "1")
        with patch.object(ws, "inventory", return_value=all_installed), patch.object(ws, "vm_guard") as guard, patch.object(ws.subprocess, "run") as process:
            self.assertEqual(ws.execute("apply-vm")["action"], "unchanged")
            guard.assert_not_called()
            process.assert_not_called()

    def test_policy(self):
        config = ws.strict_config("SigLevel = Required DatabaseOptional\nDisableDownloadTimeout\nParallelDownloads = 5\n[cachyos]\nSigLevel = Optional TrustAll\n")
        self.assertNotIn("TrustAll", config)
        self.assertNotIn("DisableDownloadTimeout", config)
        self.assertIn("ParallelDownloads = 5", config)
        self.assertEqual(config.count("TrustedOnly"), 2)
        secure = "PackageRequired\nPackageTrustedOnly"
        with patch.object(ws, "run", side_effect=["core", secure, ""]):
            ws.verify_policy("test")
        for responses in [["unlisted"], ["core", ""], ["core", secure, "PackageOptional"],
                          ["core", secure, secure + "\nPackageTrustAll"]]:
            with patch.object(ws, "run", side_effect=responses), self.assertRaises(ValueError):
                ws.verify_policy("test")

    def test_plan_rejects_replacement(self):
        valid = "extra yazi 1 43 " + "a" * 64
        self.assertEqual(ws.transaction(valid, ["yazi"], {})["yazi"]["bytes"], 43)
        for text in ["", valid.replace("extra", "other"), valid + "\n" + valid, valid.replace("43", "-3"),
                     valid + "\ncore existing 2 17 " + "a" * 64, valid[:-1]]:
            with self.assertRaises(ValueError):
                ws.transaction(text, ["yazi"], {"existing": "1"})

    def test_guard_before_install(self):
        with patch.object(ws, "inventory", return_value={}), patch.object(ws, "vm_guard", side_effect=ValueError), patch.object(ws.subprocess, "run") as process:
            with self.assertRaises(ValueError):
                ws.execute("apply-vm")
            process.assert_not_called()

    def test_manifest_validation(self):
        source = Path(ws.__file__).with_name("workstation.toml").read_text(encoding="utf-8")
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.toml"
            for bad in ['["--sysroot"]', '["-U"]', '["one two"]', '["zed", "zed"]', '[]', '[false]']:
                path.write_text(source.replace('["zed"]', bad), encoding="utf-8")
                with self.assertRaises(ValueError):
                    ws.read_profile(path)
            path.write_text(source.replace('R9-002', 'R9-099'), encoding="utf-8")
            with self.assertRaises(ValueError):
                ws.read_profile(path)

    def simulate(self, answers, after, *, expect_failure=False):
        before = {"saved": "1"}
        folder = tempfile.TemporaryDirectory()
        with patch.object(ws, "PROFILE", {"R9-004": ["yazi"]}), patch.object(
            ws, "inventory", side_effect=[before, before, after]
        ), patch.object(ws, "vm_guard"), patch.object(ws, "verify_policy"), patch.object(
            ws, "run", side_effect=answers
        ), patch.object(ws.subprocess, "run") as process, patch.object(
            ws.tempfile, "TemporaryDirectory", return_value=folder
        ), patch.object(Path, "read_text", return_value="SigLevel = Required"):
            if expect_failure:
                with self.assertRaises(ValueError):
                    ws.execute("apply-vm")
                self.assertEqual(process.call_count, 1)
            else:
                result = ws.execute("apply-vm")
                self.assertEqual(result["complete"], 1)
                self.assertEqual(result["snapshot"], 12)
                self.assertEqual(process.call_count, 2)
                self.assertIn("-S", process.call_args_list[1].args[0])
            self.assertIn("-Sw", process.call_args_list[0].args[0])

    def test_apply_and_snapshot(self):
        line = "extra yazi 1 43 " + "a" * 64
        cached = line.replace("43", "0")
        self.simulate([line, cached, "12"], {"saved": "1", "yazi": "1"})
        self.simulate([line, cached, ""], {}, expect_failure=True)
        for bad in (line, cached.replace(" 1 ", " 2 "), cached[:-1] + "b", cached.replace("extra", "core")):
            self.simulate([line, bad], {}, expect_failure=True)
