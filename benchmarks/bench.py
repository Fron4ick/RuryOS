"""§23 benchmark harness: real measurements only, never synthetic values."""

import argparse
import json
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path


def available(tool):
    return shutil.which(tool)


def timed(args, repeat=3, timeout=120, env=None):
    times = []
    for _ in range(repeat):
        start = time.perf_counter()
        subprocess.run(args, check=True, stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, timeout=timeout, env=env)
        times.append((time.perf_counter() - start) * 1000)
    return {"median_ms": round(statistics.median(times), 2), "runs": repeat}


def probe_boot():
    if not available("systemd-analyze"):
        return {"available": False, "reason": "systemd-analyze unavailable"}
    output = subprocess.run(["systemd-analyze", "time"], check=True, capture_output=True,
                            text=True, timeout=30).stdout.strip()
    return {"available": True, "systemd_analyze": output[:2000]}


def probe_app_start():
    return {"available": True, **timed([sys.executable, "-c", "pass"])}


def probe_file_search():
    tool = "rg" if available("rg") else "grep" if available("grep") else None
    if tool is None:
        return {"available": False, "reason": "rg/grep unavailable"}
    with tempfile.TemporaryDirectory(prefix="rury-bench-") as tmp:
        root = Path(tmp)
        for index in range(500):
            (root / f"file{index}.txt").write_text(f"line {index}\nneedle\n", encoding="utf-8")
        cmd = [tool, "-l", "needle", str(root)] if tool == "rg" else [
            tool, "-R", "-l", "needle", str(root)]
        result = timed(cmd, repeat=3, timeout=60)
    return {"available": True, "tool": tool, **result}


def probe_compile():
    compiler = "cc" if available("cc") else "gcc" if available("gcc") else None
    if compiler is None:
        return {"available": False, "reason": "cc/gcc unavailable"}
    with tempfile.TemporaryDirectory(prefix="rury-compile-") as tmp:
        root = Path(tmp)
        source = root / "main.c"
        source.write_text("int main(void) { return 0; }\n", encoding="utf-8")
        result = timed([compiler, "-O2", str(source), "-o", str(root / "main")], repeat=3, timeout=120)
    return {"available": True, "compiler": compiler, **result}


def probe_memory():
    try:
        lines = Path("/proc/meminfo").read_text(encoding="utf-8").splitlines()
    except OSError:
        return {"available": False, "reason": "meminfo unavailable"}
    values = {}
    for line in lines:
        name, _, rest = line.partition(":")
        if name in ("MemTotal", "MemAvailable", "SwapTotal", "SwapFree"):
            values[name] = int(rest.strip().split()[0]) * 1024
    return {"available": True, "bytes": values}


def probe_thermal():
    temps = []
    for path in sorted(Path("/sys/class/thermal").glob("thermal_zone*/temp")):
        try:
            temps.append({"zone": path.parent.name, "millidegrees": int(path.read_text().strip())})
        except (OSError, ValueError):
            continue
    return {"available": bool(temps), "zones": temps} if temps else {
        "available": False, "reason": "thermal zones unavailable"}


def probe_battery():
    rows = []
    for path in sorted(Path("/sys/class/power_supply").glob("BAT*")):
        data = {}
        try:
            for line in (path / "uevent").read_text(encoding="utf-8").splitlines():
                if "=" in line:
                    key, value = line.split("=", 1)
                    if key in ("POWER_SUPPLY_STATUS", "POWER_SUPPLY_CAPACITY",
                               "POWER_SUPPLY_ENERGY_NOW", "POWER_SUPPLY_ENERGY_FULL"):
                        data[key] = value
        except OSError:
            continue
        rows.append({"device": path.name, **data})
    return {"available": bool(rows), "batteries": rows} if rows else {
        "available": False, "reason": "battery unavailable"}


PROBES = {
    "boot": probe_boot,
    "app_start": probe_app_start,
    "file_search": probe_file_search,
    "compile": probe_compile,
    "memory": probe_memory,
    "thermal": probe_thermal,
    "battery": probe_battery,
}


def collect(label=None):
    report = {
        "schema": 1,
        "label": label or "unspecified",
        "platform": platform.platform(),
        "python": platform.python_version(),
        "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "probes": {},
    }
    for name, probe in PROBES.items():
        try:
            report["probes"][name] = probe()
        except (OSError, ValueError, subprocess.SubprocessError) as exc:
            report["probes"][name] = {"available": False, "reason": type(exc).__name__}
    return report


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--label", default="current")
    parser.add_argument("--output", help="Write JSON report to this path")
    args = parser.parse_args(argv)
    report = collect(args.label)
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
