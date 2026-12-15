"""Manage a RuryOS installation with explicit user and VM scopes."""

import argparse
import csv
import json
import os
from pathlib import Path
import statistics
import subprocess
import sys
import tempfile
import time

from cli import archive, profiles, retention
from installer.recovery import snapper_policy, update_check
from installer.terminal import terminal
from installer.workstation import export_config, workstation as ws


def parser():
    app = argparse.ArgumentParser(prog="fronctl", description=__doc__)
    modes = app.add_subparsers(dest="action", required=True)
    for name in ("profile", "plan", "status", "apply", "doctor", "export"):
        sub = modes.add_parser(name)
        sub.add_argument("--profile", choices=profiles.NAMES, default="developer")
        if name == "apply":
            group = sub.add_mutually_exclusive_group()
            group.add_argument("--packages-vm", action="store_true", help="install missing packages in VM")
            group.add_argument("--timers-vm", action="store_true", help="configure Snapper in VM")
        if name == "export":
            sub.add_argument("file", type=Path)
            sub.add_argument("--compare", action="store_true")
    modes.add_parser("snapshot", help="create a Snapper snapshot in VM")
    modes.add_parser("benchmark", help="measure a local file search workload")
    update = modes.add_parser("update", help="read-only update checks, no package transaction")
    update.add_argument("--online", action="store_true")
    for name in ("backup", "rollback"):
        sub = modes.add_parser(name, help="Restic file recovery (unprivileged)")
        sub.add_argument("--repo", type=Path, required=True)
        sub.add_argument("--password-file", type=Path, required=True)
        if name == "backup":
            sub.add_argument("source", type=Path)
            sub.add_argument("--lab", action="store_true", help="allow test repository on same filesystem")
        else:
            sub.add_argument("snapshot")
            sub.add_argument("destination", type=Path)
    return app


def user_only():
    if os.geteuid() == 0:
        raise ValueError("Run without sudo")


def benchmark():
    user_only()
    with tempfile.TemporaryDirectory(prefix="fron-search-") as work:
        for i in range(128):
            (Path(work) / str(i)).write_bytes(b"fron-benchmark\n" * 512)
        samples = []
        for _ in range(6):
            start = time.perf_counter_ns()
            result = subprocess.check_output(
                ["rg", "--no-config", "--no-ignore", "-l", "-F", "fron-benchmark", "."],
                cwd=work, timeout=30,
            )
            samples.append((time.perf_counter_ns() - start) / 1e6)
            if len(result.splitlines()) != 128:
                raise ValueError("incomplete benchmark")
    return {"workload": "rg-files-with-matches", "files": 128, "warmup": 1,
            "median_ms": round(statistics.median(samples[1:]), 3),
            "samples_ms": [round(sample, 3) for sample in samples[1:]]}


def config_dir():
    return Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")


def health(online=False):
    result = update_check.audit(online=online)
    values = result["checks"].values()
    return result, 2 if None in values else int(False in values)


def dispatch(args):
    action = args.action
    if action == "update":
        return health(args.online)
    if action == "benchmark":
        return benchmark(), 0
    if action == "snapshot":
        return {"snapshot": retention.snapshot("Fron manual snapshot")}, 0
    if action in ("backup", "rollback"):
        user_only()
        if action == "backup":
            return archive.backup(args.repo, args.password_file, args.source, args.lab), 0
        return archive.rollback(args.repo, args.password_file, args.snapshot, args.destination), 0
    profile = profiles.load(args.profile)
    names = sorted(set().union(*profile.values()))
    if action == "profile":
        return {"available": profiles.NAMES, "selected": args.profile, "packages": names,
                "requirements": len(profile)}, 0
    if action == "export":
        data = export_config.collect(packages_to_check=sorted(set(names) | export_config.BASE))
        if not args.compare:
            export_config.save(args.file, data)
        old = json.loads(args.file.read_text(encoding="utf-8")) if args.compare else data
        changed, unknown = export_config.compare(old, data)
        return {"changed": changed, "unknown": unknown}, 1 if changed else 3 if args.compare and unknown else 0
    if action == "apply" and args.timers_vm:
        return retention.apply(), 0
    if action == "apply" and args.packages_vm:
        ws.vm_guard()
        retention.space_check()
        return ws.execute("apply-vm", profile, check_space=retention.space_check), 0
    report = ws.execute("plan" if action == "plan" else "audit", profile)
    if action == "apply":
        user_only()
        if report["missing"]:
            return report, 1
        if args.profile == "developer":
            config = config_dir()
            plan = terminal.plan(config)
            if plan["missing"] or plan["commands_missing"] or "conflict" in plan["files"].values():
                return plan, 1
            terminal.install(config)
            states = terminal.files(config)
            return {"files": states, "action": "configured" if "create" in plan["files"].values()
                    else "unchanged"}, int(any(state != "current" for state in states.values()))
        return {"action": "unchanged"}, 0
    if action == "doctor":
        details, code = health()
        details["missing"] = report["missing"]
        if os.geteuid() == 0:
            details["retention"] = snapper_policy.audit()
            code = code or int(bool(details["retention"]["findings"]))
        else:
            details["skipped"].append("snapper_root_policy")
        return details, code or int(bool(report["missing"]))
    report["profile"] = args.profile
    report["packages"] = len(names)
    if args.profile == "developer" and os.geteuid() != 0:
        report["terminal"] = terminal.plan(config_dir())
    else:
        report["scope"] = "packages"
    if action == "plan":
        return report, 0
    check = report.get("terminal", {})
    ready = (not report["missing"] and not check.get("missing") and not check.get("commands_missing")
             and all(s == "current" for s in check.get("files", {}).values()))
    return report, int(not ready)


def main(argv=None):
    args = parser().parse_args(argv)
    if sys.platform != "linux":
        print("Requires CachyOS Linux", file=sys.stderr)
        return 2
    if os.geteuid() == 0:
        os.environ["PATH"] = "/usr/bin:/usr/sbin"
    try:
        report, code = dispatch(args)
    except (OSError, ValueError, TypeError, KeyError, csv.Error, RuntimeError, subprocess.SubprocessError) as exc:
        print(json.dumps({"error": type(exc).__name__, "action": args.action}), file=sys.stderr)
        return 2
    print(json.dumps(report, sort_keys=True))
    return code
