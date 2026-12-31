"""§8 file format support applications."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from installer.devtools import toolkit as _tk


PROFILE = Path(__file__).with_name("formats.toml")
PACKAGE_IDS = {"R8-018"}
COMMANDS = {
    "libarchive": ("bsdtar",),
    "7zip": ("7z",),
    "unrar": ("unrar",),
    "imagemagick": ("magick",),
    "libheif": ("heif-convert",),
    "libjxl": ("cjxl",),
    "poppler": ("pdftotext",),
    "djvulibre": ("djvudump",),
    "pandoc-cli": ("pandoc",),
    "perl-image-exiftool": ("exiftool",),
    "gst-plugins-good": (),
    "gst-plugins-bad": (),
    "gst-plugins-ugly": (),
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
    run("ffmpeg", "-version")
    run("7z", "--help")
    run("bsdtar", "--version")
    run("magick", "-version")
    run("pdftotext", "-v")
    run("pandoc", "--version")
    run("exiftool", "-ver")


CHECKS = (versions,)


def main(argv=None):
    parser = argparse.ArgumentParser(prog="formats", description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        packages = read_profile()
        if args.action == "packages":
            print(" ".join(pkg for row in packages.values() for pkg in row))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-formats-") as tmp:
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
        print(f"Cannot verify formats ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
