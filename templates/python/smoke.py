"""Copy the §12.2 Python project templates and validate their structure offline."""

import ast
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import tomllib


TEMPLATES = ("cli", "web_server", "rest_api", "data_analysis", "jupyter", "gui", "cuda")


def copy_template(source, target):
    """Copy one template directory; only regular files and plain directories travel."""
    if not (source / "pyproject.toml").is_file():
        raise ValueError("missing pyproject.toml")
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
    """Validate a copied template offline: parse TOML and every Python source."""
    with (root / "pyproject.toml").open("rb") as stream:
        data = tomllib.load(stream)
    project = data.get("project")
    if (not isinstance(project, dict) or not project.get("name")
            or not project.get("requires-python")):
        raise ValueError("invalid pyproject.toml")
    sources = list((root / "src").rglob("*.py")) if (root / "src").is_dir() else []
    for path in sources:
        ast.parse(path.read_text(encoding="utf-8"))
    notebooks = list(root.rglob("*.ipynb"))
    for path in notebooks:
        notebook = json.loads(path.read_text(encoding="utf-8"))
        if not isinstance(notebook.get("cells"), list):
            raise ValueError("invalid notebook")
    return {"name": project["name"], "sources": len(sources), "notebooks": len(notebooks)}


def verify(root):
    results = {}
    for name in TEMPLATES:
        try:
            results[name] = validate(root / name)
        except (OSError, ValueError, KeyError, TypeError, json.JSONDecodeError,
                SyntaxError) as exc:
            results[name] = type(exc).__name__
    return results


def main():
    if sys.platform != "linux" or os.geteuid() == 0:
        print(json.dumps({"ok": False, "error": "run on Linux without sudo"}))
        return 2
    try:
        with tempfile.TemporaryDirectory(prefix="rury-python-tpl-") as temp:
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
