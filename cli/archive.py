"""File recovery into a new directory. Never restore over a live system."""

import json
import os
from pathlib import Path
import re
import stat
import subprocess


def location(path):
    resolved = path.resolve(strict=True)
    if path.absolute() != resolved:
        raise ValueError("ambiguous path")
    return resolved


def inputs(repo, secret, tree, *, restore=False):
    repo, secret = map(location, (repo, secret))
    tree = location(tree.parent) / tree.name if restore else location(tree)
    info = secret.stat()
    if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or info.st_nlink != 1
            or info.st_mode & 0o077 or not info.st_size):
        raise ValueError("password file must be private")
    if (not restore and not tree.is_dir()) or not repo.is_dir() or not (repo / "config").is_file():
        raise ValueError("expected directory and initialized local repository")
    if (repo.is_relative_to(tree) or tree.is_relative_to(repo)
            or secret.is_relative_to(tree) or secret.is_relative_to(repo)):
        raise ValueError("overlap")
    return repo, secret, tree


def restic(repo, secret, *args, cwd=None):
    proc = subprocess.run(["restic", "--no-cache", "--repo", str(repo),
                           "--password-file", str(secret), *args], cwd=cwd,
                          text=True, capture_output=True, stdin=subprocess.DEVNULL,
                          env={"PATH": "/usr/bin", "LANG": "C.UTF-8"})
    if proc.returncode:
        raise RuntimeError(f"restic {args[0]} failed (exit {proc.returncode})")
    return proc.stdout


def disks(path):
    """Resolve the block stack, including partitions and dm-crypt, on the guest."""
    def query(*args):
        return subprocess.check_output(args, text=True, timeout=15,
                                       env={"PATH": "/usr/bin", "LC_ALL": "C"}).strip()

    source = query("findmnt", "-no", "SOURCE", "--target", str(path)).partition("[")[0]
    if not source.startswith("/dev/"):
        raise ValueError("cannot establish backing disk")
    devices = query("lsblk", "-s", "-nrpo", "NAME,TYPE", source)
    found = {row.split()[0] for row in devices.splitlines() if row.endswith(" disk")}
    if not found:
        raise ValueError("cannot establish backing disk")
    return found


def backup(repo, secret, source, lab=False):
    repo, secret, source = inputs(repo, secret, source)
    if not lab and disks(repo) & (disks(source) | disks(Path("/"))):
        raise ValueError("use a separate repository disk")
    output = restic(repo, secret, "backup", "--json", "--one-file-system",
                    "--host", "fron", "--tag", "fronctl", "--", source.name, cwd=source.parent)
    snapshots = [item.get("snapshot_id") for item in map(json.loads, output.splitlines())
                 if item.get("message_type") == "summary"]
    if len(snapshots) != 1 or not re.fullmatch("[a-f0-9]{64}", snapshots[0] or ""):
        raise ValueError("unexpected backup result")
    restic(repo, secret, "check", "--read-data")
    return {"snapshot": snapshots[0], "check": "read-data", "lab": lab,
            "independent_physical_device_verified": False}


def rollback(repo, secret, snapshot, target):
    if not re.fullmatch("[a-f0-9]{64}", snapshot):
        raise ValueError("full snapshot ID required")
    if not target.name or target.name == ".." or os.path.lexists(target):
        raise ValueError("destination already exists")
    repo, secret, destination = inputs(repo, secret, target, restore=True)
    records = json.loads(restic(repo, secret, "snapshots", "--json", "--tag", "fronctl"))
    if not any(row.get("id") == snapshot and "fronctl" in row.get("tags", []) for row in records):
        raise ValueError("unknown snapshot")
    destination.mkdir(mode=0o700)
    restic(repo, secret, "restore", snapshot, "--target", str(destination),
           "--overwrite", "never", "--verify")
    return {"snapshot": snapshot, "verified": True}
