"""Resolve COSMIC from the ISO profile when CLI 0.13.1 returns an empty list."""
import argparse
from pathlib import Path
import re
import tomllib


def resolve(profile):
    packages = profile["desktop"]["cosmic"]["packages"]
    if not isinstance(packages, list) or any(
        not isinstance(pkg, str) or not re.fullmatch(r"[a-z0-9][a-z0-9+.@_-]*", pkg)
        for pkg in packages
    ):
        raise ValueError("Invalid COSMIC package list")
    required = {"cosmic-session", "cosmic-comp", "cosmic-greeter", "xorg-xwayland"}
    if not required.issubset(packages):
        raise ValueError("Incomplete COSMIC profile")
    return list(dict.fromkeys([*packages, "virtualbox-guest-utils", "ghostty", "zed", "fish"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", type=Path)
    args = parser.parse_args()
    try:
        with args.profile.open("rb") as stream:
            print(*resolve(tomllib.load(stream)), sep="\n")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        parser.exit(1, f"Cannot resolve VM packages: {exc}\n")
