"""§6 power and performance profiles: declarative plan without secret changes."""

import argparse
import json
import shutil
import subprocess
import sys
from pathlib import Path
import tomllib


HERE = Path(__file__).resolve().parent
REQUIREMENT_IDS = {f"R6-{n:03}" for n in range(1, 22)}
PROFILE_NAMES = ("Eco", "Balanced", "Performance")
PROFILE_FIELDS = ("platform_profile", "energy_performance_preference",
                  "amdgpu_power_dpm_force_performance_level", "nvidia_power_mode")


def read_profile(path=HERE / "power.toml"):
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    req = data.get("requirements")
    profiles = data.get("profiles")
    system = data.get("system")
    if (data.get("schema") != 1 or not isinstance(req, dict) or set(req) != REQUIREMENT_IDS
            or not isinstance(profiles, dict) or set(profiles) != set(PROFILE_NAMES)
            or not isinstance(system, dict)):
        raise ValueError("invalid §6 power manifest")
    for rid, row in req.items():
        if (not isinstance(row, dict) or set(row) != {"kind", "items"}
                or not isinstance(row["items"], list) or not row["items"]
                or any(not isinstance(item, str) or not item.strip() for item in row["items"])):
            raise ValueError(f"invalid requirement {rid}")
    for name, row in profiles.items():
        if not isinstance(row, dict) or set(row) != set(PROFILE_FIELDS):
            raise ValueError(f"invalid profile {name}")
        if any(not isinstance(row[key], str) or not row[key].strip() for key in PROFILE_FIELDS):
            raise ValueError(f"empty field in {name}")
    return data


def packages(data):
    return sorted({item for row in data["requirements"].values()
                   if row.get("kind") == "package" for item in row["items"]})


def plan(data):
    return {"profiles": data["profiles"], "system": data["system"],
            "packages": packages(data),
            "policy": "Не использовать конфликтующие менеджеры питания; не отключать защитные механизмы."}


def read_current():
    """Read-only snapshot of exposed platform controls; absent files are reported honestly."""
    result = {}
    for label, path in (("platform_profile", "/sys/firmware/acpi/platform_profile"),
                        ("platform_profile_choices", "/sys/firmware/acpi/platform_profile_choices"),
                        ("governor", "/sys/devices/system/cpu/cpu0/cpufreq/scaling_governor"),
                        ("epp", "/sys/devices/system/cpu/cpu0/cpufreq/energy_performance_preference")):
        try:
            result[label] = Path(path).read_text(encoding="utf-8").strip()
        except OSError:
            result[label] = None
    result["powerprofilesctl"] = bool(shutil.which("powerprofilesctl"))
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("profiles", "packages", "plan", "check"))
    args = parser.parse_args(argv)
    try:
        data = read_profile()
        if args.action == "profiles":
            print(json.dumps(data["profiles"], ensure_ascii=False, indent=2))
        elif args.action == "packages":
            print(" ".join(packages(data)))
        elif args.action == "plan":
            print(json.dumps(plan(data), ensure_ascii=False, indent=2))
        else:
            if sys.platform != "linux":
                raise ValueError("Linux is required")
            print(json.dumps({"current": read_current(), "profiles": list(PROFILE_NAMES)},
                             ensure_ascii=False))
        return 0
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot inspect power profiles ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
