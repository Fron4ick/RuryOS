"""Check the §12.9 database tools offline."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from installer.devtools import toolkit as _tk

PROFILE = Path(__file__).with_name("databases.toml")
PACKAGE_IDS = {"R12-9-002", "R12-9-003", "R12-9-004", "R12-9-005", "R12-9-006", "R12-9-007", "R12-9-008"}
COMMANDS = {
    "sqlite": ("sqlite3",),
    "postgresql": ("psql",),
    "mariadb": ("mariadb",),
    "valkey": ("valkey-server",),
    "mongodb-bin": ("mongod",),
    "duckdb": ("duckdb",),
    "dbeaver": ("dbeaver",),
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
    run("sqlite3", "--version")
    run("psql", "--version")
    run("mariadb", "--version")
    run("valkey-server", "--version")
    run("mongod", "--version")
    run("duckdb", "--version")
    run("dbeaver", "--version")


CHECKS = (versions,)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="databases", description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        packages = read_profile()
        if args.action == "packages":
            print(" ".join(pkg for row in packages.values() for pkg in row))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-databases-") as tmp:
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
        print(f"Cannot verify the database tools ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
