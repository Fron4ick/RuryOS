import json
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "migration/windows"))
import migration_backup as migration


class BackupTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.src = self.base / "source"
        self.src.mkdir()
        self.archive = self.base / "private.zip"
        self.dest = self.base / "restored"

    def git(self, root, *args):
        return subprocess.run(["git", "-C", str(root), "-c", "user.name=Fixture",
                               "-c", "user.email=fixture@example.invalid",
                               "-c", "commit.gpgsign=false", *args], check=True,
                              capture_output=True).stdout

    def repo(self):
        self.git(self.src, "init", "-q")
        (self.src / "note").write_bytes(b"initial")
        self.git(self.src, "add", "note")
        self.git(self.src, "commit", "-qm", "base")
        (self.src / "note").write_bytes(b"staged")
        self.git(self.src, "add", "note")
        (self.src / "note").write_bytes(b"unstaged")
        (self.src / "личное.txt").write_bytes(b"untracked")

    def test_roundtrip_through_cli(self):
        self.repo()
        (self.src / "empty").mkdir()
        (self.src / "node_modules").mkdir()
        (self.src / "node_modules/dependency").write_bytes(b"generated")
        for args in (("backup", self.src, self.archive), ("verify", self.archive),
                     ("restore", self.archive, self.dest), ("compare", self.archive, self.dest)):
            subprocess.run([sys.executable, migration.__file__, *args], check=True, capture_output=True)
        for args in (("rev-parse", "HEAD"), ("show", ":note"),
                     ("status", "--porcelain=v1", "--untracked-files=all", "--", "note", "личное.txt")):
            self.assertEqual(self.git(self.src, *args), self.git(self.dest, *args))
        self.assertEqual((self.dest / "note").read_bytes(), b"unstaged")
        self.assertEqual((self.dest / "личное.txt").read_bytes(), b"untracked")
        self.assertTrue((self.dest / "empty").is_dir())
        self.assertFalse((self.dest / "node_modules").exists())
        self.git(self.dest, "fsck", "--full")

    def test_linked_worktree_detected_at_both_ends(self):
        self.repo()
        linked = self.base / "linked"
        self.git(self.src, "worktree", "add", "--detach", str(linked), "HEAD")
        for root in (linked, self.src):
            with self.assertRaisesRegex(ValueError, "worktree"):
                migration.backup(root, self.archive)
            self.assertFalse(self.archive.exists())

    def test_portable_worktree_family(self):
        self.repo()
        family = self.base / "family"
        family.mkdir()
        main = self.src.rename(family / "main")
        branch = family / "ветка feature"
        detached = family / "detached"
        self.git(main, "worktree", "add", "-b", "feature", str(branch))
        self.git(main, "worktree", "add", "--relative-paths", "--detach", str(detached))
        self.git(main, "worktree", "lock", "--reason", "maintenance", str(detached))
        (branch / "note").write_bytes(b"branch index")
        self.git(branch, "add", "note")
        (branch / "note").write_bytes(b"branch working copy")
        (detached / "extra").write_bytes(b"untracked")
        def state(tree):
            return [self.git(tree, *cmd) for cmd in (
                ("rev-parse", "HEAD"), ("rev-parse", "--abbrev-ref", "HEAD"),
                ("show", ":note"), ("status", "--porcelain=v1", "--untracked-files=all"))]
        expected = {tree.name: state(tree) for tree in (main, branch, detached)}
        pointers = {p: p.read_bytes() for p in (branch / ".git", detached / ".git", main / ".git/config")}
        def cli(*args):
            subprocess.run([sys.executable, migration.__file__, *args], check=True, capture_output=True)

        cli("backup", family, self.archive)
        for path, data in pointers.items():
            self.assertEqual(path.read_bytes(), data)
        family.rename(self.base / "offline source")
        moved = self.base / "transferred.zip"
        shutil.copyfile(self.archive, moved)
        cli("verify", moved)
        cli("restore", moved, self.dest)
        cli("compare", moved, self.dest)
        for name, original in expected.items():
            self.assertEqual(state(self.dest / name), original)
            self.git(self.dest / name, "fsck", "--full")
        self.assertEqual((self.dest / branch.name / "note").read_bytes(), b"branch working copy")
        self.assertEqual((self.dest / detached.name / "extra").read_bytes(), b"untracked")
        listing = self.git(self.dest / main.name, "worktree", "list", "--porcelain")
        self.assertIn(b"locked maintenance", listing)
        self.assertEqual(listing.count(b"worktree "), 3)
        self.assertNotIn(b"prunable", listing)

    def test_worktree_mismatched_reverse_pointer_refuses_archive(self):
        self.repo()
        family = self.base / "family"
        family.mkdir()
        main = self.src.rename(family / "main")
        linked = family / "linked"
        self.git(main, "worktree", "add", "--detach", str(linked))
        reverse = main / ".git/worktrees/linked/gitdir"
        original = reverse.read_bytes()
        reverse.write_bytes(str(main / ".git").encode() + b"\n")
        with self.assertRaisesRegex(ValueError, "worktree"):
            migration.backup(family, self.archive)
        self.assertFalse(self.archive.exists())
        reverse.write_bytes(original)
        (linked / "node_modules").mkdir()
        (linked / "node_modules/tracked").touch()
        self.git(linked, "add", "-f", "node_modules/tracked")
        with self.assertRaisesRegex(ValueError, "Tracked"):
            migration.backup(family, self.archive)
        self.assertFalse(self.archive.exists())

    def test_executable_script_survives_transfer(self):
        import worktree_transfer_probe as probe
        import hashlib
        probe.create(self.archive)
        checksum = hashlib.sha256(self.archive.read_bytes()).hexdigest()
        probe.verify(self.archive, checksum)
        with self.assertRaisesRegex(ValueError, "SHA-256"):
            probe.verify(self.archive, "0" * 64)

    def test_tracked_exclusion(self):
        self.repo()
        (self.src / ".venv").mkdir()
        (self.src / ".venv/file").touch()
        self.git(self.src, "add", "-f", ".venv/file")
        with self.assertRaisesRegex(ValueError, "Tracked"):
            migration.backup(self.src, self.archive)

    def test_modified_archive_rejected_before_publication(self):
        (self.src / "file").write_bytes(b"original")
        migration.backup(self.src, self.archive)
        damaged = self.base / "damaged.zip"
        with zipfile.ZipFile(self.archive) as source, zipfile.ZipFile(damaged, "w") as out:
            out.writestr("manifest.json", source.read("manifest.json"))
            out.writestr("data/0", b"modified")
        for operation in (lambda: migration.read_archive(damaged), lambda: migration.restore(damaged, self.dest)):
            with self.assertRaisesRegex(ValueError, "verification failed"):
                operation()
        self.assertFalse(self.dest.exists())

    def test_collision_and_backup_inside_source(self):
        self.dest.mkdir()
        with self.assertRaises(FileExistsError):
            migration.restore(self.archive, self.dest)
        with self.assertRaises(ValueError):
            migration.backup(self.src, self.src / "nested.zip")
        self.archive.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            migration.backup(self.src, self.archive)
        self.assertEqual(self.archive.read_bytes(), b"existing")

    def test_compare_detects_changed_missing_and_extra(self):
        (self.src / "note").write_bytes(b"before")
        migration.backup(self.src, self.archive)
        migration.restore(self.archive, self.dest)
        restored = self.dest / "note"
        restored.write_bytes(b"change")
        with self.assertRaisesRegex(ValueError, "differs: note"):
            migration.read_archive(self.archive, self.dest, compare=True)
        restored.unlink()
        with self.assertRaisesRegex(ValueError, "Missing restored entry: note"):
            migration.read_archive(self.archive, self.dest, compare=True)
        restored.write_bytes(b"before")
        (self.dest / "extra").touch()
        with self.assertRaisesRegex(ValueError, "Unexpected restored entry: extra"):
            migration.read_archive(self.archive, self.dest, compare=True)

    def test_changed_source(self):
        original = migration.snapshot
        def change_after_first(root):
            inventory = original(root)
            if not (root / "added").exists():
                (root / "added").touch()
            return inventory
        with patch.object(migration, "snapshot", change_after_first), self.assertRaisesRegex(ValueError, "changed"):
            migration.backup(self.src, self.archive)
        self.assertFalse(self.archive.exists())

    def test_git_safe_directory_announced_for_external_fs(self):
        # Migration to filesystems without ownership records (exFAT, FAT32)
        # requires Git to trust each opened repository. The snapshot helper
        # must pass -c safe.directory for the project and its parents.
        self.repo()
        captured = {}

        def fake_run(command, env=None, capture_output=False, timeout=None):
            captured.setdefault("commands", []).append(command)
            if "ls-files" in command:
                return subprocess.CompletedProcess(command, 0, stdout=b"")
            return subprocess.CompletedProcess(command, 1)

        with patch.object(migration.subprocess, "run", side_effect=fake_run):
            migration.snapshot(self.src)
        self.assertIn("commands", captured)
        configs = [c for c in captured["commands"] if "config" in c]
        self.assertTrue(configs)
        command = configs[0]
        self.assertEqual(command[0], "git")
        self.assertIn("-c", command)
        self.assertIn(f"safe.directory={self.src}", command)
        self.assertIn("--no-optional-locks", command)

    def test_invalid_archive_names(self):
        for name in ("../escape", "/absolute", "C:/file", "dir:stream", "dir\\file", "CON.txt", "file."):
            with self.subTest(name=name), self.assertRaises(ValueError):
                migration.safe_name(name)
        with zipfile.ZipFile(self.archive, "w") as out:
            out.writestr("manifest.json", json.dumps({"version": 1, "entries": [{"path": "../escape", "kind": "directory"}]}))
        with self.assertRaises(ValueError):
            migration.restore(self.archive, self.dest)
        self.assertFalse(self.dest.exists())
