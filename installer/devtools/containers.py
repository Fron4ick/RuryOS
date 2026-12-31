"""Check the §12.10 container and virtualization tools offline."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from installer.devtools import toolkit as _tk

PROFILE = Path(__file__).with_name("containers.toml")
PACKAGE_IDS = {"R12-10-002", "R12-10-003", "R12-10-004", "R12-10-005", "R12-10-006", "R12-10-007", "R12-10-008", "R12-10-009", "R12-10-010", "R12-10-011"}
COMMANDS = {
    "podman": ("podman",),
    "buildah": ("buildah",),
    "skopeo": ("skopeo",),
    "podman-compose": ("podman-compose",),
    "distrobox": ("distrobox",),
    "qemu-full": ("qemu-system-x86_64",),
    "libvirt": ("virsh",),
    "virt-manager": ("virt-manager",),
    "edk2-ovmf": (),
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
    run("podman", "--version")
    run("buildah", "--version")
    run("skopeo", "--version")
    run("podman-compose", "--version")
    run("distrobox", "--version")
    run("qemu-system-x86_64", "--version")
    run("virsh", "--version")
    run("virt-manager", "--version")


CHECKS = (versions,)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="containers", description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        packages = read_profile()
        if args.action == "packages":
            print(" ".join(pkg for row in packages.values() for pkg in row))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-containers-") as tmp:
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
        print(f"Cannot verify the container tools ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
