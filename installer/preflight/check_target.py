"""Read-only checks for the mounted CachyOS target, never the Live root by default."""
import argparse
from pathlib import Path
import subprocess

from install_plan import storage_layout

BASE = ("linux-cachyos", "linux-cachyos-lts", "limine", "snapper", "btrfs-progs",
        "cryptsetup", "cosmic-session", "cosmic-comp", "cosmic-greeter",
        "xorg-xwayland", "networkmanager", "pipewire", "wireplumber", "systemd")
TOOLS = ("fish", "ghostty", "zed")


def check_fstab(text):
    expected = {s["mountpoint"]: s["subvolume"]
                for s in storage_layout(64 * 2**30)["subvolumes"]}
    found = set()
    errors = []
    for line in text.splitlines():
        fields = line.partition("#")[0].split()
        if not fields:
            continue
        if len(fields) < 4:
            errors.append("malformed fstab")
            continue
        _, path, fs, opts = fields[:4]
        if path not in expected and path != "/boot":
            continue
        if path in found:
            errors.append(f"duplicate {path}")
        found.add(path)
        if path == "/boot":
            if fs != "vfat":
                errors.append("expected vfat /boot")
            continue
        options = opts.split(",")
        if fs != "btrfs" or "subvol=" + expected[path] not in options:
            errors.append(f"wrong subvolume {path}")
        if [o for o in options if o.startswith("compress")] != ["compress=zstd:3"]:
            errors.append(f"expected zstd:3 {path}")
    errors.extend("missing " + k for k in sorted((set(expected) | {"/boot"}) - found))
    return errors


def inspect(root, tools=False):
    if not root.is_mount() or not (root / "boot").is_mount():
        raise ValueError("Mount both the target and its ESP")
    errors = check_fstab((root / "etc/fstab").read_text())
    for name in (".", "usr", "etc", "home", "var", "var/lib", "var/lib/pacman/local"):
        directory = root / name
        if not directory.is_dir() or not directory.stat().st_mode & 0o001:
            errors.append("not traversable by regular users: " + name)
    packages = subprocess.run(["pacman", "--root", str(root), "-Qq"],
                              check=True, text=True, capture_output=True)
    installed = set(packages.stdout.splitlines())
    for pkg in BASE + (TOOLS if tools else ()):
        if pkg not in installed:
            errors.append("missing package " + pkg)
    for kernel in BASE[:2]:
        for filename in ("vmlinuz-" + kernel, "initramfs-" + kernel + ".img"):
            file = root / "boot" / filename
            if not file.is_file() or file.stat().st_size == 0:
                errors.append("missing image " + filename)
    if not any(p.suffix.lower() == ".efi" and p.is_file() and p.stat().st_size for p in (root / "boot/EFI").rglob("*")):
        errors.append("missing EFI executable")
    return errors


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("--tools", action="store_true")
    args = parser.parse_args()
    try:
        problems = inspect(args.root.resolve(strict=True), args.tools)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        parser.exit(2, f"Inspection unavailable: {exc}\n")
    if problems:
        parser.exit(1, "\n".join(problems) + "\n")
    print("OK: fstab, packages and boot files. Boot and runtime remain untested.")
