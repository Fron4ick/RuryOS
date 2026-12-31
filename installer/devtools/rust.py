"""Check the §12.3 Rust environment offline, using rustup for the toolchain."""

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import tomllib


PROFILE = Path(__file__).with_name("rust.toml")
SYSTEM_PATH = "/usr/bin:/bin"
RUSTUP_HOME_REAL = str(Path.home() / ".rustup")
TOOLCHAIN_IDS = {f"R12-3-{n:03}" for n in range(3, 7)}
SYSTEM_IDS = {f"R12-3-{n:03}" for n in (2, 7, 8, 9, 10, 11, 12, 13)}
PACKAGE_NAME = r"[a-z0-9][a-z0-9.+@_-]*"


def read_profile(path=PROFILE):
    """Return (system, toolchain); system packages via pacman, toolchain via rustup."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    system = data.get("system")
    toolchain = data.get("toolchain")
    if (data.get("schema") != 1 or not isinstance(system, dict)
            or not isinstance(toolchain, dict)
            or set(system) != SYSTEM_IDS or set(toolchain) != TOOLCHAIN_IDS):
        raise ValueError("invalid profile")
    for rows in (system, toolchain):
        seen = set()
        for row in rows.values():
            if not isinstance(row, list) or not row:
                raise ValueError("empty toolchain row")
            for name in row:
                if (not isinstance(name, str) or not re.fullmatch(PACKAGE_NAME, name)
                        or name in seen):
                    raise ValueError("unsafe or duplicate package")
                seen.add(name)
    return system, toolchain


def toolchain_names(toolchain):
    return [name for row in toolchain.values() for name in row]


def coverage(system, toolchain, installed, find=shutil.which):
    """Check system packages against pacman and /usr/bin; toolchain via rustup."""
    missing, binaries, incomplete = [], [], []
    for rid, row in system.items():
        absent = [pkg for pkg in row if pkg not in installed]
        unavailable = [cmd for pkg in row for cmd in (pkg,) if not find(cmd, path=SYSTEM_PATH)]
        if absent or unavailable:
            incomplete.append(rid)
        missing.extend(absent)
        binaries.extend(unavailable)
    return {"complete": len(system) - len(incomplete), "total": len(system),
            "incomplete": incomplete, "missing": missing, "missing_commands": binaries,
            "toolchain": toolchain_names(toolchain), "manager": "rustup"}


def invoke(directory, *cmd, **env):
    return subprocess.run(
        cmd, cwd=directory, stdin=subprocess.DEVNULL, text=True, capture_output=True,
        check=True, timeout=600,
        env={"PATH": SYSTEM_PATH, "LC_ALL": "C.UTF-8", "HOME": str(directory),
             "TMPDIR": str(directory), "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_TERMINAL_PROMPT": "0", "GIT_CEILING_DIRECTORIES": str(directory.parent),
             "CARGO_HOME": str(directory / "cargo"), "RUSTUP_HOME": RUSTUP_HOME_REAL,
             "DEBUGINFOD_URLS": "", **env},
    ).stdout.strip()


def expect(value, expected):
    if value != expected:
        raise ValueError("unexpected output")


def project(project, run):
    (project / "src").mkdir()
    (project / "src" / "lib.rs").write_text(
        "pub fn clamp(value: i32, lower: i32, upper: i32) -> i32 {\n"
        "    value.max(lower).min(upper)\n}\n"
        "\n"
        "#[cfg(test)]\n"
        "mod tests {\n"
        "    use super::clamp;\n"
        "    #[test]\n"
        "    fn clamps_to_bounds() {\n"
        "        assert_eq!(clamp(5, 0, 10), 5);\n"
        "        assert_eq!(clamp(-1, 0, 10), 0);\n"
        "        assert_eq!(clamp(11, 0, 10), 10);\n"
        "    }\n"
        "}\n")
    (project / "Cargo.toml").write_text(
        "[package]\nname = \"sample\"\nversion = \"0.1.0\"\nedition = \"2021\"\n")
    run("cargo", "build")
    run("cargo", "test")
    run("cargo", "fmt", "--", "--check")
    run("cargo", "clippy", "--", "-D", "warnings")
    run("cargo", "nextest", "run")


def toolchain(project, run):
    expect("rustc" in run("rustc", "--version"), True)
    expect("cargo" in run("cargo", "--version"), True)
    expect("rustfmt" in run("cargo", "fmt", "--version"), True)
    expect("clippy" in run("cargo", "clippy", "--version"), True)
    installed = run("rustup", "toolchain", "list")
    expect("nightly" not in installed, True)  # R12-3-014


def analyzer(project, run):
    run("rust-analyzer", "--version")


def nextest(project, run):
    run("cargo", "nextest", "--version")


def watch(project, run):
    run("cargo", "watch", "--version")


def audit(project, run):
    run("cargo", "audit", "--version")


def deny(project, run):
    run("cargo", "deny", "--version")


def sccache(project, run):
    run("sccache", "--version")


def mold(project, run):
    run("mold", "--version")


CHECKS = (project, toolchain, analyzer, nextest, watch, audit, deny, sccache, mold)


def smoke(root, checks=CHECKS):
    results = {}
    for check in checks:
        project = root / check.__name__
        project.mkdir()

        def run(*cmd, **env):
            return invoke(project, *cmd, **env)

        try:
            check(project, run)
            results[check.__name__] = "ok"
        except subprocess.CalledProcessError as exc:
            results[check.__name__] = f"{Path(exc.cmd[0]).name} exit {exc.returncode}"
        except (OSError, ValueError, subprocess.TimeoutExpired) as exc:
            results[check.__name__] = type(exc).__name__
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("packages", "check", "smoke"))
    args = parser.parse_args(argv)
    try:
        system, toolchain = read_profile()
        if args.action == "packages":
            print("system: " + " ".join(pkg for row in system.values() for pkg in row))
            print("rustup: " + " ".join(toolchain_names(toolchain)))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-rust-") as tmp:
            root = Path(tmp)
            installed = set(invoke(root, "pacman", "-Qq").splitlines())
            if not installed:
                raise ValueError("empty pacman database")
            result = coverage(system, toolchain, installed)
            checks = smoke(root) if args.action == "smoke" else {}
        ok = not result["incomplete"] and all(v == "ok" for v in checks.values())
        print(json.dumps({"ok": ok, **result, "checks": checks}))
        return 0 if ok else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify Rust environment ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
