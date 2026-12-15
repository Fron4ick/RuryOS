"""§11 user-level Fish profile for a prepared Arch/CachyOS system."""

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


HERE = Path(__file__).resolve().parent
FILES = {"fish/fron/starship.toml": "starship.toml", "fish/conf.d/fron.fish": "fron.fish"}


def read_profile(path):
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    rows = data.get("packages")
    commands = data.get("commands")
    ids = {f"R11-{number:03}" for number in range(2, 25)}
    if (data.get("schema") != 1 or not isinstance(rows, dict) or set(rows) != ids
            or not isinstance(commands, dict) or data.get("compatibility") != ["bash", "coreutils", "git"]):
        raise ValueError("Invalid §11 manifest")
    if any(not isinstance(row, list) or len(row) != 1 or not isinstance(row[0], str)
           for row in rows.values()):
        raise ValueError("Expected one package per requirement")
    if (len(commands) != len(ids) or set(commands) != {row[0] for row in rows.values()}
            or any(not isinstance(s, str) or not re.fullmatch("[a-z0-9][a-z0-9_-]*", s)
                   for s in (*commands, *commands.values()))
            or len(set(commands.values())) != len(ids)):
        raise ValueError("Invalid §11 commands")
    return data


def files(config):
    if not config.is_absolute() or ".." in config.parts:
        raise ValueError("Expected absolute configuration directory")
    result = {}
    for relative, name in FILES.items():
        target = config / relative
        if any(p.is_symlink() for p in [target, *target.parents]):
            result[relative] = "conflict"
        elif not target.exists():
            result[relative] = "create"
        elif target.is_file() and target.read_bytes() == (HERE / name).read_bytes():
            result[relative] = "current"
        else:
            result[relative] = "conflict"
    return result


def install(config):
    states = files(config)
    if "conflict" in states.values():
        raise ValueError("User file conflict")
    for relative, name in FILES.items():
        if states[relative] == "current":
            continue
        path = config / relative
        path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as staged:
            try:
                staged.write((HERE / name).read_bytes())
                staged.close()
                os.link(staged.name, path)  # Publish only if the target is still absent.
            finally:
                Path(staged.name).unlink(missing_ok=True)


def plan(config):
    profile = read_profile(HERE / "terminal.toml")
    packages = sorted([*profile["commands"], *profile["compatibility"]])
    installed = set(subprocess.check_output(["pacman", "-Qq"], text=True, timeout=30).splitlines())
    commands = [*profile["commands"].values(), "git", "bash", "ls", "cat"]
    return {"packages": packages, "missing": sorted(set(packages) - installed),
            "commands_missing": sorted(name for name in commands if not shutil.which(name)),
            "files": files(config)}


def smoke(config):
    # Never evaluate the user's config.fish, inspect their projects or touch their history.
    with tempfile.TemporaryDirectory(prefix="fron-terminal-") as temp:
        root = Path(temp)
        for relative in FILES:
            target = root / ".config" / relative
            target.parent.mkdir(parents=True)
            shutil.copyfile(config / relative, target)
        env = {"HOME": temp, "PATH": "/usr/bin:/bin", "TERM": "xterm-256color",
               "LANG": "C.UTF-8", "GIT_CONFIG_NOSYSTEM": "1", "FZF_DEFAULT_OPTS": "--filter=fron-history"}

        def probe(label, *args):
            result = subprocess.run(args, env=env, cwd=root, stdin=subprocess.DEVNULL,
                                    capture_output=True, timeout=30)
            if result.returncode:
                raise ValueError(f"Smoke failed ({label}, code {result.returncode})")

        (root / "sample.txt").write_text("fron-marker\n", encoding="utf-8")
        history = root / ".local/share/fish/fish_history"
        history.parent.mkdir(parents=True)
        history.write_text("- cmd: echo fron-history\n  when: 1700000000\n", encoding="utf-8")
        probe("git", "git", "init", "--quiet")
        probe("Fish syntax", "fish", "-Nn", str(root / ".config/fish/conf.d/fron.fish"))
        probe("interactive", "fish", "-ic", """
            functions -q fll fcat fgs fgl fgit fhist fz; or exit 11
            complete -C 'fgit che' | string match -q 'checkout*'; or exit 12
            fgs | string match -q '*sample.txt'; or exit 13
            fgit config --get core.pager | string match -q delta; or exit 14
            fll . | string match -q '*sample.txt*'; or exit 15
            fcat sample.txt | string match -q '*fron-marker*'; or exit 16
            fhist fron-history | string match -q '*fron-history*'; or exit 17
            test -f "$STARSHIP_CONFIG"; or exit 18
            fish_prompt | string match -q '*❯*'; or exit 19
            fd --type f '^sample' | rg -q 'sample.txt'; or exit 20
        """)
        probe("private history", "fish", "-Pic", "not fhist fron-history")
        probe("noninteractive", "fish", "-c", "not set -q __fron_interactive")
        probe("GNU / Bash", "bash", "--noprofile", "--norc", "-ec",
              'ls --version | grep -q GNU && cat --version | grep -q GNU && test "$(cat sample.txt)" = fron-marker')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["plan", "apply", "check", "smoke"])
    args = parser.parse_args()
    if not sys.platform.startswith("linux") or os.geteuid() == 0:
        parser.exit(2, "Use an unprivileged Linux account\n")
    try:
        config = Path(os.getenv("XDG_CONFIG_HOME") or Path.home() / ".config")
        report = plan(config)
        blocked = bool(report["missing"] or report["commands_missing"]
                       or "conflict" in report["files"].values())
        if args.action == "apply" and not blocked:
            install(config)
            report["files"] = files(config)
        ready = not blocked and all(state == "current" for state in report["files"].values())
        if args.action == "smoke" and ready:
            smoke(config)
            report["smoke"] = "passed"
        print(json.dumps({**report, "ready": ready}, sort_keys=True))
        return 0 if ready or args.action == "plan" else 1
    except ValueError as exc:
        parser.exit(2, f"{exc}\n")
    except (OSError, subprocess.SubprocessError) as exc:
        parser.exit(2, f"Terminal check failed ({type(exc).__name__})\n")


if __name__ == "__main__":
    sys.exit(main())
