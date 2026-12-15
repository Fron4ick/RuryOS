"""Build an isolated copy with both compilers, then inspect the binaries offline."""

import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile


SOURCES = ("clamp.c", "clamp.h", "main.cpp", "tests.cpp")
FILES = (*SOURCES, "CMakeLists.txt", "CMakePresets.json", ".clangd", ".clang-format", ".clang-tidy")
PRESETS = ("gcc", "clang", "sanitize")


def copy_template(source, target):
    for name in FILES:
        item = source / name
        if item.is_symlink() or not item.is_file():
            raise ValueError("missing or redirected template file")
        shutil.copyfile(item, target / name)


def verify_sanitizers(root):
    commands = json.loads((root / "build/sanitize/compile_commands.json").read_text())
    expected = {"clamp.c", "main.cpp", "tests.cpp"}
    flags = {"-fsanitize=address,undefined", "-fno-sanitize-recover=all"}
    instrumented = {Path(row["file"]).name for row in commands
                    if flags <= set(row["command"].split())}
    if not expected <= instrumented:
        raise ValueError("missing instrumentation")


def verify(root):
    checks = {}
    env = {"PATH": "/usr/bin:/bin", "HOME": str(root), "TMPDIR": str(root),
           "LC_ALL": "C.UTF-8", "DEBUGINFOD_URLS": "", "ASAN_OPTIONS": "halt_on_error=1",
           "UBSAN_OPTIONS": "halt_on_error=1"}

    def run(*cmd):
        return subprocess.run(cmd, cwd=root, env=env, capture_output=True, text=True,
                              stdin=subprocess.DEVNULL, timeout=120, check=True).stdout

    def build(name):
        run("cmake", "--preset", name)
        run("cmake", "--build", "--preset", name, "--parallel", "2")
        if name == "sanitize":
            verify_sanitizers(root)
        run("ctest", "--preset", name, "--no-tests=error")

    def symbols(*cmd):
        if "clamp_int" not in run(*cmd):
            raise ValueError("symbol not found")

    def check(label, operation, *args):
        try:
            operation(*args)
            checks[label] = "ok"
        except subprocess.CalledProcessError as exc:
            checks[label] = f"{exc.cmd[0]} exit {exc.returncode}"
        except (OSError, subprocess.TimeoutExpired, ValueError, KeyError, TypeError) as exc:
            checks[label] = type(exc).__name__

    for preset in PRESETS:
        check(preset, build, preset)
    check("format", run, "clang-format", "--dry-run", "--Werror", *SOURCES)
    check("tidy", run, "clang-tidy", "-p", "build/clang", "clamp.c", "main.cpp", "tests.cpp")
    for source in ("clamp.c", "main.cpp"):
        check("clangd-" + source, run, "clangd", "--check=" + source)
    check("gdb", symbols, "gdb", "-nx", "-batch", "-iex", "set auto-load off",
          "-ex", "info address clamp_int", "build/gcc/range_demo")
    check("lldb", symbols, "lldb", "-x", "-b", "-o", "image lookup -n clamp_int",
          "build/clang/range_demo")
    return checks


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        print(json.dumps({"ok": False, "error": "run on Linux without sudo"}))
        return 2
    try:
        with tempfile.TemporaryDirectory(prefix="rury-cpp-") as temp:
            root = Path(temp)
            copy_template(Path(__file__).resolve().parent, root)
            checks = verify(root)
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": type(exc).__name__}))
        return 2
    ok = all(value == "ok" for value in checks.values())
    print(json.dumps({"ok": ok, "checks": checks}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
