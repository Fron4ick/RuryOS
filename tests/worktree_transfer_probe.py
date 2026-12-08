"""Two-host acceptance probe for an archive created from synthetic Git worktrees."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import platform
import subprocess
import sys
import tempfile
import zipfile

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "migration/windows"))
import migration_backup as migration


def git(tree, *args):
    env = {k: v for k, v in os.environ.items() if not k.upper().startswith("GIT_")}
    env.update(GIT_CONFIG_NOSYSTEM="1", GIT_CONFIG_GLOBAL=os.devnull)
    return subprocess.run(
        ["git", "--no-optional-locks", "-C", str(tree), "-c", "user.name=RuryOS test",
         "-c", "user.email=fixture@example.invalid", "-c", "core.autocrlf=false", *args],
        env=env, capture_output=True, check=True, timeout=60).stdout


def create(archive):
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        main = root / "main"
        main.mkdir()
        git(main, "init", "--template=", "-b", "main")
        script = main / "run.sh"
        script.write_bytes(b"#!/bin/sh\nexit 0\n")
        script.chmod(0o700)
        (main / "note").write_bytes(b"initial")
        git(main, "add", "note", "run.sh")
        git(main, "update-index", "--chmod=+x", "run.sh")
        git(main, "commit", "-qm", "base")
        feature = root / "ветка feature"
        git(main, "worktree", "add", "-b", "feature", str(feature))
        git(main, "worktree", "add", "--detach", str(root / "detached"))
        git(main, "worktree", "lock", "--reason", "fixture", str(root / "detached"))
        (feature / "note").write_bytes(b"index")
        git(feature, "add", "note")
        (feature / "note").write_bytes(b"working")
        (root / "detached" / "extra").write_bytes(b"untracked")
        migration.backup(root, archive)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(archive, digest):
    with archive.open("rb") as stream:
        actual = hashlib.file_digest(stream, "sha256").hexdigest()
    require(actual == digest.lower(), "SHA-256 архива отличается")
    with zipfile.ZipFile(archive) as source:
        rows = json.loads(source.read("manifest.json"))["entries"]
    modes = {r["path"]: r["executable"] for r in rows if r["kind"] == "file"}
    with tempfile.TemporaryDirectory() as work:
        dest = Path(work) / "restored"
        migration.restore(archive, dest)
        migration.read_archive(archive, dest, compare=True)
        for folder, branch, status in (("main", "main", b""), ("ветка feature", "feature", b"MM note"),
                                       ("detached", "HEAD", b"?? extra")):
            tree = dest / folder
            require(modes[folder + "/run.sh"] and not modes[folder + "/note"], "Неверные режимы в ZIP")
            require(git(tree, "rev-parse", "--abbrev-ref", "HEAD").strip().decode() == branch, "Неверная ветка")
            require(git(tree, "status", "--porcelain").rstrip() == status, "Неверное состояние рабочего дерева")
            git(tree, "fsck", "--full")
        feature = dest / "ветка feature"
        require(git(feature, "show", ":note") == b"index" and (feature / "note").read_bytes() == b"working",
                "Изменился индекс или содержимое рабочего файла")
        require((dest / "detached/extra").read_bytes() == b"untracked", "Изменился неотслеживаемый файл")
        listing = git(dest / "main", "worktree", "list", "--porcelain")
        require(listing.count(b"worktree ") == 3 and b"locked fixture" in listing and b"prunable" not in listing,
                "Неверный список рабочих деревьев")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("create").add_argument("archive", type=Path)
    check = commands.add_parser("verify")
    check.add_argument("archive", type=Path)
    check.add_argument("sha256")
    args = parser.parse_args()
    if args.action == "create":
        create(args.archive)
        with args.archive.open("rb") as stream:
            print(hashlib.file_digest(stream, "sha256").hexdigest())
    else:
        verify(args.archive, args.sha256)
        print(f"OK: {platform.system()}, Python {platform.python_version()}, 3 worktrees")


if __name__ == "__main__":
    main()
