from copy import copy
from hashlib import sha256
import os
from pathlib import Path
import stat
from tempfile import TemporaryDirectory
import unittest
import zipfile

from installer.virtualbox import workstation_bundle as bundle


class BundleTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.output = self.root / "source.zip"
        self.dest = self.root / "fron"
        for name in bundle.FILES:
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(f"{name}\r\n".encode())

    def test_reproducible_and_allowlisted(self):
        (self.root / "cli/.env").write_bytes(b"private")
        digest = bundle.build(self.output, self.root)
        launcher = self.root / "cli/fronctl"
        launcher.write_bytes(b"cli/fronctl\n")
        os.utime(launcher, (1000000000, 1000000000))
        self.assertEqual(bundle.build(self.root / "next.zip", self.root), digest)
        self.assertEqual(bundle.verify(self.output, self.dest), digest)
        self.assertEqual(sha256(self.output.read_bytes()).hexdigest(), digest)
        self.assertFalse((self.dest / "cli/.env").exists())
        self.assertTrue((self.dest / "templates/cpp/.clangd").is_file())
        rows = (self.dest / "SHA256SUMS").read_text().splitlines()
        self.assertEqual(len(rows), len(bundle.FILES))
        for row in rows:
            expected, name = row.split("  ")
            self.assertEqual(sha256((self.dest / name).read_bytes()).hexdigest(), expected)
        if os.name == "posix":
            self.assertEqual(stat.S_IMODE((self.dest / "cli/fronctl").stat().st_mode), 0o755)
            self.assertEqual(stat.S_IMODE((self.dest / "cli/main.py").stat().st_mode), 0o644)

    def test_no_overwrite(self):
        bundle.build(self.output, self.root)
        with self.assertRaises(FileExistsError):
            bundle.build(self.output, self.root)
        self.dest.mkdir()
        with self.assertRaises(FileExistsError):
            bundle.verify(self.output, self.dest)
        self.assertFalse(list(self.dest.iterdir()))

    def test_no_missing_or_large_files(self):
        path = self.root / "cli/main.py"
        path.unlink()
        with self.assertRaises(ValueError):
            bundle.build(self.output, self.root)
        path.write_bytes(b"X" * (bundle.LIMIT + 1))
        with self.assertRaises(ValueError):
            bundle.build(self.output, self.root)
        self.assertFalse(self.output.exists())

    def test_unexpected_entry(self):
        bundle.build(self.output, self.root)
        with zipfile.ZipFile(self.output, "a") as archive:
            archive.writestr("../outside", "no")
        with self.assertRaises(ValueError):
            bundle.verify(self.output, self.dest)
        self.assertFalse(self.dest.exists())

    def test_changed_payload_with_valid_zip_crc_or_redirected_mode(self):
        bundle.build(self.output, self.root)
        with zipfile.ZipFile(self.output) as original:
            for tamper in ("body", "mode"):
                other = self.root / f"{tamper}.zip"
                with zipfile.ZipFile(other, "w") as changed:
                    for source in original.infolist():
                        payload = original.read(source)
                        item = copy(source)
                        if item.filename == "cli/fronctl":
                            if tamper == "body":
                                payload = b"changed"
                            else:
                                item.external_attr = (stat.S_IFLNK | 0o755) << 16
                        changed.writestr(item, payload)
                with self.assertRaises(ValueError):
                    bundle.verify(other, self.dest)
        self.assertFalse(self.dest.exists())
