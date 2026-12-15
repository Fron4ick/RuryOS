"""Offline acceptance run from a deployed bundle as its ordinary Linux user."""

import json
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile


ROOT = Path(__file__).resolve().parents[2]
CLI = ROOT / "cli/fronctl"


def run(*argv, code=0, cwd=ROOT, env=None):
    proc = subprocess.run(argv, cwd=cwd, env=env, capture_output=True, text=True,
                          stdin=subprocess.DEVNULL, timeout=240)
    if proc.returncode != code:
        raise ValueError(f"{Path(argv[0]).name} exit {proc.returncode}, expected {code}")
    return proc.stdout


def command(*args, **kwargs):
    return json.loads(run(CLI, *args, **kwargs))


def require(ok, name):
    if not ok:
        raise ValueError(name)


def exercise(directory):
    """Use short-lived test data only. Never reuse ambient repository settings."""
    password = directory / "password"
    password.touch(mode=0o600)
    password.write_text(secrets.token_hex(32), encoding="ascii")
    repo = directory / "repo"
    flags = ("--repo", repo, "--password-file", password)
    run("restic", "--no-cache", *flags, "init",
        env={"LANG": "C.UTF-8", "PATH": "/usr/bin", "HOME": str(directory)})
    sample = directory / "sample"
    sample.mkdir()
    note = sample / "данные.txt"
    note.write_text("one", encoding="utf-8")
    run(CLI, "backup", *flags, sample, code=2)
    first = command("backup", *flags, "--lab", sample)["snapshot"]
    note.write_text("second", encoding="utf-8")
    second = command("backup", *flags, "--lab", sample)["snapshot"]
    require(first != second, "duplicate snapshot")
    note.unlink()
    sample.rmdir()
    for number, expected in ((first, "one"), (second, "second")):
        target = directory / expected
        command("rollback", *flags, number, target)
        run(CLI, "rollback", *flags, first, target, code=2)
        require((target / "sample" / note.name).read_text(encoding="utf-8") == expected,
                "restored content")


def verify():
    if sys.platform != "linux" or os.geteuid() == 0:
        raise ValueError("requires an ordinary Linux user")
    suites = {}
    profile = command("profile")
    require(profile["selected"] == "developer", "profile")
    status = command("status")
    require(status["complete"] == status["total"] == profile["requirements"] == 71,
            "package coverage")
    suites["packages"] = status["packages"]
    with tempfile.TemporaryDirectory(prefix="fron-accept-") as tmp:
        folder = Path(tmp)
        isolated = {**os.environ, "XDG_CONFIG_HOME": str(folder / "config")}
        require("create" in command("plan", env=isolated)["terminal"]["files"].values(), "fresh plan")
        require(command("apply", env=isolated)["action"] == "configured", "fresh install")
        require(command("apply", env=isolated)["action"] == "unchanged", "repeat install")
        managed = folder / "config/fish/conf.d/fron.fish"
        managed.write_bytes(b"# user edits\n")
        run(CLI, "apply", env=isolated, code=1)
        require(managed.read_bytes() == b"# user edits\n", "user edit overwritten")
        suites["idempotent"] = True
        for module in ("terminal", "devtools"):
            output = json.loads(run(sys.executable, ROOT / f"installer/{module}/{module}.py", "smoke"))
            if module == "terminal":
                require(output.get("smoke") == "passed", module)
            else:
                require(output["ok"] and len(output["checks"]) == 7, module)
            suites[module] = True
        cpp = json.loads(run(sys.executable, ROOT / "templates/cpp/smoke.py"))
        require(cpp["ok"] and len(cpp["checks"]) == 9, "C/C++ template")
        suites["cpp"] = True
        exercise(folder)
        suites["restored_versions"] = 2
    suites["benchmark"] = command("benchmark")
    return suites


if __name__ == "__main__":
    try:
        print(json.dumps(verify(), sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        sys.exit(str(exc) if type(exc) is ValueError else type(exc).__name__)
