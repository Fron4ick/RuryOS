"""Shared offline check toolkit for the §12 language and tool profiles."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib


SYSTEM_PATH = "/usr/bin:/bin:/usr/bin/vendor_perl:/usr/bin/site_perl:/usr/bin/core_perl"
PACKAGE_NAME = r"[a-z0-9][a-z0-9.+@_-]*"


def invoke(directory, *cmd, check=True, **env):
    return subprocess.run(
        cmd, cwd=directory, stdin=subprocess.DEVNULL, text=True, capture_output=True,
        check=check, timeout=600,
        env={"PATH": SYSTEM_PATH, "LC_ALL": "C.UTF-8", "HOME": str(directory),
             "TMPDIR": str(directory), "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_TERMINAL_PROMPT": "0", "GIT_CEILING_DIRECTORIES": str(directory.parent),
             "DEBUGINFOD_URLS": "", **env},
    ).stdout.strip()


def expect(value, expected):
    if value != expected:
        raise ValueError("unexpected output")


def read_packages(path, ids):
    """Read a flat package profile keyed exactly by the requirement IDs in `ids`."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    packages = data.get("packages")
    if (data.get("schema") != 1 or not isinstance(packages, dict)
            or set(packages) != set(ids)):
        raise ValueError("invalid profile")
    for row in packages.values():
        if not isinstance(row, list) or not row:
            raise ValueError("empty package row")
        seen = set()
        for name in row:
            if (not isinstance(name, str) or not re.fullmatch(PACKAGE_NAME, name)
                    or name in seen):
                raise ValueError("unsafe or duplicate package")
            seen.add(name)
    return packages


def coverage(packages, installed, commands, find=shutil.which):
    missing, binaries, incomplete = [], [], []
    for rid, row in packages.items():
        absent = [pkg for pkg in row if pkg not in installed]
        unavailable = [cmd for pkg in row for cmd in commands.get(pkg, (pkg,))
                       if not find(cmd, path=SYSTEM_PATH)]
        if absent or unavailable:
            incomplete.append(rid)
        missing.extend(absent)
        binaries.extend(unavailable)
    return {"complete": len(packages) - len(incomplete), "total": len(packages),
            "incomplete": incomplete, "missing": missing, "missing_commands": binaries}


def smoke(root, checks):
    results = {}
    for check in checks:
        project = root / check.__name__
        project.mkdir()

        def run(*cmd, check=True, **env):
            return invoke(project, *cmd, check=check, **env)

        try:
            check(project, run)
            results[check.__name__] = "ok"
        except subprocess.CalledProcessError as exc:
            results[check.__name__] = f"{Path(exc.cmd[0]).name} exit {exc.returncode}"
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            results[check.__name__] = type(exc).__name__
    return results


def build_main(prog, doc, read_profile, commands, checks, label):
    """Build a main() for a flat package profile."""

    def main(argv=None):
        parser = argparse.ArgumentParser(prog=prog, description=doc)
        parser.add_argument("action", choices=("packages", "check", "smoke"))
        args = parser.parse_args(argv)
        try:
            packages = read_profile()
            if args.action == "packages":
                print(" ".join(pkg for row in packages.values() for pkg in row))
                return 0
            if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
                parser.error("Use Linux, run smoke without sudo")
            with tempfile.TemporaryDirectory(prefix="rury-" + prog + "-") as tmp:
                root = Path(tmp)
                installed = set(invoke(root, "pacman", "-Qq").splitlines())
                if not installed:
                    raise ValueError("empty pacman database")
                result = coverage(packages, installed, commands)
                result_checks = smoke(root, checks) if args.action == "smoke" else {}
            ok = not result["incomplete"] and all(v == "ok" for v in result_checks.values())
            print(json.dumps({"ok": ok, **result, "checks": result_checks}))
            return 0 if ok else 1
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            print(f"Cannot verify {label} ({type(exc).__name__})", file=sys.stderr)
            return 2

    return main
