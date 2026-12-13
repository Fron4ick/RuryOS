"""Run as a desktop user. Disposable fixtures, no network services or user documents."""
import hashlib
import json
import os
import pwd
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
import wave


def service_state(unit, user=False):
    base = ["systemctl", *(["--user"] if user else [])]
    props = subprocess.run([*base, "show", unit, "-p", "LoadState", "-p", "ActiveState",
                            "-p", "UnitFileState"], check=True, capture_output=True, text=True)
    state = dict(line.split("=", 1) for line in props.stdout.splitlines())
    if (state["LoadState"] != "loaded" or state["ActiveState"] != "inactive"
            or state["UnitFileState"] not in {"disabled", "static", "indirect"}):
        raise ValueError(f"{unit}: {state}")
    return state


def smoke(root):
    env = {"HOME": str(root), "PATH": "/usr/bin:/bin", "LC_ALL": "C.UTF-8",
           "TMPDIR": str(root), "SAL_USE_VCLPLUGIN": "svp"}
    checks = {}

    def run(*cmd, extra=None):
        subprocess.run(cmd, check=True, timeout=120, cwd=root, env={**env, **(extra or {})},
                       stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)

    def verify(name, ok):
        if not ok:
            raise ValueError(name)
        checks[name] = "ok"

    (root / "note.txt").write_text("RuryOS test 35\n", encoding="utf-8")
    run("libreoffice", "--headless", "--convert-to", "pdf", "note.txt")
    verify("libreoffice", (root / "note.pdf").read_bytes().startswith(b"%PDF-"))
    (root / "shape.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="32" height="32">'
                                    '<circle cx="16" cy="16" r="10" fill="blue"/></svg>')
    run("inkscape", "shape.svg", "--export-filename=shape.png")
    verify("inkscape", (root / "shape.png").read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
    with wave.open(str(root / "test.wav"), "wb") as stream:
        stream.setparams((1, 2, 8000, 0, "NONE", "not compressed"))
        stream.writeframes(bytes(4000))
    run("mpv", "--no-config", "--ao=null", "--no-video", "test.wav")
    verify("mpv-null-audio", True)
    run("7z", "a", "sample.7z", "note.txt")
    run("7z", "t", "sample.7z")
    verify("7zip", True)
    extra = {"RESTIC_PASSWORD": secrets.token_hex(24), "RESTIC_REPOSITORY": str(root / "test-repo")}
    run("restic", "init", extra=extra)
    run("restic", "backup", "note.txt", extra=extra)
    run("restic", "restore", "latest", "--target", "restored", extra=extra)
    restored, = (root / "restored").rglob("note.txt")
    verify("restic", hashlib.sha256(restored.read_bytes()).digest() ==
           hashlib.sha256((root / "note.txt").read_bytes()).digest())
    return checks


if __name__ == "__main__":
    if not sys.platform.startswith("linux") or os.geteuid() == 0:
        sys.exit("Run in a Linux user session, without sudo")
    with tempfile.TemporaryDirectory() as temp:
        print(json.dumps(smoke(Path(temp))))
    for unit, user in [("rustdesk", False), ("syncthing@" + pwd.getpwuid(os.getuid()).pw_name, False),
                       ("llama-server", False), ("syncthing", True), ("llama-server", True)]:
        print("user" if user else "system", unit, service_state(unit + ".service", user))
