import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "migration/windows"))
import plan_migration as migration


class MigrationPlanTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.root = self.base / "Documents"
        self.root.mkdir()
        self.output = self.base / "preview.json"

    def file(self, name):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"SECRET-CONTENT")

    def test_inventory_and_exclusions(self):
        for name in ("app/.git/config", "app/package-lock.json", "app/node_modules/mod/a",
                     "env/pyvenv.cfg", "env/python.exe", ".ssh/key", "notes.txt", "linked/.git"):
            self.file(name)
        report = migration.plan([self.root])
        data = report["roots"][0]
        self.assertEqual([x["path"] for x in data["files"]], ["app/package-lock.json", "notes.txt"])
        self.assertEqual(data["bytes"], 28)
        self.assertEqual(data["projects"], [{"path": "app", "metadata": "directory"},
                                           {"path": "linked", "metadata": "external_metadata"}])
        self.assertNotIn("SECRET-CONTENT", json.dumps(report))
        self.assertEqual(len(data["excluded"]), 5)

    def test_overlap_and_output_inside_source(self):
        for roots, output in (([self.root, self.root], None), ([self.root, self.base], None),
                              ([self.root], self.root / "plan.json")):
            with self.assertRaises(ValueError):
                migration.plan(roots, output)

    def test_redirected_entry_and_missing_root(self):
        self.file("redirect/hidden.txt")
        with patch.object(migration, "redirected", side_effect=[False, True]):
            result = migration.inspect_root(self.root)
        self.assertEqual(result["excluded"], [{"path": "redirect", "reason": "link_or_offline"}])
        self.assertFalse(result["files"])
        self.assertTrue(migration.inspect_root(self.base / "missing")["issues"])

    def test_cli_export_and_conflict(self):
        self.file("document.txt")
        cmd = [sys.executable, migration.__file__, str(self.root), "--output", str(self.output)]
        subprocess.run(cmd, check=True, capture_output=True)
        before = self.output.read_bytes()
        self.assertEqual(json.loads(before)["roots"][0]["bytes"], 14)
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertEqual(before, self.output.read_bytes())

    def test_partial_preview_exit(self):
        cmd = [sys.executable, migration.__file__, str(self.root), str(self.base / "missing")]
        result = subprocess.run(cmd, capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertEqual(len(json.loads(result.stdout)["roots"]), 2)
