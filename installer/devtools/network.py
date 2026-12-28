"""Check the §12.11 network tools offline."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from installer.devtools import toolkit as _tk

PROFILE = Path(__file__).with_name("network.toml")
PACKAGE_IDS = {"R12-11-002", "R12-11-003", "R12-11-004", "R12-11-005", "R12-11-006", "R12-11-007", "R12-11-008", "R12-11-009", "R12-11-010", "R12-11-011", "R12-11-012"}
COMMANDS = {
    "wireshark-qt": ("wireshark",),
    "bind": ("dig",),
    "wireguard-tools": ("wg",),
    "httpie": ("http",),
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
    run("wireshark", "--version")
    run("nmap", "--version")
    run("iperf3", "--version")
    run("tcpdump", "--version")
    run("mtr", "--version")
    run("dig", "-v")
    run("traceroute", "--version")
    run("wg", "--version")
    run("openvpn", "--version")
    run("http", "--version")
    run("bruno", "--version")


CHECKS = (versions,)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="network", description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        packages = read_profile()
        if args.action == "packages":
            print(" ".join(pkg for row in packages.values() for pkg in row))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-network-") as tmp:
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
        print(f"Cannot verify the network tools ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
