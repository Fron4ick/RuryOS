"""Check the §12.6 JavaScript and TypeScript environment offline."""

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


PROFILE = Path(__file__).with_name("javascript.toml")
SYSTEM_PATH = "/usr/bin:/bin"
MANAGER = "pnpm"
SYSTEM_IDS = {f"R12-6-{n:03}" for n in (2, 3, 4, 5, 6, 7, 8, 9, 12)}
TOOL_IDS = {f"R12-6-{n:03}" for n in (10, 11)}
PACKAGE_NAME = r"[a-z0-9][a-z0-9.+@_-]*"
# Package names whose executables differ from the package name.
COMMANDS = {"nodejs": ("node",), "typescript": ("tsc",)}


def read_profile(path=PROFILE):
    """Return (system, tools); tools resolve per project through pnpm."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    system = data.get("system")
    tools = data.get("tools")
    if (data.get("schema") != 1 or not isinstance(system, dict) or not isinstance(tools, dict)
            or set(system) != SYSTEM_IDS or set(tools) != TOOL_IDS):
        raise ValueError("invalid profile")
    for rows in (system, tools):
        seen = set()
        for row in rows.values():
            if not isinstance(row, list) or not row:
                raise ValueError("empty tool row")
            for name in row:
                if (not isinstance(name, str) or not re.fullmatch(PACKAGE_NAME, name)
                        or name in seen):
                    raise ValueError("unsafe or duplicate package")
                seen.add(name)
    return system, tools


def tool_names(tools):
    return [name for row in tools.values() for name in row]


def coverage(system, tools, installed, find=shutil.which):
    """Check system packages against pacman and /usr/bin; tools resolve via pnpm."""
    missing, binaries, incomplete = [], [], []
    for rid, row in system.items():
        absent = [pkg for pkg in row if pkg not in installed]
        unavailable = [cmd for pkg in row for cmd in COMMANDS.get(pkg, (pkg,))
                       if not find(cmd, path=SYSTEM_PATH)]
        if absent or unavailable:
            incomplete.append(rid)
        missing.extend(absent)
        binaries.extend(unavailable)
    return {"complete": len(system) - len(incomplete), "total": len(system),
            "incomplete": incomplete, "missing": missing, "missing_commands": binaries,
            "tools": tool_names(tools), "manager": MANAGER}


def invoke(directory, *cmd, **env):
    return subprocess.run(
        cmd, cwd=directory, stdin=subprocess.DEVNULL, text=True, capture_output=True,
        check=True, timeout=600,
        env={"PATH": SYSTEM_PATH, "LC_ALL": "C.UTF-8", "HOME": str(directory),
             "TMPDIR": str(directory), "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_TERMINAL_PROMPT": "0", "GIT_CEILING_DIRECTORIES": str(directory.parent),
             "DEBUGINFOD_URLS": "", "NPM_CONFIG_UPDATE_NOTIFIER": "false", **env},
    ).stdout.strip()


def expect(value, expected):
    if value != expected:
        raise ValueError("unexpected output")


def runtime(project, run):
    expect("v" in run("node", "--version"), True)
    expect("." in run("npm", "--version"), True)
    expect("." in run("pnpm", "--version"), True)
    expect("1" in run("bun", "--version"), True)


def typescript(project, run):
    (project / "sample.ts").write_text(
        "function add(a: number, b: number): number {\n  return a + b;\n}\n"
        "console.log(add(1, 2));\n")
    expect("Version" in run("tsc", "--version"), True)
    run("tsc", "--strict", "--noEmit", "sample.ts")


def biome(project, run):
    (project / "sample.js").write_text("const answer = 42;\nconsole.log(answer);\n")
    run("biome", "--version")
    run("biome", "check", "sample.js")


def eslint(project, run):
    run("eslint", "--version")


def prettier(project, run):
    (project / "sample.js").write_text("const answer = 42;\n")
    run("prettier", "--version")
    run("prettier", "--check", "sample.js")


def chromium(project, run):
    run("chromium", "--version")


def vite(project, run):
    run("pnpm", "dlx", "vite", "--version")


def playwright(project, run):
    run("pnpm", "dlx", "playwright", "--version")


CHECKS = (runtime, typescript, biome, eslint, prettier, chromium, vite, playwright)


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
        system, tools = read_profile()
        if args.action == "packages":
            print("system: " + " ".join(pkg for row in system.values() for pkg in row))
            print("pnpm: " + " ".join(tool_names(tools)))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-js-") as tmp:
            root = Path(tmp)
            installed = set(invoke(root, "pacman", "-Qq").splitlines())
            if not installed:
                raise ValueError("empty pacman database")
            result = coverage(system, tools, installed)
            checks = smoke(root) if args.action == "smoke" else {}
        ok = not result["incomplete"] and all(v == "ok" for v in checks.values())
        print(json.dumps({"ok": ok, **result, "checks": checks}))
        return 0 if ok else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify JavaScript environment ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
