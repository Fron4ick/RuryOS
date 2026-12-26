"""Copy the §12.6 JavaScript and TypeScript project templates and validate them offline."""

import json
import os
from pathlib import Path
import shutil
import sys
import tempfile


TEMPLATES = ("react", "vue", "svelte", "typescript", "html_css_js")


def copy_template(source, target):
    """Copy one template directory; only regular files and plain directories travel."""
    if not ((source / "package.json").is_file() or (source / "index.html").is_file()):
        raise ValueError("missing manifest")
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
    """Validate a copied template offline: parse package.json and find sources."""
    manifest = root / "package.json"
    name = root.name
    if manifest.is_file():
        data = json.loads(manifest.read_text(encoding="utf-8"))
        if not data.get("name"):
            raise ValueError("invalid package.json")
        name = data["name"]
    suffixes = (".js", ".jsx", ".ts", ".tsx", ".vue", ".svelte", ".css", ".html")
    sources = [p for p in root.rglob("*") if p.is_file() and p.suffix in suffixes]
    if not sources:
        raise ValueError("no source files")
    return {"name": name, "sources": len(sources)}


def verify(root):
    results = {}
    for name in TEMPLATES:
        try:
            results[name] = validate(root / name)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
            results[name] = type(exc).__name__
    return results


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        print(json.dumps({"ok": False, "error": "run on Linux without sudo"}))
        return 2
    try:
        with tempfile.TemporaryDirectory(prefix="rury-js-tpl-") as temp:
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
