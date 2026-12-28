"""§5 hardware integration profiles: graphics, laptop and firmware."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
import tomllib


HERE = Path(__file__).resolve().parent
PROFILES = {
    "graphics": tuple(f"R5-1-{n:03}" for n in range(1, 19)),
    "laptop": tuple(f"R5-2-{n:03}" for n in range(1, 25)),
    "firmware": tuple(f"R5-3-{n:03}" for n in range(1, 4)),
}
KINDS = {"package", "kernel", "policy", "hardware", "check", "research"}


def read_profile(name, path=None):
    ids = set(PROFILES[name])
    path = path or HERE / f"{name}.toml"
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    rows = data.get("requirements")
    if data.get("schema") != 1 or not isinstance(rows, dict) or set(rows) != ids:
        raise ValueError(f"invalid §5 {name} manifest")
    for rid, row in rows.items():
        if (not isinstance(row, dict) or set(row) != {"kind", "items"}
                or row["kind"] not in KINDS or not isinstance(row["items"], list)
                or not row["items"]
                or any(not isinstance(item, str) or not item.strip() for item in row["items"])):
            raise ValueError(f"invalid requirement {rid}")
    return rows


def packages(profile):
    rows = profile if isinstance(profile, dict) else read_profile(profile)
    return sorted({item for row in rows.values() if row["kind"] == "package" for item in row["items"]})


def check(name):
    profile = read_profile(name)
    if sys.platform != "linux" or not shutil.which("pacman"):
        raise ValueError("Linux with pacman is required")
    installed = set(subprocess.run(["pacman", "-Qq"], capture_output=True, text=True,
                                   check=True, timeout=60).stdout.splitlines())
    required = packages(profile)
    missing = sorted(set(required) - installed)
    manual = sorted(rid for rid, row in profile.items() if row["kind"] != "package")
    return {"profile": name, "packages": required, "missing": missing,
            "complete": not missing, "manual_requirements": manual}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("profile", choices=sorted(PROFILES))
    parser.add_argument("action", choices=("packages", "report", "check"))
    args = parser.parse_args(argv)
    try:
        profile = read_profile(args.profile)
        if args.action == "packages":
            print(" ".join(packages(profile)))
        elif args.action == "report":
            print(json.dumps(profile, ensure_ascii=False, indent=2))
        else:
            result = check(args.profile)
            print(json.dumps(result, ensure_ascii=False))
            return 0 if result["complete"] else 1
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot inspect hardware profile ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
