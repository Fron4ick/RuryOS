"""Build the RuryOS release bundle: Fron Hub package + source + docs + checksums.

Produces ruryos-release-YYYYMMDD.zip with a reproducible SHA256SUMS manifest.
Run from the repository root (or pass --root). Requires the Fron Hub package
built with makepkg (hub/fron-hub-*.pkg.tar.zst).
"""
import argparse
import hashlib
from pathlib import Path
import shutil
import sys
import zipfile

from datetime import datetime


DIRS = ("cli", "hub", "installer", "profiles", "templates", "migration", "benchmarks", "tests")
DOCS = ("README.md", "SPECIFICATION.md", "CHANGELOG.md", "INSTALL.md", "SECURITY.md", "ROADMAP.md")
IGNORE = shutil.ignore_patterns("__pycache__", "*.pyc", "*.iso", "*.qcow2", "*.vhdx", "*.pkg.tar.zst", "*.pkg.tar.xz")


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def find_package(root):
    candidates = sorted((root / "hub").glob("fron-hub-*.pkg.tar.zst"))
    if not candidates:
        raise SystemExit("Пакет не найден: соберите его makepkg в hub/ (или передайте --package)")
    return candidates[-1]


def build(root, output, package):
    root = root.resolve()
    output = output.resolve()
    package = Path(package).resolve()
    if output.exists():
        raise SystemExit(f"Вывод уже существует: {output}")
    staging = output.with_suffix(".staging")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)
    try:
        (staging / "packages").mkdir()
        shutil.copy2(package, staging / "packages" / package.name)
        for name in DIRS:
            source = root / name
            if source.is_dir():
                shutil.copytree(source, staging / name, ignore=IGNORE)
        for name in DOCS:
            source = root / name
            if source.is_file():
                shutil.copy2(source, staging / name)
        sums = []
        for path in sorted(p for p in staging.rglob("*") if p.is_file()):
            rel = path.relative_to(staging).as_posix()
            sums.append(f"{file_hash(path)}  {rel}\n")
        (staging / "SHA256SUMS").write_text("".join(sums), encoding="utf-8")
        base = f"ruryos-release-{datetime.now():%Y%m%d}"
        with zipfile.ZipFile(output, "w", zipfile.ZIP_DEFLATED) as archive:
            for path in sorted(p for p in staging.rglob("*") if p.is_file()):
                archive.write(path, f"{base}/{path.relative_to(staging).as_posix()}")
        return file_hash(output)
    finally:
        shutil.rmtree(staging, ignore_errors=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[2])
    parser.add_argument("--package", type=Path, default=None)
    parser.add_argument("--output", type=Path, default=None)
    args = parser.parse_args()
    package = args.package or find_package(args.root)
    output = args.output or (args.root / f"ruryos-release-{datetime.now():%Y%m%d}.zip")
    try:
        digest = build(args.root, output, package)
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Сборка не удалась: {exc}\n")
    print(f"{output}\nSHA-256 {digest}")


if __name__ == "__main__":
    main()