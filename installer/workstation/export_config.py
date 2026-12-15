"""Export a restricted, deterministic RuryOS configuration inventory."""

import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys

if __package__:
    from .workstation import PROFILE
else:
    from workstation import PROFILE


BASE = {"linux-cachyos", "linux-cachyos-lts", "limine", "snapper",
        "limine-snapper-sync", "btrfs-progs", "cryptsetup", "fish"}
PACKAGES = sorted(BASE.union(*PROFILE.values()))
UNITS = ("NetworkManager.service", "cosmic-greeter.service", "snapper-timeline.timer",
         "snapper-cleanup.timer", "fstrim.timer")
STATES = {"enabled", "disabled", "masked", "static", "indirect", "enabled-runtime"}
LIMIT = "[0-9]{1,6}(?:-[0-9]{1,6})?"
OPTIONS = {"TIMELINE_CREATE": "yes|no", "TIMELINE_CLEANUP": "yes|no",
           "NUMBER_CLEANUP": "yes|no", "TIMELINE_LIMIT_HOURLY": LIMIT,
           "TIMELINE_LIMIT_DAILY": LIMIT, "SPACE_LIMIT": r"0\.\d{1,4}",
           "FREE_LIMIT": r"0\.\d{1,4}"}


def query(*args):
    try:
        return subprocess.check_output(args, text=True, timeout=20, stderr=subprocess.DEVNULL,
                                       env={"LC_ALL": "C", "PATH": "/usr/bin"}).strip()
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None


def snapper_options(path):
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except (OSError, UnicodeError):
        lines = []
    result = {}
    for name, pattern in OPTIONS.items():
        values = [line.partition("=")[2].strip() for line in lines
                  if line.partition("=")[0].strip() == name]
        match = re.fullmatch(f'"({pattern})"', values[0], re.ASCII) if len(values) == 1 else None
        value = match[1] if match else None
        if value and pattern == LIMIT and "-" in value:
            low, high = map(int, value.split("-"))
            if low > high:
                value = None
        result[name] = value
    return result


def collect(run=query, config=Path("/etc/snapper/configs/root"), *, packages_to_check=PACKAGES):
    raw = run("pacman", "-Q")
    if not raw:
        raise ValueError("package inventory unavailable")
    packages = dict.fromkeys(packages_to_check, "absent")
    for line in raw.splitlines():
        name, _, version = line.partition(" ")
        if name in packages:
            packages[name] = version if re.fullmatch(r"[0-9][A-Za-z0-9.+_:~-]{0,79}", version) else None
    if all(value == "absent" for value in packages.values()):
        raise ValueError("unrecognized package inventory")
    units = {}
    for name in UNITS:
        state = run("systemctl", "show", "--property=UnitFileState", "--value", name)
        units[name] = state if state in STATES else None
    mounts = {}
    for mount in ("/", "/home", "/.snapshots", "/boot"):
        fs = run("findmnt", "-no", "FSTYPE", "--mountpoint", mount)
        mounts[mount] = fs if fs in {"btrfs", "ext4", "xfs", "vfat"} else None
    return {"schema": 1, "packages": packages, "units": units,
            "filesystems": mounts, "snapper": snapper_options(config)}


def save(path, data):
    with open(path, "x", encoding="utf-8",
              opener=lambda name, flags: os.open(name, flags, 0o600)) as stream:
        json.dump(data, stream, sort_keys=True, indent=2)
        stream.write("\n")


def compare(reference, current):
    if not isinstance(reference, dict) or reference.keys() != current.keys() or reference["schema"] != 1:
        raise ValueError("invalid schema")
    changed, unknown = [], []
    for section in ("packages", "units", "filesystems", "snapper"):
        old = reference[section]
        if not isinstance(old, dict) or old.keys() != current[section].keys():
            raise ValueError("invalid fields")
        for key, value in current[section].items():
            if old[key] is None or value is None:
                unknown.append(f"{section}.{key}")
            elif old[key] != value:
                changed.append(f"{section}.{key}")
    return changed, unknown


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("export", "compare"))
    parser.add_argument("file", type=Path)
    args = parser.parse_args()
    try:
        current = collect()
        if args.action == "export":
            save(args.file, current)
            reference = current
        else:
            reference = json.loads(args.file.read_text(encoding="utf-8"))
        changed, unknown = compare(reference, current)
        print(f"changed={len(changed)} unknown={len(unknown)}")
        for field in changed:
            print("changed", field)
        for field in unknown:
            print("unknown", field)
        if args.action == "compare":
            return 1 if changed else 3 if unknown else 0
        return 0
    except (OSError, ValueError) as exc:
        print(f"Configuration unavailable ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
