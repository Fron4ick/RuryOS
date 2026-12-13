"""Exercise Restic on disposable Linux fixtures only. No real backup paths accepted."""

import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shutil
import stat
import subprocess
import sys
import tempfile


class DrillError(Exception):
    pass


def manifest(root):
    result = {}
    for item in sorted(root.rglob("*")):
        mode = item.lstat().st_mode
        if stat.S_ISLNK(mode):
            value = ("link", os.readlink(item))
        elif stat.S_ISREG(mode):
            value = ("file", stat.S_IMODE(mode), hashlib.sha256(item.read_bytes()).hexdigest())
        elif stat.S_ISDIR(mode):
            value = ("dir", stat.S_IMODE(mode))
        else:
            raise DrillError("unexpected file type")
        result[item.relative_to(root).as_posix()] = value
    return result


def verify(root, expected):
    if manifest(root) != expected:
        raise DrillError("restored tree mismatch")
    if not (root / "binary").samefile(root / "alias"):
        raise DrillError("hard link lost")


def snapshot_id(output):
    rows = [json.loads(line) for line in output.splitlines()]
    ids = [row.get("snapshot_id") for row in rows if row.get("message_type") == "summary"]
    if len(ids) != 1 or not isinstance(ids[0], str) or not re.fullmatch("[0-9a-f]{64}", ids[0]):
        raise DrillError("missing or ambiguous snapshot ID")
    return ids[0]


def check_retention(preview, remaining, ids):
    groups = json.loads(preview)
    if len(groups) != 1 or len(ids) != 2:
        raise DrillError("unexpected snapshot groups")
    group = groups[0]
    if ([item["id"] for item in group["keep"]] != [ids[1]]
            or [item["id"] for item in group["remove"]] != [ids[0]]):
        raise DrillError("unexpected retention plan")
    if sorted(item["id"] for item in json.loads(remaining)) != sorted(ids):
        raise DrillError("snapshots changed after preview")


def drill():
    executable = shutil.which("restic")
    if not executable or sys.platform != "linux" or os.geteuid() == 0:
        raise DrillError("requires Linux, unprivileged user and restic on PATH")
    executable = str(Path(executable).resolve())
    with tempfile.TemporaryDirectory(prefix="rury-drill-") as temp:
        work = Path(temp)
        repo = work / "repository"
        source = work / "source"
        password = secrets.token_hex(32)

        def run(*args, expected=0, wrong=False):
            env = {"HOME": temp, "TMPDIR": temp, "LANG": "C.UTF-8",
                   "RESTIC_PASSWORD": secrets.token_hex(32) if wrong else password}
            result = subprocess.run(
                [executable, "--no-cache", "-r", str(repo), *args],
                env=env, cwd=work, stdin=subprocess.DEVNULL, capture_output=True,
                text=True, timeout=180,
            )
            if result.returncode != expected:
                raise DrillError(f"{args[0]} exit {result.returncode}, expected {expected}")
            return result.stdout

        run("init")
        run("snapshots", expected=12, wrong=True)
        print("PASS wrong password rejected", flush=True)
        source.mkdir()
        (source / "empty").mkdir()
        (source / ".hidden").touch()
        (source / "binary").write_bytes(secrets.token_bytes(1024 * 1024))
        (source / "alias").hardlink_to(source / "binary")
        note = source / "заметки 1.txt"
        note.write_text("Первая версия", encoding="utf-8")
        note.chmod(0o600)
        (source / "link").symlink_to(note.name)
        previous = source / "old"
        previous.write_bytes(b"recover this")
        versions = {}
        for version in (1, 2):
            if version == 2:
                note.write_text("Обновлено", encoding="utf-8")
                previous.unlink()
                (source / "new").write_bytes(b"added")
            tree = manifest(source)
            key = snapshot_id(run("backup", "--json", "--host", "rury-drill", "source"))
            if key in versions:
                raise DrillError("duplicate snapshot")
            versions[key] = tree
        shutil.rmtree(source)
        preview = run("forget", "--dry-run", "--keep-last", "1", "--json")
        check_retention(preview, run("snapshots", "--json"), list(versions))
        print("PASS retention preview, both snapshots preserved", flush=True)
        run("check", "--read-data")
        for index, (key, tree) in enumerate(versions.items(), 1):
            target = work / f"restored-{index}"
            target.mkdir()
            run("restore", key, "--target", str(target), "--verify")
            verify(target / "source", tree)
            print(f"PASS version {index}, {len(tree)} entries", flush=True)

        # This repository is private to the drill. Flip one byte in a data pack.
        pack = max((repo / "data").glob("*/*"), key=lambda p: p.stat().st_size)
        mode = stat.S_IMODE(pack.stat().st_mode)
        pack.chmod(mode | stat.S_IWUSR)
        with pack.open("r+b") as handle:
            first = handle.read(1)
            handle.seek(0)
            handle.write(bytes([first[0] ^ 1]))
        pack.chmod(mode)
        run("check", "--read-data", expected=1)
        pack.chmod(mode | stat.S_IWUSR)
        with pack.open("r+b") as handle:
            handle.write(first)
        pack.chmod(mode)
        run("check", "--read-data")
        print("PASS damaged pack rejected and repaired copy verified")


if __name__ == "__main__":
    try:
        if len(sys.argv) != 1:
            raise DrillError("no arguments accepted")
        drill()
    except DrillError as exc:
        sys.exit(str(exc))
    except (OSError, ValueError, KeyError, TypeError, AttributeError, subprocess.SubprocessError) as exc:
        sys.exit(type(exc).__name__)
