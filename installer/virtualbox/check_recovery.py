"""Read-only post-reboot checks for the isolated M05-T01 recovery drill."""

import argparse
from pathlib import Path
import subprocess
import sys
import xml.etree.ElementTree as ET


def query(*args):
    return subprocess.check_output(args, text=True, timeout=15).strip()


def check(good, backup, timeline, old_root, *, root=Path("/"), run=query):
    if not (0 < good < backup < timeline and old_root > 0):
        raise ValueError("Expected ordered snapshot IDs and positive original root ID")
    errors = []

    def expect(label, actual, expected):
        if actual != expected:
            errors.append(label)

    for mount, subvol in (("/", "/@"), ("/home", "/@home"), ("/.snapshots", "/@snapshots")):
        expect(mount, run("findmnt", "-no", "FSROOT", "--mountpoint", mount), subvol)
    if "rw" not in run("findmnt", "-no", "VFS-OPTIONS", "/").split(","):
        errors.append("root mount is read-only")
    if int(run("btrfs", "inspect-internal", "rootid", "/")) == old_root:
        errors.append("original root still mounted")
    expect("root property", run("btrfs", "property", "get", "/", "ro"), "ro=false")
    expect("home marker", (root / "home/.rury-recovery36").read_bytes(), b"after-snapshot-36\n")
    expect("live config", (root / "etc/rury-recovery36.conf").read_bytes(), b"ready\n")
    for number, state in ((good, b"ready\n"), (backup, b"broken\n"), (timeline, b"ready\n")):
        directory = root / ".snapshots" / str(number)
        snap = directory / "snapshot"
        expect(f"config #{number}", (snap / "etc/rury-recovery36.conf").read_bytes(), state)
        expect(f"property #{number}", run("btrfs", "property", "get", str(snap), "ro"), "ro=true")
        if number == backup:
            expect("backup root ID", run("btrfs", "inspect-internal", "rootid", str(snap)), str(old_root))
        if number == timeline:
            expect("timeline policy", ET.parse(directory / "info.xml").findtext("cleanup"), "timeline")
    for unit in ("rury-recovery36.service", "cosmic-greeter.service",
                 "snapper-timeline.timer", "snapper-cleanup.timer"):
        expect(unit, run("systemctl", "show", "-p", "ActiveState", "--value", unit), "active")
    expect("failed units", run("systemctl", "--failed", "--no-legend", "--plain"), "")
    return errors


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("good", "backup", "timeline", "old_root"):
        parser.add_argument(name, type=int)
    try:
        errors = check(**vars(parser.parse_args()))
    except (OSError, ValueError, ET.ParseError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify recovery ({type(exc).__name__})", file=sys.stderr)
        return 2
    if errors:
        print("Failed checks:", ", ".join(errors), file=sys.stderr)
        return 1
    print("PASS: restored root, preserved home and old root, timeline, services")
    return 0


if __name__ == "__main__":
    sys.exit(main())
