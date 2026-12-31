"""Check the §12.2 Python environment, keeping project libraries out of the system interpreter."""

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


PROFILE = Path(__file__).with_name("python.toml")
SYSTEM_PATH = "/usr/bin:/bin"
MANAGER = "uv"
TOOL_IDS = {f"R12-2-{n:03}" for n in range(3, 15)}
SYSTEM_IDS = {"R12-2-002"}
PACKAGE_NAME = r"[a-z0-9][a-z0-9.+@_-]*"


def read_profile(path=PROFILE):
    """Return (system, tools); system packages install through pacman, tools through uv."""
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
    """Check system packages against pacman and /usr/bin; tools resolve through uv."""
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
            "tools": tool_names(tools), "manager": MANAGER}


def invoke(directory, *cmd, **env):
    return subprocess.run(
        cmd, cwd=directory, stdin=subprocess.DEVNULL, text=True, capture_output=True,
        check=True, timeout=600,
        env={"PATH": SYSTEM_PATH, "LC_ALL": "C.UTF-8", "HOME": str(directory),
             "TMPDIR": str(directory), "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_TERMINAL_PROMPT": "0", "GIT_CEILING_DIRECTORIES": str(directory.parent),
             "DEBUGINFOD_URLS": "", "PYTHONNOUSERSITE": "1", **env},
    ).stdout.strip()


def expect(value, expected):
    if value != expected:
        raise ValueError("unexpected output")


def manager_self(project, run):
    expect("uv" in run("uv", "--version"), True)
    run("uv", "venv", ".venv")
    expect((project / ".venv" / "pyvenv.cfg").is_file(), True)
    run("uv", "pip", "list", "--python", ".venv/bin/python")


def lint(project, run):
    (project / "sample.py").write_text("def f():\n    return 1\n")
    run("uvx", "ruff", "--version")
    run("uvx", "ruff", "check", "sample.py")


def types(project, run):
    (project / "typed.py").write_text("def add(a: int, b: int) -> int:\n    return a + b\n")
    run("uvx", "pyright", "--version")
    run("uvx", "pyright", "typed.py")


def tests(project, run):
    (project / "test_sample.py").write_text("def test_answer():\n    assert (1 + 1) == 2\n")
    run("uvx", "pytest", "--version")
    run("uvx", "pytest", "-q", "test_sample.py")


def notebook(project, run):
    run("uvx", "jupyter", "--version")


def data(project, run):
    (project / "data.py").write_text(
        "import numpy, pandas, scipy, matplotlib\nimport polars as pl\n"
        "print(pl.Series([1, 2, 3]).sum())\n")
    run("uv", "run", "--with", "polars", "--with", "numpy", "--with", "pandas",
        "--with", "scipy", "--with", "matplotlib", "python", "data.py")


def web(project, run):
    (project / "web.py").write_text(
        "import fastapi, flask\nprint(fastapi.__name__, flask.__name__)\n")
    run("uv", "run", "--with", "fastapi", "--with", "flask", "python", "web.py")


def ml(project, run):
    (project / "ml.py").write_text("import torch\nprint(torch.__version__)\n")
    run("uv", "run", "--with", "torch", "python", "ml.py")


CHECKS = (manager_self, lint, types, tests, notebook, data, web, ml)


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
            print("uv: " + " ".join(tool_names(tools)))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-python-") as tmp:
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
        print(f"Cannot verify Python environment ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
