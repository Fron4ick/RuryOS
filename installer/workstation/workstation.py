"""§9 application coverage and installation for the RuryOS-Test guest."""
import argparse
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import tomllib

def read_profile(path, expected=None):
    with path.open("rb") as stream:
        manifest = tomllib.load(stream)
    packages = manifest.get("packages")
    if expected is None:
        expected = {f"R9-{n:03}" for n in range(2, 34)}
    if manifest.get("schema") != 1 or not isinstance(packages, dict) or set(packages) != expected:
        raise ValueError("Invalid §9 profile schema or requirement IDs")
    for names in packages.values():
        if not isinstance(names, list) or not names or any(
                not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9+.@_-]*", name)
                for name in names) or len(names) != len(set(names)):
            raise ValueError("Invalid package names in §9 profile")
    return packages


PROFILE = read_profile(Path(__file__).with_name("workstation.toml"))
REPOS = {"cachyos", "core", "extra", "multilib"}


def coverage(installed, profile=None):
    rows = {}
    missing = []
    for rid, names in (PROFILE if profile is None else profile).items():
        packages = {name: installed.get(name) for name in names}
        absent = [name for name, version in packages.items() if not version]
        missing.extend(absent)
        rows[rid] = {"packages": packages, "complete": not absent}
    return {"complete": sum(row["complete"] for row in rows.values()),
            "total": len(rows), "missing": sorted(set(missing)), "rows": rows}


def run(*args):
    return subprocess.run(args, check=True, stdout=subprocess.PIPE, text=True,
                          env={**os.environ, "LC_ALL": "C"}).stdout.strip()


def inventory():
    return dict(line.split(maxsplit=1) for line in run("pacman", "-Q").splitlines())


def strict_config(source):
    source = re.sub(r"(?m)^[ \t]*SigLevel[ \t]*=.*$",
                    "SigLevel = Required DatabaseOptional TrustedOnly", source)
    # A stalled mirror must not block package installation indefinitely.
    return re.sub(r"(?m)^[ \t]*DisableDownloadTimeout[ \t]*\r?\n?", "", source)


def verify_policy(config):
    base = ["pacman-conf", "--config", str(config)]
    repos = run(*base, "--repo-list").splitlines()
    if not repos or not set(repos) <= REPOS:
        raise ValueError("Unexpected repository set")
    required = {"PackageRequired", "PackageTrustedOnly"}
    for repo in [None, *repos]:
        scope = ["-r", repo] if repo else []
        policy = set(run(*base, *scope, "SigLevel").splitlines())
        if repo and not policy:  # no local directives, inherits the checked global policy
            continue
        if not required <= policy or policy & {"PackageOptional", "PackageNever", "PackageTrustAll"}:
            raise ValueError(f"Untrusted package policy: {repo}")


def vm_guard():
    if (os.geteuid() != 0 or run("systemd-detect-virt", "--vm") != "oracle"
            or Path("/etc/hostname").read_text().strip() != "rury-vm"
            or run("findmnt", "-no", "SOURCE", "/") != "/dev/mapper/cryptroot[/@]"
            or run("findmnt", "-no", "SOURCE", "/boot") != "/dev/sdb1"
            or Path("/run/archiso").exists()):
        raise ValueError("Apply requires the installed RuryOS-Test VM as root")


def transaction(lines, missing, installed):
    planned = {}
    for line in lines.splitlines():
        repo, name, version, size, digest = line.split()
        if (repo not in REPOS or name in installed or name in planned or int(size) < 0
                or not re.fullmatch("[0-9a-f]{64}", digest)):
            raise ValueError("Unexpected update, duplicate or untrusted package: " + name)
        planned[name] = {"repo": repo, "version": version, "bytes": int(size), "sha256": digest}
    if not set(missing) <= planned.keys():
        raise ValueError("Incomplete package resolution")
    return planned


def execute(mode, profile=None, *, check_space=None):
    if mode not in ("audit", "plan", "apply-vm"):
        raise ValueError("Unknown workstation operation")
    installed = inventory()
    before = coverage(installed, profile)
    missing = before["missing"]
    if mode == "audit" or not missing:
        return {"action": "audit" if mode == "audit" else "unchanged", **before}
    if mode == "apply-vm":
        vm_guard()
    with tempfile.TemporaryDirectory(dir="/run" if mode == "apply-vm" else None) as folder:
        conf = Path(folder) / "pacman.conf"
        conf.write_text(strict_config(Path("/etc/pacman.conf").read_text()))
        verify_policy(conf)
        args = ["pacman", "--config", str(conf), "--needed", "--noconfirm"]
        preview = [*args, "-Sp", "--print-format", "%r %n %v %s %h", *missing]
        resolved = run(*preview)
        plan = transaction(resolved, missing, installed)
        if mode == "plan":
            return {"action": "plan", "transaction": plan, **before}
        # Verify the full transaction before modifying the installed system.
        if check_space:
            check_space(sum(row["bytes"] for row in plan.values()))
        subprocess.run([*args, "-Sw", *missing], check=True, stdout=sys.stderr)
        # pacman reports remaining download size, which falls to zero after -Sw.
        cached = transaction(run(*preview), missing, installed)
        if inventory() != installed or cached != {k: dict(v, bytes=0) for k, v in plan.items()}:
            raise ValueError("Package state changed during preparation")
        vm_guard()
        if check_space:
            check_space(0)
        snapshot = run("snapper", "-c", "root", "create", "--print-number",
                       "--cleanup-algorithm", "number", "--description", "Before RuryOS workstation packages")
        if not snapshot.isdigit() or int(snapshot) < 1:
            raise ValueError("Missing recovery snapshot")
        print("Snapper:", snapshot, file=sys.stderr, flush=True)
        subprocess.run([*args, "-S", *missing], check=True, stdout=sys.stderr)
        after = inventory()
        if not installed.items() <= after.items() or any(
                after.get(k) != item["version"] for k, item in plan.items()):
            raise ValueError("Installed packages diverge from plan. Inspect snapshot " + snapshot)
        return {"action": "installed", "snapshot": int(snapshot), "transaction": plan, **coverage(after, profile)}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=["audit", "plan", "apply-vm"], nargs="?", default="audit")
    try:
        result = execute(parser.parse_args().mode)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(1, f"Workstation check failed: {exc}\n")
    print(json.dumps(result, indent=2))
