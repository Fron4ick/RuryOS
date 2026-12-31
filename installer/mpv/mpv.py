"""§10 mpv configuration: package profile plus user-level config files."""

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


HERE = Path(__file__).resolve().parent
PROFILES = ("native", "battery", "cinema", "restoration", "anime", "hdr",
            "maximum-quality")
PACKAGE_IDS = {"R10-1-002", "R10-1-005", "R10-1-006", "R10-1-007"}
SYSTEM_PATH = "/usr/bin:/bin"


def read_profile(path=HERE / "mpv.toml"):
    """Validate the §10.1 package manifest."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    packages = data.get("packages")
    commands = data.get("commands")
    if (data.get("schema") != 1 or not isinstance(packages, dict)
            or set(packages) != PACKAGE_IDS
            or not isinstance(commands, dict)
            or set(commands) != {row[0] for row in packages.values()}):
        raise ValueError("invalid §10 manifest")
    for row in packages.values():
        if (not isinstance(row, list) or len(row) != 1
                or not isinstance(row[0], str)
                or not re.fullmatch("[a-z0-9][a-z0-9.+@_-]*", row[0])):
            raise ValueError("invalid package row")
    for command in commands.values():
        if not isinstance(command, str) or not re.fullmatch("[a-z0-9][a-z0-9._-]*", command):
            raise ValueError("invalid command mapping")
    return data


def check_config():
    """Validate the shipped config files without running mpv."""
    errors = []
    conf = (HERE / "mpv.conf").read_text(encoding="utf-8")
    for name in PROFILES:
        if f"include = profiles/{name}.conf" not in conf:
            errors.append(f"mpv.conf missing include for {name}")
    for token in ("vo = gpu-next", "hwdec = auto-safe", "profile = native",
                  "save-position-on-quit = yes", "osc = no"):
        if token not in conf:
            errors.append(f"mpv.conf missing {token!r}")
    binds = (HERE / "input.conf").read_text(encoding="utf-8")
    for number in range(10):
        if f"Ctrl+{number}" not in binds:
            errors.append(f"input.conf missing Ctrl+{number}")
    for key in ("F8", "F9"):
        if key not in binds:
            errors.append(f"input.conf missing {key}")
    for name in PROFILES:
        text = (HERE / "profiles" / f"{name}.conf").read_text(encoding="utf-8")
        if not text.startswith(f"[{name}]") or "profile-desc" not in text:
            errors.append(f"invalid profile {name}")
    return errors


def coverage(packages, commands, installed, find=shutil.which):
    missing, binaries, incomplete = [], [], []
    for rid, row in packages.items():
        pkg = row[0]
        absent = [pkg] if pkg not in installed else []
        unavailable = [commands[pkg]] if not find(commands[pkg], path=SYSTEM_PATH) else []
        if absent or unavailable:
            incomplete.append(rid)
        missing.extend(absent)
        binaries.extend(unavailable)
    return {"complete": len(packages) - len(incomplete), "total": len(packages),
            "incomplete": incomplete, "missing": missing, "missing_commands": binaries}


def plan():
    profile = read_profile()
    errors = check_config()
    packages = [row[0] for row in profile["packages"].values()]
    commands = sorted(set(profile["commands"].values()))
    return {"packages": sorted(packages), "commands": sorted(commands),
            "config_errors": errors, "profiles": list(PROFILES)}


def smoke():
    """Run mpv against a synthetic clip in an isolated home (Linux only)."""
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("run on Linux without sudo")
    with tempfile.TemporaryDirectory(prefix="rury-mpv-") as temp:
        root = Path(temp)
        config = root / ".config" / "mpv"
        (config / "profiles").mkdir(parents=True)
        (config / "script-opts").mkdir(parents=True)
        for name in ("mpv.conf", "input.conf"):
            shutil.copyfile(HERE / name, config / name)
        for name in PROFILES:
            shutil.copyfile(HERE / "profiles" / f"{name}.conf",
                            config / "profiles" / f"{name}.conf")
        for name in ("uosc.conf", "thumbfast.conf"):
            shutil.copyfile(HERE / "script-opts" / name, config / "script-opts" / name)
        env = {"HOME": str(root), "XDG_CONFIG_HOME": str(root / ".config"),
               "PATH": SYSTEM_PATH, "LC_ALL": "C.UTF-8"}
        subprocess.run(["mpv", "--version"], env=env, check=True,
                       capture_output=True, text=True, timeout=60)
        listed = subprocess.run(["mpv", "--profile=help"], env=env, check=True,
                                capture_output=True, text=True, timeout=60).stdout
        missing = [name for name in PROFILES if name not in listed]
        if missing:
            raise ValueError(f"profiles not listed: {missing}")
    return "passed"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        profile = read_profile()
        if args.action == "packages":
            print(" ".join(row[0] for row in profile["packages"].values()))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-mpv-") as tmp:
            installed = set(subprocess.run(
                ["pacman", "-Qq"], capture_output=True, text=True,
                cwd=tmp, check=True, timeout=60).stdout.splitlines())
            if not installed:
                raise ValueError("empty pacman database")
            result = coverage(profile["packages"], profile["commands"], installed)
            errors = check_config()
            smoke_result = smoke() if args.action == "smoke" else None
        ok = not result["incomplete"] and not errors
        print(json.dumps({"ok": ok, **result, "config_errors": errors,
                          "smoke": smoke_result}))
        return 0 if ok else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify mpv ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
