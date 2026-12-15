"""Reproducible Fron source bundle. Compare the ZIP digest over a trusted channel."""

import argparse
from hashlib import sha256
from io import BytesIO
from pathlib import Path
import stat
import zipfile


ROOT = Path(__file__).resolve().parent.parent.parent
FILES = (
    "cli/__init__.py", "cli/archive.py", "cli/fronctl", "cli/main.py",
    "cli/profiles.py", "cli/README.md", "cli/retention.py",
    "installer/__init__.py",
    "installer/devtools/devtools.py", "installer/devtools/devtools.toml",
    "installer/devtools/README.md",
    "installer/recovery/snapper_policy.py", "installer/recovery/SNAPPER.md",
    "installer/recovery/update_check.py", "installer/recovery/UPDATE.md",
    "installer/terminal/fron.fish", "installer/terminal/README.md",
    "installer/terminal/starship.toml", "installer/terminal/terminal.py",
    "installer/terminal/terminal.toml",
    "installer/virtualbox/verify_workstation.py",
    "installer/workstation/CONFIG.md", "installer/workstation/export_config.py",
    "installer/workstation/README.md", "installer/workstation/smoke.py",
    "installer/workstation/workstation.py", "installer/workstation/workstation.toml",
    "profiles/developer.toml", "profiles/workstation.toml",
    "templates/cpp/.clang-format", "templates/cpp/.clang-tidy", "templates/cpp/.clangd",
    "templates/cpp/.gitignore", "templates/cpp/clamp.c", "templates/cpp/clamp.h",
    "templates/cpp/CMakeLists.txt", "templates/cpp/CMakePresets.json",
    "templates/cpp/main.cpp", "templates/cpp/README.md", "templates/cpp/smoke.py",
    "templates/cpp/tests.cpp",
)
LIMIT = 1024 * 1024


def mode(name):
    return 0o755 if name == "cli/fronctl" else 0o644


def encode(files):
    sums = "".join(f"{sha256(files[name]).hexdigest()}  {name}\n" for name in FILES)
    buffer = BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for name, payload in [*files.items(), ("SHA256SUMS", sums.encode("ascii"))]:
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = (stat.S_IFREG | mode(name)) << 16
            archive.writestr(entry, payload)
    result = buffer.getvalue()
    if len(result) > 8 * LIMIT:
        raise ValueError("Bundle too large")
    return result


def build(output, root=ROOT):
    files = {}
    root = root.resolve()
    for name in FILES:
        path = root / name
        if path.resolve() != path or not path.is_file() or path.stat().st_size > LIMIT:
            raise ValueError(f"Invalid bundle source: {name}")
        files[name] = path.read_bytes().replace(b"\r\n", b"\n")
    data = encode(files)
    with output.open("xb") as stream:
        stream.write(data)
    return sha256(data).hexdigest()


def verify(bundle, destination=None):
    with bundle.open("rb") as stream:
        data = stream.read(8 * LIMIT + 1)
    if len(data) > 8 * LIMIT:
        raise ValueError("Bundle too large")
    with zipfile.ZipFile(BytesIO(data)) as archive:
        if archive.namelist() != [*FILES, "SHA256SUMS"]:
            raise ValueError("Unexpected bundle paths")
        for item in archive.infolist():
            if (item.compress_type != zipfile.ZIP_STORED or item.file_size > LIMIT
                    or item.compress_size != item.file_size or item.flag_bits != 0
                    or item.external_attr >> 16 != stat.S_IFREG | mode(item.filename)):
                raise ValueError("Invalid bundle entry")
        files = {name: archive.read(name) for name in FILES}
        # Regenerate every checksum and all ZIP metadata, including permissions.
        if encode(files) != data:
            raise ValueError("Bundle or checksums changed")
        if destination is not None:
            destination.mkdir(mode=0o700)
            for name in archive.namelist():
                path = destination / name
                path.parent.mkdir(parents=True, exist_ok=True)
                with path.open("xb") as stream:
                    stream.write(archive.read(name))
                path.chmod(mode(name))
    return sha256(data).hexdigest()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    for action in ("build", "verify", "unpack"):
        sub = commands.add_parser(action)
        sub.add_argument("bundle", type=Path)
        if action == "unpack":
            sub.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "build":
            print(build(args.bundle))
        else:
            print(verify(args.bundle, getattr(args, "destination", None)))
    except (OSError, ValueError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Bundle operation failed ({type(exc).__name__})\n")
