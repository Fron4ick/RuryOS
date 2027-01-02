"""Read-only Snapper retention audit for RuryOS. No snapshot or quota mutations."""

import argparse
import csv
from fractions import Fraction
import io
import json
from math import ceil
import os
import re
import subprocess
import sys


GIB = 1024 ** 3
SNAPPER = ("snapper", "--csvout", "--no-headers", "-c", "root")
TIMERS = ("snapper-cleanup.timer", "snapper-timeline.timer")
# Reference policy for simulations only. A live audit never fills missing values with these.
MODEL = {
    "NUMBER_CLEANUP": "yes", "NUMBER_MIN_AGE": "1800",
    "NUMBER_LIMIT": "2-50", "NUMBER_LIMIT_IMPORTANT": "4-15",
    "TIMELINE_CREATE": "yes", "TIMELINE_CLEANUP": "yes", "TIMELINE_MIN_AGE": "1800",
    "TIMELINE_LIMIT_HOURLY": "2-5", "TIMELINE_LIMIT_DAILY": "2-7",
    "FREE_LIMIT": "0.2", "SPACE_LIMIT": "0.5",
}
LIMITS = ("NUMBER_LIMIT", "NUMBER_LIMIT_IMPORTANT", "TIMELINE_LIMIT_HOURLY",
          "TIMELINE_LIMIT_DAILY")


def query(*command):
    try:
        proc = subprocess.run(command, capture_output=True, text=True, timeout=15,
                              env={"LC_ALL": "C", "PATH": "/usr/bin:/usr/sbin"})
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None
    # In particular, do not trust stale qgroup data accompanied by warnings.
    if proc.returncode or proc.stderr.strip():
        return None
    return proc.stdout.strip()


def rows(raw):
    if not raw:
        raise ValueError
    for row in csv.reader(io.StringIO(raw), strict=True):
        if len(row) != 2:
            raise ValueError
        yield row


def settings(raw):
    selected = {}
    for key, value in rows(raw):
        if key not in MODEL and key not in ("QGROUP", "FSTYPE", "SUBVOLUME"):
            continue
        if key in selected:
            raise ValueError
        selected[key] = value
    if selected.get("FSTYPE") != "btrfs" or selected.get("SUBVOLUME") != "/":
        raise ValueError
    return selected


def counts(raw):
    totals = dict(unmanaged=0, number=0, timeline=0, other=0)
    seen = set()
    for number, method in rows(raw):
        if not re.fullmatch("[0-9]+", number) or number in seen:
            raise ValueError
        seen.add(number)
        if number != "0":
            group = method if method in ("number", "timeline") else "other" if method else "unmanaged"
            totals[group] += 1
    if "0" not in seen:
        raise ValueError
    return totals


def exclusive_bytes(group, run):
    if not re.fullmatch(r"[1-9][0-9]*/[0-9]+", group):
        return None
    raw = run("btrfs", "qgroup", "show", "--raw", "/")
    for line in (raw or "").splitlines():
        fields = line.split()
        if len(fields) >= 3 and fields[0] == group and fields[2].isascii() and fields[2].isdigit():
            return int(fields[2])
    return None


def ratio(config, key):
    raw = config.get(key, "")
    if not re.fullmatch(r"0\.[0-9]{1,8}|[01](?:\.0+)?", raw):
        raise ValueError
    return Fraction(raw)


def bounds(raw):
    if not re.fullmatch(r"[0-9]{1,6}(-[0-9]{1,6})?", raw):
        raise ValueError
    lower, _, upper = raw.partition("-")
    low, high = int(lower), int(upper or lower)
    if low > high:
        raise ValueError
    return low, high


def evaluate(total, free, used, config, timers):
    """Calculate limits, not a deletion list. Free and exclusive usage are separate signals."""
    if total <= 0 or not 0 <= free <= total or (used is not None and not 0 <= used <= total):
        raise ValueError
    minimum = ratio(config, "FREE_LIMIT")
    maximum = ratio(config, "SPACE_LIMIT")
    reserve = ceil(max(Fraction(1, 5), minimum) * total)
    budget = int(maximum * total)
    deficit = max(0, reserve - free)
    excess = None if used is None else max(0, used - budget)
    pressure = "critical" if free * 10 < total else "low" if deficit else "normal"
    problems = []
    if minimum < Fraction(1, 5):
        problems.append("low_free_limit")
    if deficit:
        problems.append("free_space_below_reserve")
    if excess:
        problems.append("snapshot_budget_exceeded")
    for key in ("TIMELINE_CREATE", "TIMELINE_CLEANUP", "NUMBER_CLEANUP"):
        if config.get(key) not in ("yes", "no"):
            raise ValueError
        if config[key] != "yes":
            problems.append(key + "_disabled")
    for key in ("NUMBER_MIN_AGE", "TIMELINE_MIN_AGE"):
        if not re.fullmatch("[0-9]{1,9}", config.get(key, "")):
            raise ValueError
        if int(config[key]) < int(MODEL[key]):
            problems.append(key + "_short")
    for name, state in timers.items():
        if state != "active":
            problems.append(name + "_inactive")
    limits = {}
    for key in LIMITS:
        low, high = bounds(config.get(key, ""))
        if low < bounds(MODEL[key])[0]:
            problems.append(key + "_weak_floor")
        if low == high:
            problems.append(key + "_fixed")
        limits[key] = {"min": low, "max": high}
    return {
        "total_bytes": total, "free_bytes": free, "reserve_bytes": reserve,
        "deficit_bytes": deficit, "pressure": pressure,
        "budget_bytes": budget, "exclusive_bytes": used, "excess_bytes": excess,
        "limits": limits, "findings": problems,
        "action": "defer_large_writes" if pressure == "critical" else
                  "review_retention" if problems else "monitor",
    }


def audit(run=query, stat=None):
    if run("findmnt", "-no", "FSTYPE", "--mountpoint", "/") != "btrfs":
        raise ValueError
    fs = (stat or os.statvfs)("/")
    raw_config = run(*SNAPPER, "get-config")
    raw_snapshots = run(*SNAPPER, "list", "--columns", "number,cleanup")
    if raw_config is None or raw_snapshots is None:
        timers = {}
        for name in TIMERS:
            state = run("systemctl", "show", "--value", "--property=ActiveState", name)
            if state not in ("active", "inactive", "failed", "activating", "deactivating"):
                raise ValueError
            timers[name] = state
        findings = []
        if raw_config is None:
            findings.append("snapper_not_configured")
        if raw_snapshots is None:
            findings.append("snapshot_list_unavailable")
        return {"mode": "audit", "snapshots": None, "timers": timers,
                "qgroup": "unset", "findings": findings,
                "action": "install_retention"}
    config = settings(raw_config)
    snapshots = counts(raw_snapshots)
    timers = {}
    for name in TIMERS:
        state = run("systemctl", "show", "--value", "--property=ActiveState", name)
        if state not in ("active", "inactive", "failed", "activating", "deactivating"):
            raise ValueError
        timers[name] = state
    group = config.get("QGROUP", "")
    used = exclusive_bytes(group, run)
    report = evaluate(fs.f_blocks * fs.f_frsize, fs.f_bavail * fs.f_frsize, used, config, timers)
    report.update(mode="audit", snapshots=snapshots, timers=timers,
                  qgroup="observed" if used is not None else "unknown" if group else "unset")
    if group and used is None:
        report["findings"].append("qgroup_unverified")
        if report["action"] == "monitor":
            report["action"] = "review_retention"
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(required=True, dest="mode")
    commands.add_parser("audit")
    simulation = commands.add_parser("simulate")
    simulation.add_argument("--total-gib", required=True, type=int)
    simulation.add_argument("--free-gib", required=True, type=int)
    simulation.add_argument("--used-gib", type=int, help="Exclusive qgroup bytes in GiB")
    args = parser.parse_args(argv)
    try:
        if args.mode == "audit":
            report = audit()
        else:
            used = None if args.used_gib is None else args.used_gib * GIB
            if args.used_gib is not None and args.used_gib + args.free_gib > args.total_gib:
                raise ValueError
            report = evaluate(args.total_gib * GIB, args.free_gib * GIB, used, MODEL,
                              dict.fromkeys(TIMERS, "active"))
            report.update(mode="simulate", qgroup="model" if used is not None else "unset")
    except (ValueError, OSError, csv.Error, AttributeError):
        print(json.dumps({"mode": args.mode, "error": "incomplete_or_invalid_input"}))
        return 2
    print(json.dumps(report, sort_keys=True))
    return int(bool(report["findings"]))


if __name__ == "__main__":
    sys.exit(main())
