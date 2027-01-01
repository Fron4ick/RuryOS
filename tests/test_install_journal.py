import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import install_journal as journal


STAGES = {
    "preflight": {"description": "Проверка цели"},
    "partition": {"description": "Разметка", "depends": ["preflight"]},
    "format": {"description": "Форматирование", "depends": ["partition"]},
    "packages": {"description": "Установка пакетов", "depends": ["format"]},
    "bootloader": {"description": "Загрузчик", "depends": ["format"]},
    "finalize": {"description": "Итог", "depends": ["packages", "bootloader"]},
}


class JournalTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.path = Path(self.tmp.name) / "install-journal.json"

    def test_order_and_resume(self):
        self.assertEqual(journal.order(STAGES)[0], "preflight")
        self.assertEqual(journal.order(STAGES)[-1], "finalize")
        self.assertEqual(journal.order(STAGES).index("format"),
                         min(journal.order(STAGES).index(n) for n in ("format", "packages", "bootloader")))
        book = journal.Journal.create(self.path, STAGES)
        self.assertEqual(book.next_stages(), ["preflight"])
        book.set("preflight", "DONE")
        book.set("partition", "RUNNING")
        book.set("partition", "DONE")
        self.assertEqual(book.next_stages(), ["format"])
        reloaded = journal.Journal.load(self.path)
        self.assertEqual(reloaded.data["stages"]["partition"]["status"], "DONE")
        self.assertEqual(reloaded.data["stages"]["partition"]["attempts"], 1)

    def test_package_batch_retry_invalidates_review(self):
        stages = {"signatures": {}, "review": {"depends": ["signatures"]}}
        book = journal.Journal.create(self.path, stages, dry_run=True, preview_digest="a" * 64)
        packages = [self.path.parent / name for name in ("alpha.pkg.tar.zst", "beta.pkg.tar.zst")]
        for package in packages:
            package.write_bytes(package.name.encode())
            package.with_name(package.name + ".sig").write_bytes(b"fixture-signature")

        def verify(cmd, **kwargs):
            self.assertEqual(cmd[:2], ["/usr/bin/pacman-key", "--verify"])
            self.assertEqual(Path(cmd[2]).read_bytes(), b"fixture-signature")
            self.assertIn(Path(cmd[3]).read_bytes(), [p.read_bytes() for p in packages])

        with patch.object(journal.subprocess, "run", side_effect=verify) as run:
            journal.verify_packages(book, packages)
            self.assertEqual(run.call_count, 2)
        entries = book.data["stages"]["signatures"]["detail"]["packages"]
        self.assertEqual(entries[1]["sha256"], hashlib.sha256(packages[1].read_bytes()).hexdigest())
        book.set("review", "DONE")
        with patch.object(journal.subprocess, "run", side_effect=[None, subprocess.CalledProcessError(1, "verify")]):
            with self.assertRaises(subprocess.CalledProcessError):
                journal.verify_packages(book, packages)
        saved = journal.Journal.load(self.path).data["stages"]
        self.assertEqual(saved["signatures"]["status"], "FAILED")
        self.assertEqual(saved["signatures"]["detail"], {})
        self.assertEqual(saved["review"]["status"], "PENDING")
        packages[0].with_name(packages[0].name + ".sig").unlink()
        with self.assertRaises(ValueError):
            journal.verify_packages(book, packages)
        reply = subprocess.run([sys.executable, journal.__file__, "set", str(self.path), "signatures", "DONE"],
                               capture_output=True)
        self.assertNotEqual(reply.returncode, 0)

    def test_dependency_guard(self):
        book = journal.Journal.create(self.path, STAGES)
        with self.assertRaisesRegex(ValueError, "[Зз]ависимости"):
            book.set("format", "RUNNING")
        with self.assertRaises(ValueError):
            book.set("missing", "DONE")
        with self.assertRaises(ValueError):
            book.set("preflight", "UNKNOWN")
        with self.assertRaises(ValueError):
            journal.order({"a": {"depends": ["b"]}, "b": {"depends": ["a"]}})

    def test_retry_and_rollback(self):
        book = journal.Journal.create(self.path, STAGES)
        book.set("preflight", "DONE")
        book.set("partition", "RUNNING")
        book.set("partition", "FAILED", {"error": "нет места"})
        book.set("partition", "RUNNING")
        book.set("partition", "DONE")
        self.assertEqual(book.data["stages"]["partition"]["attempts"], 2)
        book.set("format", "ROLLED_BACK")
        self.assertIn("format", [n for n in book.data["order"]
                                 if book.data["stages"][n]["status"] == "ROLLED_BACK"])

    def test_rerun_resets_dependents(self):
        book = journal.Journal.create(self.path, STAGES)
        for name in ("preflight", "partition", "format", "packages", "bootloader", "finalize"):
            book.set(name, "DONE")
        reset = book.rerun("format")
        self.assertEqual(reset, ["format", "packages", "bootloader", "finalize"])
        self.assertEqual(book.next_stages(), ["format"])

    def test_secrets_are_redacted(self):
        book = journal.Journal.create(self.path, STAGES)
        book.set("preflight", "DONE", {"luks_passphrase": "hunter2", "note": "ok",
                                       "nested": {"api_key": "abc", "device": "/dev/nvme0n1"}})
        raw = self.path.read_text(encoding="utf-8")
        self.assertNotIn("hunter2", raw)
        self.assertNotIn("abc", raw)
        self.assertIn("ok", raw)
        self.assertIn("/dev/nvme0n1", raw)
        self.assertIn("[скрыто]", raw)

    def test_dry_run_flag_and_atomic_write(self):
        book = journal.Journal.create(self.path, STAGES, dry_run=True)
        self.assertTrue(book.data["dry_run"])
        self.assertEqual(sorted(p.name for p in Path(self.tmp.name).iterdir()), ["install-journal.json"])
        with self.assertRaises(OSError):
            journal.Journal.load(self.path.parent / "missing.json")

    def test_cli_round_trip(self):
        stages_file = Path(self.tmp.name) / "stages.json"
        stages_file.write_text(json.dumps(STAGES), encoding="utf-8")
        run = [sys.executable, journal.__file__]
        self.assertEqual(subprocess.run(run + ["init", str(self.path), str(stages_file)],
                                        capture_output=True).returncode, 0)
        self.assertNotEqual(subprocess.run(run + ["init", str(self.path), str(stages_file)],
                                           capture_output=True).returncode, 0)
        subprocess.run(run + ["set", str(self.path), "preflight", "DONE"], check=True, capture_output=True)
        reply = subprocess.run(run + ["next", str(self.path)], check=True, capture_output=True, text=True)
        self.assertEqual(reply.stdout.strip(), "partition")
        report = subprocess.run(run + ["report", str(self.path)], check=True, capture_output=True, text=True)
        self.assertIn("Незавершённые:", report.stdout)

    def test_verify_packages_requires_preview_journal(self):
        book = journal.Journal.create(self.path, {"signatures": {}}, dry_run=False)
        package = self.path.parent / "alpha.pkg.tar.zst"
        package.write_bytes(b"fixture")
        package.with_name(package.name + ".sig").write_bytes(b"sig")
        with self.assertRaisesRegex(ValueError, "предпросмотр"):
            journal.verify_packages(book, [package])
        book2 = journal.Journal.create(self.path.parent / "dry.json", {"signatures": {}},
                                       dry_run=True)
        with self.assertRaisesRegex(ValueError, "предпросмотр"):
            journal.verify_packages(book2, [package])

    def test_create_accepts_string_path(self):
        """Регрессия VM-прогона: путь-строка должен приводиться к Path."""
        book = journal.Journal.create(str(self.path), STAGES, dry_run=True)
        self.assertEqual(book.path, self.path)
        self.assertEqual(journal.Journal.load(str(self.path)).path, self.path)

    def test_cli_rollback_action(self):
        book = journal.Journal.create(self.path, STAGES)
        book.set("preflight", "DONE")
        book.set("partition", "DONE")
        run = [sys.executable, journal.__file__]
        reply = subprocess.run(run + ["rollback", str(self.path), "partition"],
                               check=True, capture_output=True, text=True)
        self.assertIn("ROLLED_BACK", reply.stdout)
        self.assertEqual(journal.Journal.load(self.path).data["stages"]["partition"]["status"], "ROLLED_BACK")


if __name__ == "__main__":
    unittest.main()
