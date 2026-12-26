"""Copy the §12.3 Rust project templates and validate their structure offline."""

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib


TEMPLATES = ("cli", "gui_libcosmic", "web_api", "multithreaded")


def copy_template(source, target):
    """Copy one template directory; only regular files and plain directories travel."""
    if not (source / "Cargo.toml").is_file():
        raise ValueError("missing Cargo.toml")
    target.mkdir(parents=True, exist_ok=True)
    for item in sorted(source.iterdir()):
        if item.is_symlink():
            raise ValueError("redirected template file")
        if item.is_dir():
            shutil.copytree(item, target / item.name, symlinks=False)
        elif item.is_file():
            shutil.copyfile(item, target / item.name)
        else:
            raise ValueError("unexpected template entry")


def validate(root):
    """Validate a copied template offline: parse Cargo.toml and check the entry point."""
    with (root / "Cargo.toml").open("rb") as stream:
        data = tomllib.load(stream)
    package = data.get("package")
    if not isinstance(package, dict) or not package.get("name"):
        raise ValueError("invalid Cargo.toml")
    main = root / "src" / "main.rs"
    if not main.is_file() or not main.read_text(encoding="utf-8").strip():
        raise ValueError("missing or empty main.rs")
    return {"name": package["name"]}


def verify(root):
    results = {}
    for name in TEMPLATES:
        try:
            results[name] = validate(root / name)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            results[name] = type(exc).__name__
    return results


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        print(json.dumps({"ok": False, "error": "run on Linux without sudo"}))
        return 2
    try:
        with tempfile.TemporaryDirectory(prefix="rury-rust-tpl-") as temp:
            root = Path(temp)
            source = Path(__file__).resolve().parent
            for name in TEMPLATES:
                copy_template(source / name, root / name)
            results = verify(root)
    except (OSError, ValueError) as exc:
        print(json.dumps({"ok": False, "error": type(exc).__name__}))
        return 2
    ok = all(isinstance(value, dict) for value in results.values())
    print(json.dumps({"ok": ok, "checks": results}))
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
