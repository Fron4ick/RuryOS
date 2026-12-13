import json
from pathlib import Path
import tempfile
import unittest

from installer.virtualbox import restic_drill as drill


class ResticDrillTests(unittest.TestCase):
    def test_exact_snapshot(self):
        identifier = "f" * 64
        row = json.dumps({"message_type": "summary", "snapshot_id": identifier})
        self.assertEqual(drill.snapshot_id('{}\n' + row), identifier)
        for bad in ("", row + "\n" + row, row.replace(identifier, "latest"),
                    row.replace(identifier, "abcd1234")):
            with self.subTest(bad=bad), self.assertRaises(drill.DrillError):
                drill.snapshot_id(bad)

    def test_retention_preview(self):
        plan = '[{"keep":[{"id":"b"}],"remove":[{"id":"a"}]}]'
        both = '[{"id":"b"},{"id":"a"}]'
        drill.check_retention(plan, both, ["a", "b"])
        with self.assertRaises(drill.DrillError):
            drill.check_retention(plan, both, ["b", "a"])
        with self.assertRaises(drill.DrillError):
            drill.check_retention(plan, '[{"id":"b"}]', ["a", "b"])

    def fixture(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        root = Path(tmp.name)
        (root / "binary").write_bytes(b"data")
        (root / "alias").hardlink_to(root / "binary")
        (root / "пустая папка").mkdir()
        return root, drill.manifest(root)

    def test_same_size_damage(self):
        root, tree = self.fixture()
        drill.verify(root, tree)
        (root / "binary").write_bytes(b"Data")
        with self.assertRaisesRegex(drill.DrillError, "mismatch"):
            drill.verify(root, tree)

    def test_extra_or_missing_entry(self):
        root, tree = self.fixture()
        (root / "пустая папка").rmdir()
        with self.assertRaises(drill.DrillError):
            drill.verify(root, tree)
        (root / "пустая папка").mkdir()
        (root / ".hidden").touch()
        with self.assertRaises(drill.DrillError):
            drill.verify(root, tree)

    def test_identical_content_does_not_prove_hard_link(self):
        root, tree = self.fixture()
        (root / "alias").unlink()
        (root / "alias").write_bytes(b"data")
        with self.assertRaisesRegex(drill.DrillError, "hard link"):
            drill.verify(root, tree)
