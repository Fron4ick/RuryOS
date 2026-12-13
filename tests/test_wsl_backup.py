import hashlib
import io
from pathlib import Path
import subprocess
import sys
import tarfile
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "migration/windows"))
import wsl_backup as wsl


class WslTests(unittest.TestCase):
    def test_digest_checks_tail_and_expected_format(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.tar"
            raw = b"x" * (4 * 1024 * 1024) + b"tail"
            path.write_bytes(raw)
            expected = hashlib.sha256(raw).hexdigest().upper()
            self.assertEqual(wsl.check_digest(path, expected), len(raw))
            with self.assertRaises(ValueError):
                wsl.check_digest(path, expected[:8])
            path.write_bytes(raw[:-1])
            with self.assertRaisesRegex(ValueError, "не совпадает"):
                wsl.check_digest(path, expected)

    def test_slow_read_stops_before_next_block(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "sample.tar"
            path.write_bytes(b"x" * (4 * 1024 * 1024 + 1))
            with self.assertRaisesRegex(TimeoutError, "4194304"):
                wsl.check_digest(path, "0" * 64, iter([0, 21.86]).__next__)

    def test_restore_registration_and_partial_failure(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            archive = root / "test.tar"
            with tarfile.open(archive, "w") as tar:
                member = tarfile.TarInfo("etc/os-release")
                member.size = 4
                tar.addfile(member, io.BytesIO(b"test"))
            dest = root / "new"
            with patch.object(wsl, "distributions", side_effect=[[], ["new"]]), patch.object(wsl.subprocess, "run") as run:
                self.assertEqual(wsl.restore("New", dest, archive), (1, 4))
                run.assert_called_once_with(["wsl.exe", "--import", "New", str(dest.resolve()),
                                             str(archive.resolve()), "--version", "2"], check=True)
            with patch.object(wsl, "distributions", return_value=[]), self.assertRaises(FileExistsError):
                wsl.restore("New", dest, archive)
            with patch.object(wsl, "distributions", return_value=["NEW"]), self.assertRaises(ValueError):
                wsl.restore("New", root / "busy", archive)
            with patch.object(wsl, "distributions", return_value=[]), patch.object(wsl.subprocess, "run",
                    side_effect=subprocess.CalledProcessError(1, "wsl")), self.assertRaisesRegex(ValueError, "прерван"):
                wsl.restore("Partial", root / "partial", archive)
            self.assertTrue((root / "partial").is_dir())
            with patch.object(wsl, "distributions", return_value=[]), self.assertRaises(tarfile.TarError):
                archive.write_bytes(b"broken")
                wsl.restore("Broken", root / "broken", archive)
            self.assertFalse((root / "broken").exists())

    def test_listing_encodings(self):
        for encoding in ("utf-16", "utf-16-le", "utf-8"):
            reply = subprocess.CompletedProcess([], 0, "My Linux\r\n".encode(encoding))
            with patch.object(wsl.subprocess, "run", return_value=reply):
                self.assertEqual(wsl.distributions(), ["My Linux"])

    def test_export_and_verify(self):
        def fake(cmd, **kwargs):
            self.assertEqual(cmd[:3], ["wsl.exe", "--export", "My Linux"])
            with tarfile.open(cmd[-1], "w") as archive:
                item = tarfile.TarInfo("etc/os-release")
                item.size = 4
                archive.addfile(item, io.BytesIO(b"test"))
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "backup.tar"
            with patch.object(wsl, "distributions", side_effect=[["My Linux"], []]), patch.object(wsl.subprocess,"run",fake):
                self.assertEqual(wsl.export("My Linux", out), (1, 4))
            self.assertEqual(wsl.verify(out), (1, 4))
            with self.assertRaises(FileExistsError):
                wsl.export("My Linux", out)

    def test_running_and_invalid_export(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "backup.tar"
            with patch.object(wsl, "distributions", return_value=["Busy"]), self.assertRaises(ValueError):
                wsl.export("Busy", out)
            def broken(cmd, **kwargs):
                Path(cmd[-1]).write_bytes(b"broken")
            with patch.object(wsl, "distributions", side_effect=[["Idle"], []]), patch.object(wsl.subprocess,"run",broken):
                with self.assertRaises(tarfile.TarError):
                    wsl.export("Idle", out)
            self.assertFalse(out.exists())
