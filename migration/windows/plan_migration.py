"""Preview selected Windows folders using file metadata. Never copies user data."""
import argparse
import json
import os
import stat
import sys
import tempfile
from pathlib import Path


def standard_folders():
    import winreg
    names = ("Personal", "My Pictures", "{374DE290-123F-4565-9164-39C4925E467B}")
    with winreg.OpenKey(winreg.HKEY_CURRENT_USER,
                        r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
        return [Path(os.path.expandvars(winreg.QueryValueEx(key, name)[0])) for name in names]


def redirected(info):
    return stat.S_ISLNK(info.st_mode) or bool(getattr(info, "st_file_attributes", 0) &
                                              (stat.FILE_ATTRIBUTE_REPARSE_POINT | stat.FILE_ATTRIBUTE_OFFLINE))


def inspect_root(root):
    root = root.absolute()
    result = {"folder": root.name, "files": [], "directories": [], "excluded": [], "projects": [], "issues": [], "bytes": 0}
    pending = [root]
    while pending:
        path = pending.pop()
        rel = path.relative_to(root).as_posix()
        try:
            info = path.lstat()
            name = path.name.casefold()
            reason = None
            if redirected(info):
                reason = "link_or_offline"
            elif name in {".ssh", ".gnupg", "gnupg"}:
                reason = "separate_secret_transfer"
            elif name == ".git":
                kind = "directory" if stat.S_ISDIR(info.st_mode) else "external_metadata"
                if path != root:
                    result["projects"].append({"path": path.parent.relative_to(root).as_posix(), "metadata": kind})
                reason = "separate_git_metadata"
            elif stat.S_ISDIR(info.st_mode):
                if name in {"node_modules", "__pycache__", ".venv"}:
                    reason = "rebuild_dependency"
                else:
                    children = sorted(path.iterdir(), key=lambda p: p.name)
                    if any(c.name.casefold() == "pyvenv.cfg" for c in children):
                        reason = "rebuild_python_environment"
                    else:
                        if path != root:
                            result["directories"].append(rel)
                        pending.extend(reversed(children))
            elif stat.S_ISREG(info.st_mode) and path != root:
                result["files"].append({"path": rel, "bytes": info.st_size})
                result["bytes"] += info.st_size
            else:
                result["issues"].append({"path": rel, "reason": "unsupported_type"})
            if reason:
                result["excluded"].append({"path": rel, "reason": reason})
        except OSError as exc:
            result["issues"].append({"path": rel, "reason": type(exc).__name__})
    return result


def plan(roots, output=None):
    canonical = [p.resolve() for p in roots]
    for index, path in enumerate(canonical):
        if any(path.is_relative_to(other) or other.is_relative_to(path) for other in canonical[:index]):
            raise ValueError("Selected folders overlap")
        if output and output.resolve().is_relative_to(path):
            raise ValueError("Save the plan outside the selected folders")
    return {"schema_version": 1, "operation": "preview", "roots": [inspect_root(p) for p in roots]}


def save(path, data):
    if os.path.lexists(path):
        raise FileExistsError(path)
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False, mode="w", encoding="utf-8") as file:
        tmp = Path(file.name)
        try:
            json.dump(data, file, ensure_ascii=True, indent=2)
            file.write("\n")
            file.close()
            if os.name == "nt":
                tmp.rename(path)
            else:
                os.link(tmp, path)
        finally:
            file.close()
            tmp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description="Предварительный план миграции по выбранным папкам")
    parser.add_argument("folders", type=Path, nargs="*")
    parser.add_argument("--standard", action="store_true", help="Документы, Изображения и Загрузки Windows")
    parser.add_argument("--output", type=Path, help="Сохранить JSON в новый файл вне исходных папок")
    args = parser.parse_args()
    roots = list(args.folders)
    try:
        if args.standard:
            if os.name != "nt":
                parser.error("--standard требует Windows")
            roots.extend(standard_folders())
        if not roots:
            parser.error("Укажите папки или --standard")
        report = plan(roots, args.output)
        if args.output:
            save(args.output, report)
        else:
            print(json.dumps(report, ensure_ascii=True, indent=2))
    except (OSError, ValueError, RuntimeError) as exc:
        parser.exit(1, f"{exc}\n")
    return 2 if any(root["issues"] for root in report["roots"]) else 0


if __name__ == "__main__":
    sys.exit(main())
