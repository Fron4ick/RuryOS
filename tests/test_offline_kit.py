import hashlib
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import offline_kit
import install_journal


class OfflineKitTests(unittest.TestCase):
    def test_build_transfer_and_stale_sources(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            book = install_journal.Journal.create(root / "journal.json", {"signatures": {}},
                                                  dry_run=True, preview_digest="a" * 64)
            package = root / "driver-1-1-x86_64.pkg.tar.zst"
            signature = root / (package.name + ".sig")
            package.write_bytes(b"fixture package")
            signature.write_bytes(b"fixture signature")
            archive = root / "kit.zip"

            def cli(*args):
                return subprocess.run([sys.executable, offline_kit.__file__, *args], capture_output=True)

            build = ("build", book.path, root, archive)
            self.assertNotEqual(cli(*build).returncode, 0)
            with patch.object(install_journal.subprocess, "run"):
                install_journal.verify_packages(book, [package])
            result = cli(*build)
            self.assertEqual(result.returncode, 0, result.stderr)
            digest = result.stdout.decode().strip()
            self.assertEqual(digest, hashlib.sha256(archive.read_bytes()).hexdigest())
            self.assertEqual(cli("verify", archive, digest).returncode, 0)
            with zipfile.ZipFile(archive) as kit:
                self.assertIsNone(kit.testzip())
                self.assertEqual(kit.read("packages/" + package.name), package.read_bytes())
                self.assertEqual(kit.read("packages/" + signature.name), signature.read_bytes())
                self.assertIn("docs/INSTALL-PLAN.md", kit.namelist())
            self.assertNotEqual(cli(*build).returncode, 0)
            with archive.open("ab") as stream:
                stream.write(b"changed")
            self.assertNotEqual(cli("verify", archive, digest).returncode, 0)
            archive.unlink()
            for source in (signature, package):
                original = source.read_bytes()
                source.write_bytes(b"changed")
                self.assertNotEqual(cli(*build).returncode, 0)
                self.assertFalse(archive.exists())
                source.write_bytes(original)
            signature.unlink()
            self.assertNotEqual(cli(*build).returncode, 0)
            self.assertFalse(archive.exists())

    def test_kit_contains_both_docs_and_rejects_casefold_duplicate(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            book = install_journal.Journal.create(root / "journal.json", {"signatures": {}},
                                                  dry_run=True, preview_digest="b" * 64)
            package = root / "driver-1-1-x86_64.pkg.tar.zst"
            package.write_bytes(b"fixture package")
            package.with_name(package.name + ".sig").write_bytes(b"fixture signature")
            archive = root / "kit.zip"
            with patch.object(install_journal.subprocess, "run"):
                install_journal.verify_packages(book, [package])
            digest = offline_kit.build(book, root, archive)
            self.assertEqual(digest, hashlib.sha256(archive.read_bytes()).hexdigest())
            with zipfile.ZipFile(archive) as kit:
                self.assertIn("docs/INSTALL-PLAN.md", kit.namelist())
                self.assertIn("docs/INSTALL-JOURNAL.md", kit.namelist())
            # A second package name that differs only by case must be rejected as a duplicate.
            book2 = install_journal.Journal.create(root / "journal2.json", {"signatures": {}},
                                                   dry_run=True, preview_digest="c" * 64)
            upper = root / "DRIVER-1-1-X86_64.pkg.tar.zst"
            upper.write_bytes(b"fixture package")
            upper.with_name(upper.name + ".sig").write_bytes(b"fixture signature")
            with patch.object(install_journal.subprocess, "run"):
                install_journal.verify_packages(book2, [package, upper])
            with self.assertRaises(ValueError):
                offline_kit.build(book2, root, root / "kit2.zip")
            self.assertFalse((root / "kit2.zip").exists())

    def test_build_requires_signatures_done(self):
        with tempfile.TemporaryDirectory() as work:
            root = Path(work)
            book = install_journal.Journal.create(root / "journal.json", {"signatures": {}},
                                                  dry_run=True, preview_digest="d" * 64)
            with self.assertRaises(ValueError):
                offline_kit.build(book, root, root / "kit.zip")


if __name__ == "__main__":
    unittest.main()