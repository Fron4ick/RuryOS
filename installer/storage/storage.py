"""§7 storage: filesystem utilities and external device backends."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from installer.devtools import toolkit as _tk


PROFILE = Path(__file__).with_name("storage.toml")
PACKAGE_IDS = {"R7-1-018", "R7-2-005", "R7-2-006", "R7-2-007", "R7-2-008", "R7-2-009"}
COMMANDS = {
    "exfatprogs": ("mkfs.exfat",),
    "dosfstools": ("mkfs.fat",),
    "mtools": ("mdir",),
    "e2fsprogs": ("mkfs.ext4",),
    "btrfs-progs": ("btrfs",),
    "xfsprogs": ("mkfs.xfs",),
    "f2fs-tools": ("mkfs.f2fs",),
    "udftools": ("mkudffs",),
    "gvfs": (),
    "gvfs-mtp": (),
    "gvfs-smb": (),
    "nfs-utils": ("mount.nfs", "showmount"),
    "libimobiledevice": ("ideviceinfo",),
    "udisks2": ("udisksctl",),
    "lvm2": ("lvm",),
    "cdrtools": ("mkisofs",),
}

SYSTEM_PATH = _tk.SYSTEM_PATH
PACKAGE_NAME = _tk.PACKAGE_NAME
invoke = _tk.invoke
expect = _tk.expect
smoke = _tk.smoke


def read_profile(path=PROFILE):
    return _tk.read_packages(path, PACKAGE_IDS)


def coverage(packages, installed, find=shutil.which):
    return _tk.coverage(packages, installed, COMMANDS, find)


def versions(project, run):
    run("udisksctl", "dump")
    gvfsd = shutil.which("gvfsd", path=SYSTEM_PATH) or (
        "/usr/lib/gvfsd" if Path("/usr/lib/gvfsd").is_file() else "gvfsd")
    run(gvfsd, "--version")
    run("cryptsetup", "--version")
    run("btrfs", "--version")
    # exfatprogs prints the version correctly but returns status 1.
    if "exfatprogs" not in run("mkfs.exfat", "--version", check=False):
        raise ValueError("mkfs.exfat version unavailable")


CHECKS = (versions,)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="storage", description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        packages = read_profile()
        if args.action == "packages":
            print(" ".join(pkg for row in packages.values() for pkg in row))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-storage-") as tmp:
            root = Path(tmp)
            installed = set(invoke(root, "pacman", "-Qq").splitlines())
            if not installed:
                raise ValueError("empty pacman database")
            result = coverage(packages, installed)
            result_checks = smoke(root, CHECKS) if args.action == "smoke" else {}
        ok = not result["incomplete"] and all(v == "ok" for v in result_checks.values())
        print(json.dumps({"ok": ok, **result, "checks": result_checks}))
        return 0 if ok else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify storage ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
