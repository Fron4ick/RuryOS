"""§17 reserve and prospective tool cards for Fron Hub."""

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
import tomllib


HERE = Path(__file__).resolve().parent
CARD_IDS = {f"R17-{n:03}" for n in range(3, 26)}
FIELDS = ("name", "description", "requirements", "install", "uninstall", "limitations")
PACKAGE_NAME = r"[a-z0-9][a-z0-9.+@_-]*"


def read_cards(path=HERE / "reserve.toml"):
    """Validate the §17 card manifest."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    tools = data.get("tools")
    if data.get("schema") != 1 or not isinstance(tools, dict) or set(tools) != CARD_IDS:
        raise ValueError("invalid §17 manifest")
    for rid, card in tools.items():
        if not isinstance(card, dict) or set(card) != set(FIELDS):
            raise ValueError(f"invalid card {rid}")
        for field in FIELDS:
            if not isinstance(card[field], str) or not card[field].strip():
                raise ValueError(f"empty field {field} in {rid}")
    return tools


def extract_packages(cards):
    """Package names from pacman install commands (R17-027)."""
    packages = set()
    for card in cards.values():
        match = re.search(r"pacman -S(?:ns)? ([a-z0-9][a-z0-9.+@_ -]*)", card["install"])
        if match:
            for name in match.group(1).split():
                if not re.fullmatch(PACKAGE_NAME, name):
                    raise ValueError(f"unsafe package {name!r}")
                packages.add(name)
    return sorted(packages)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("cards", "check"))
    args = parser.parse_args(argv)
    try:
        cards = read_cards()
        packages = extract_packages(cards)
        if args.action == "cards":
            print(json.dumps(cards, ensure_ascii=False, indent=2))
            return 0
        if sys.platform != "linux":
            parser.error("Use Linux to check package existence")
        installed = set(subprocess.run(["pacman", "-Qq"], capture_output=True,
                                        text=True, check=True, timeout=60).stdout.splitlines())
        missing = sorted(set(packages) - installed)
        print(json.dumps({"packages": packages, "missing": missing,
                          "cards": len(cards), "complete": not missing}))
        return 0 if not missing else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify reserve tools ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
