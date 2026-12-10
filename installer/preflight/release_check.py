"""Verify the selected desktop image or compare its published packages with Live."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


IMAGE = "cachyos-desktop-linux-261123.iso"
PACKAGES = {
    "cachyos-cli-installer-new": "0.13.1-1",
    "cachyos-installer-libs": "0.13.1-1",
    "util-linux": "2.42.4-1",
}


def verify_image(image, checksum):
    line = checksum.read_text(encoding="utf-8-sig").strip()
    match = re.fullmatch(r"([a-fA-F0-9]{64})[ \t]+\*?([^\r\n]+)", line)
    if not match or match[2] not in (IMAGE, "./" + IMAGE) or image.name != IMAGE:
        raise ValueError(f"Ожидается контрольная сумма одного файла {IMAGE}")
    with image.open("rb") as stream:
        digest = hashlib.file_digest(stream, "sha256").hexdigest()
    if digest != match[1].lower():
        raise ValueError("SHA-256 образа расходится с контрольной суммой")
    return {"image": IMAGE, "sha256": digest}


def package_report(lines):
    observed = {}
    for line in lines.splitlines():
        if not line.strip():
            continue
        name, version = line.split()
        if name in observed:
            raise ValueError(f"Повторяется пакет {name}")
        observed[name] = version
    return {name: {"expected": version, "observed": observed.get(name),
                   "matches": version == observed.get(name)} for name, version in PACKAGES.items()}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    actions = parser.add_subparsers(dest="action", required=True)
    image = actions.add_parser("image")
    image.add_argument("iso", type=Path)
    image.add_argument("checksum", type=Path)
    actions.add_parser("live")
    manifest = actions.add_parser("manifest")
    manifest.add_argument("packages", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "image":
            result = verify_image(args.iso, args.checksum)
        else:
            if args.action == "live":
                lines = subprocess.run(["pacman", "-Q"], capture_output=True, text=True,
                                       check=True, timeout=30).stdout
            else:
                lines = args.packages.read_text(encoding="utf-8-sig")
            result = package_report(lines)
            print(json.dumps(result, indent=2))
            return int(any(not row["matches"] for row in result.values()))
        print(json.dumps(result, indent=2))
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Ошибка сверки: {exc}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
