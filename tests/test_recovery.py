from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from installer.virtualbox.check_recovery import check


class RecoveryTest(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.marker = self.root / "home/.rury-recovery36"
        self.marker.parent.mkdir()
        self.marker.write_bytes(b"after-snapshot-36\n")
        self.timeline = self.root / ".snapshots/5/info.xml"
        for number in (0, 3, 4, 5):
            base = self.root / f".snapshots/{number}/snapshot" if number else self.root
            (base / "etc").mkdir(parents=True)
            (base / "etc/rury-recovery36.conf").write_bytes(b"broken\n" if number == 4 else b"ready\n")
        self.timeline.write_text("<snapshot><cleanup>timeline</cleanup></snapshot>")
        self.mounts = {"/": "/@", "/home": "/@home", "/.snapshots": "/@snapshots"}
        self.failed = ""

    def query(self, tool, action, *args):
        if tool == "findmnt":
            return self.mounts[args[-1]] if args[0] == "FSROOT" else "rw,noatime"
        if tool == "btrfs" and action == "property":
            return "ro=false" if args[1] == "/" else "ro=true"
        if tool == "btrfs" and action == "inspect-internal":
            return "271" if args[-1] == "/" else "256"
        if tool == "systemctl":
            return self.failed if action == "--failed" else "active"
        self.fail(tool)

    def verify(self, old=256):
        return check(3, 4, 5, old, root=self.root, run=self.query)

    def test_restored(self):
        self.assertEqual(self.verify(), [])

    def test_wrong_ids(self):
        self.assertIn("backup root ID", self.verify(271))
        with self.assertRaises(ValueError):
            check(3, 3, 5, 256)

    def test_snapshot_boot_and_nested_home(self):
        self.mounts.update({"/": "/@snapshots/3/snapshot", "/home": "/@"})
        self.assertEqual(self.verify(), ["/", "/home"])

    def test_lost_marker_and_failed_unit(self):
        self.marker.write_bytes(b"older")
        self.failed = "test.socket"
        self.assertEqual(self.verify(), ["home marker", "failed units"])

    def test_manual_snapshot(self):
        self.timeline.write_text("<snapshot/>")
        self.assertEqual(self.verify(), ["timeline policy"])
