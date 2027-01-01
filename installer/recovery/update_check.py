"""Read-only pre/post update checks for the RuryOS CachyOS and Limine profile."""

import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from urllib.parse import urlsplit


KERNELS = ("linux-cachyos", "linux-cachyos-lts")
REPOS = ("cachyos", "core", "extra", "multilib")
NEWS = {"arch_news": "https://archlinux.org/news/", "cachyos_news": "https://cachyos.org/blog/"}
CRITICAL = {*KERNELS, "limine", "limine-snapper-sync", "mkinitcpio", "cryptsetup", "pacman",
            "systemd", "glibc", "mesa", "cosmic-comp", "nvidia-open", "nvidia-utils"}


def command(*args):
    try:
        result = subprocess.run(args, capture_output=True, text=True, timeout=12,
                                env={"PATH": "/usr/bin:/usr/sbin", "LC_ALL": "C"})
    except (OSError, UnicodeError, subprocess.SubprocessError):
        return None
    if result.returncode == 0:
        return result.stdout.strip()
    if args == ("pacman", "-Quq") and result.returncode == 1 and not (result.stderr or result.stdout):
        return ""
    return None


def mirror_url(servers, repo):
    for server in (servers or "").splitlines():
        try:
            parts = urlsplit(server)
        except ValueError:
            continue
        if (parts.scheme == "https" and parts.hostname and parts.username is None
                and not parts.query and not parts.fragment
                and re.fullmatch(r"https://[A-Za-z0-9.-]+(:[0-9]+)?(/[A-Za-z0-9._+/-]*)?", server)):
            return server.rstrip("/") + "/" + repo + ".db"
    return None


def online_checks(run, repos):
    targets = dict(NEWS)
    for repo in REPOS:
        if repo in repos:
            targets[repo] = mirror_url(run("pacman-conf", "-r", repo, "Server"), repo)

    def head(url):
        if url is None:
            return None
        code = run("curl", "-q", "--silent", "--head", "--location", "--max-redirs", "2",
                   "--proto", "=https", "--connect-timeout", "3", "--max-time", "6",
                   "--output", "/dev/null", "--write-out", "%{http_code}", "--", url)
        return code == "200"

    with ThreadPoolExecutor(max_workers=len(targets)) as pool:
        return dict(zip(targets, pool.map(head, targets.values())))


def entries(text):
    """Select normal level-two entries only. Never satisfy the check from snapshot entries."""
    sections = {}
    active = None
    for raw in text.splitlines():
        line = raw.strip()
        if line.startswith("/"):
            active = None
            if line.startswith("//") and line[2:] in KERNELS:
                key = line[2:]
                if key in sections:
                    raise ValueError
                active = sections[key] = {}
        elif active is not None:
            if line.startswith("comment: vmlinuz-hash="):
                active["path_hash"] = line.partition("=")[2].strip()
                continue
            if line.startswith("comment: initramfs-hash="):
                active["module_path_hash"] = line.partition("=")[2].strip()
                continue
            if line.startswith("# vmlinuz-hash:"):
                active["path_hash"] = line.partition(":")[2].strip()
                continue
            if line.startswith("# initramfs-hash:"):
                active["module_path_hash"] = line.partition(":")[2].strip()
                continue
            key, _, value = line.partition(":")
            if key in ("path", "protocol", "module_path"):
                if key in active:
                    raise ValueError
                active[key] = value.strip()
    return sections


def bootable(boot, kernel, entry, installed_image):
    if entry.get("protocol") != "linux" or installed_image is None:
        return False
    for key, filename, hash_key in (("path", "vmlinuz", "path_hash"),
                                    ("module_path", "initramfs", "module_path_hash")):
        path, _, legacy = entry.get(key, "").partition("#")
        expected = entry.get(hash_key) or legacy
        if not re.fullmatch(r"boot\(\):/[a-zA-Z0-9_-]+/" + kernel + "/" + filename, path):
            return False
        image = boot / path.removeprefix("boot():/")
        if not re.fullmatch("[a-fA-F0-9]{128}", expected) or not image.is_file():
            return False
        if image.stat().st_size == 0 or not image.resolve().is_relative_to(boot.resolve()):
            return False
        with image.open("rb") as stream:
            if hashlib.file_digest(stream, "blake2b").hexdigest() != expected.lower():
                return False
        if key == "path":
            # The ESP and its menu can both be stale after an interrupted upgrade.
            with installed_image.open("rb") as stream:
                if hashlib.file_digest(stream, "blake2b").hexdigest() != expected.lower():
                    return False
    return True


def kernel_state(root):
    current = (root / "proc/sys/kernel/osrelease").read_text().strip()
    installed = {kernel: [] for kernel in KERNELS}
    for base in (root / "usr/lib/modules").glob("*/pkgbase"):
        name = base.read_text().strip()
        if (name in installed and (base.parent / "modules.dep").is_file()
                and (base.parent / "vmlinuz").is_file()):
            installed[name].append(base.parent.name)
    checks = {name: len(versions) == 1 for name, versions in installed.items()}
    matches = any(current in versions for versions in installed.values())
    reboot = not matches if all(checks.values()) else None
    if (root / "run/reboot-required").exists():
        reboot = True
    images = {kernel: root / "usr/lib/modules" / versions[0] / "vmlinuz"
              for kernel, versions in installed.items() if checks[kernel]}
    return checks, reboot, images


def inspect_packages(root, run, checks):
    db = run("pacman-conf", "DBPath")
    if db is None or db.rstrip("/") != "/var/lib/pacman":
        checks["database_path"] = None
        return None
    lock = root / "var/lib/pacman/db.lck"
    checks["database_unlocked"] = not (lock.exists() or lock.is_symlink())
    if not checks["database_unlocked"]:
        return None
    checks["pacman_consistent"] = run("pacman", "-Dk") is not None
    pending = run("pacman", "-Quq")
    if pending is None:
        checks["cached_updates"] = None
        return None
    names = set(pending.splitlines())
    names &= CRITICAL
    checks["critical_review_clear"] = not names
    return sorted(names)


def audit(online=False, *, root=Path("/"), run=command, usage=shutil.disk_usage):
    checks = {}
    for path, name, floor in (("", "root", 4 * 1024**3), ("boot", "boot", 256 * 1024**2)):
        size = usage(root / path)
        checks[name + "_reserve"] = size.free >= floor and size.free * 5 >= size.total
    checks["esp_mounted"] = run("findmnt", "-no", "FSTYPE", "--mountpoint", "/boot") == "vfat"
    pending = inspect_packages(root, run, checks)
    repos = set((run("pacman-conf", "--repo-list") or "").splitlines())
    checks["repository_set"] = repos == set(REPOS)
    kernel_checks, reboot, images = kernel_state(root)
    checks.update(kernel_checks)
    checks["no_reboot_needed"] = None if reboot is None else not reboot
    boot = root / "boot"
    try:
        menu = entries((boot / "limine.conf").read_text(encoding="utf-8"))
        for kernel in KERNELS:
            checks["limine_" + kernel] = bootable(boot, kernel, menu.get(kernel, {}), images.get(kernel))
    except PermissionError:
        checks["limine_access"] = None
    except (OSError, ValueError):
        checks["limine_menu"] = False
    for service in ("NetworkManager.service", "cosmic-greeter.service", "graphical.target"):
        state = run("systemctl", "show", "--value", "--property=ActiveState", service)
        checks[service] = state == "active" if state else None
    checks["drm_driver"] = any((card / "device/driver").is_dir()
                               for card in (root / "sys/class/drm").glob("card[0-9]*")
                               if re.fullmatch("card[0-9]+", card.name))
    skipped = ["snapshot_creation", "news_review", "aur_pkgbuild_review", "transaction",
               "driver_runtime_test", "desktop_login_test"]
    if online:
        checks.update(online_checks(run, repos))
    else:
        skipped.extend(["arch_news", "cachyos_news", "repository_reachability"])
    return {"mode": "read_only", "online": online, "checks": checks, "skipped": skipped,
            "critical_pending_cached": pending, "reboot_required": reboot}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--online", action="store_true", help="Check official news pages and mirrors via HTTPS")
    args = parser.parse_args(argv)
    try:
        report = audit(args.online)
    except (OSError, ValueError):
        print('{"error":"local_data_unavailable","mode":"read_only"}')
        return 2
    print(json.dumps(report, sort_keys=True))
    results = report["checks"].values()
    return 2 if None in results else int(False in results)


if __name__ == "__main__":
    sys.exit(main())
