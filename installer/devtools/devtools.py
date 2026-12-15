"""Check the §12.1 toolchain offline, using temporary projects only."""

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


PROFILE = Path(__file__).with_name("devtools.toml")
SYSTEM_PATH = "/usr/bin:/bin"
# Overrides for package names which differ from their executables.
COMMANDS = {
    "github-cli": ("gh",),
    "openssh": ("ssh",),
    "gnupg": ("gpg",),
    "gcc": ("gcc", "g++"),
    "clang": ("clang", "clang++"),
    "llvm": ("llvm-ar",),
    "pkgconf": ("pkg-config",),
    "go-yq": ("yq",),
    "editorconfig-core-c": ("editorconfig",),
    "tree-sitter": (),  # shared library
    "tree-sitter-cli": ("tree-sitter",),
    "pacman-contrib": ("pactree",),
}


def read_profile(path=PROFILE):
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    packages = data.get("packages")
    if (data.get("schema") != 1 or not isinstance(packages, dict)
            or set(packages) != {f"R12-1-{n:03}" for n in range(2, 18)}):
        raise ValueError("invalid profile")
    seen = set()
    for row in packages.values():
        if not isinstance(row, list) or not row:
            raise ValueError("empty package row")
        for name in row:
            if (not isinstance(name, str) or not re.fullmatch(r"[a-z0-9][a-z0-9.+@_-]*", name)
                    or name in seen):
                raise ValueError("unsafe or duplicate package")
            seen.add(name)
    return packages


def coverage(profile, installed, find=shutil.which):
    missing, binaries, incomplete = [], [], []
    for rid, row in profile.items():
        absent = [package for package in row if package not in installed]
        unavailable = [command for package in row for command in COMMANDS.get(package, (package,))
                       if not find(command, path=SYSTEM_PATH)]
        if absent or unavailable:
            incomplete.append(rid)
        missing.extend(absent)
        binaries.extend(unavailable)
    return {"complete": len(profile) - len(incomplete), "total": len(profile),
            "incomplete": incomplete, "missing": missing, "missing_commands": binaries}


def invoke(directory, *cmd, **env):
    return subprocess.run(
        cmd, cwd=directory, stdin=subprocess.DEVNULL, text=True, capture_output=True,
        check=True, timeout=120,
        env={"PATH": SYSTEM_PATH, "LC_ALL": "C.UTF-8", "HOME": str(directory),
             "TMPDIR": str(directory), "GIT_CONFIG_NOSYSTEM": "1",
             "GIT_TERMINAL_PROMPT": "0", "GIT_CEILING_DIRECTORIES": str(directory.parent),
             "DEBUGINFOD_URLS": "", **env},
    ).stdout.strip()


def expect(value, expected):
    if value != expected:
        raise ValueError("unexpected output")


def git(project, run):
    (project / "sample").write_bytes(b"rury\n")
    run("git", "init", "--quiet")
    run("git", "add", "sample")
    run("git", "-c", "user.name=Test", "-c", "user.email=test@example.invalid",
        "commit", "--quiet", "-m", "fixture")
    expect(run("git", "show", "HEAD:sample"), "rury")
    run("git", "fsck", "--full")
    pointer = run("git-lfs", "pointer", "--file=sample")
    expect("oid sha256:" in pointer and "size 5" in pointer, True)


def gcc_cmake(project, run):
    (project / "answer.h").write_text("#define ANSWER 42\n")
    (project / "main.c").write_text(
        '#include "answer.h"\n#include <stdio.h>\nint main(void) { printf("%d\\n", ANSWER); }\n')
    (project / "CMakeLists.txt").write_text(
        "cmake_minimum_required(VERSION 3.20)\nproject(sample C)\nadd_executable(sample main.c)\n")
    run("cmake", "-S", ".", "-B", "build", "-G", "Ninja", "-DCMAKE_C_COMPILER=gcc")
    run("cmake", "--build", "build", "--parallel", "2")
    expect(run("./build/sample"), "42")
    expect("answer.h" in run("gcc", "-MM", "main.c").split(), True)


def clang_meson(project, run):
    (project / "main.cpp").write_text(
        '#include <iostream>\nint main() { std::cout << "rury"; }\n')
    (project / "meson.build").write_text(
        "project('sample', 'cpp')\nexecutable('sample', 'main.cpp')\n")
    run("meson", "setup", "build", "--wrap-mode=nodownload", CXX="clang++")
    run("meson", "compile", "-C", "build", "-j", "2")
    expect(run("./build/sample"), "rury")


def make_pkgconfig(project, run):
    (project / "demo.pc").write_text(
        "Name: demo\nDescription: local fixture\nVersion: 1.2\nCflags: -DANSWER=42\n")
    (project / "main.c").write_text("int main(void) { return ANSWER != 42; }\n")
    (project / "Makefile").write_text(
        "all:\n\tclang $(shell pkg-config --cflags demo) -c main.c -o main.o\n"
        "\tllvm-ar rcs demo.a main.o\n\tclang demo.a -o sample\n")
    run("make", "all", PKG_CONFIG_LIBDIR=str(project))
    expect(run("llvm-ar", "t", "demo.a"), "main.o")
    run("./sample")


def shell_data(project, run):
    (project / "sample.sh").write_text("#!/bin/sh\nprintf '%s\\n' ok\n")
    run("shellcheck", "sample.sh")
    run("shfmt", "-d", "sample.sh")
    (project / "answer.yaml").write_text("answer: 42\n")
    (project / "answer.json").write_text(run("yq", "-o=json", ".", "answer.yaml"))
    expect(run("jq", "-e", ".answer", "answer.json"), "42")
    (project / ".editorconfig").write_text("root = true\n\n[*]\nindent_size = 4\n")
    expect("indent_size=4" in run("editorconfig", str(project / "sample.sh")).splitlines(), True)


def license_and_deps(project, run):
    (project / "LICENSES").mkdir()
    (project / "LICENSES/LicenseRef-Fixture.txt").write_text(
        "Permission is granted to use and distribute this test fixture.\n")
    (project / "sample.py").write_text(
        "# SPDX-FileCopyrightText: 2026 Example\n# SPDX-License-Identifier: LicenseRef-Fixture\n")
    run("reuse", "--root", ".", "--no-multiprocessing", "lint")
    bill = run("reuse", "--root", ".", "--no-multiprocessing", "spdx")
    expect("LicenseRef-Fixture" in bill and "sample.py" in bill, True)
    deps = run("pactree", "-l", "-d", "1", "git").splitlines()
    expect(len(deps) > 1 and deps[0] == "git", True)


def command_versions(project, run):
    for name in ("gdb", "lldb", "valgrind", "strace", "ltrace", "perf", "tree-sitter",
                 "gh", "curl", "wget", "gpg"):
        run(name, "--version")
    run("ssh", "-V")
    run("direnv", "version")


CHECKS = (git, gcc_cmake, clang_meson, make_pkgconfig, shell_data, license_and_deps,
          command_versions)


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
        profile = read_profile()
        if args.action == "packages":
            print(" ".join(pkg for row in profile.values() for pkg in row))
            return 0
        if sys.platform != "linux" or (args.action == "smoke" and os.geteuid() == 0):
            parser.error("Use Linux, run smoke without sudo")
        with tempfile.TemporaryDirectory(prefix="rury-devtools-") as tmp:
            root = Path(tmp)
            installed = set(invoke(root, "pacman", "-Qq").splitlines())
            if not installed:
                raise ValueError("empty pacman database")
            result = coverage(profile, installed)
            checks = smoke(root) if args.action == "smoke" else {}
        ok = not result["incomplete"] and all(v == "ok" for v in checks.values())
        print(json.dumps({"ok": ok, **result, "checks": checks}))
        return 0 if ok else 1
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"Cannot verify development tools ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
