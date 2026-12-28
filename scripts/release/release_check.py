"""Release-material checks for final artifacts and checksums (§25)."""

import argparse
import hashlib
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
MATERIALS = (
    "README.md", "SPECIFICATION.md", "ROADMAP.md", "development/ACCEPTANCE.md",
    "development/RELEASE-MATERIALS.md", "installer/preflight/linux_audit.py",
    "migration/windows/Export-FronHardware.ps1", "hub/PKGBUILD", "cli/fronctl",
    "installer/mpv/mpv.conf", "installer/storage/storage.py", "installer/formats/formats.py",
    "benchmarks/bench.py", "templates/cpp/README.md",
)


def digest(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def check(root=ROOT):
    missing = [name for name in MATERIALS if not (root / name).is_file()]
    checksums = {name: digest(root / name) for name in MATERIALS if (root / name).is_file()}
    return {"ok": not missing, "missing": missing, "files": len(checksums), "sha256": checksums}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", help="write checksums JSON")
    args = parser.parse_args(argv)
    report = check()
    text = json.dumps(report, ensure_ascii=False, indent=2)
    if args.output:
        Path(args.output).write_text(text + "\n", encoding="utf-8")
    print(text)
    return 0 if report["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
