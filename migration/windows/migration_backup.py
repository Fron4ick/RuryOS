"""Private, verified migration archives for one selected folder at a time."""
import argparse
import ctypes
import hashlib
import io
import json
import ntpath
import os
import re
import stat
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path, PureWindowsPath

from plan_migration import inspect_root, redirected

CHUNK = 1024 * 1024


def file_signature(info):
    return info.st_mode, info.st_size, info.st_mtime_ns, info.st_dev, info.st_ino


def safe_name(name):
    if not isinstance(name, str) or not name:
        raise ValueError("Invalid archive path")
    for part in name.split("/"):
        reserved = ntpath.isreserved(part) if hasattr(ntpath, "isreserved") else PureWindowsPath(part).is_reserved()
        if (part in {"", ".", ".."} or part.endswith((" ", ".")) or
                re.search(r'[<>:"\\|?*\x00-\x1f]', part) or reserved):
            raise ValueError(f"Nonportable archive path: {name!r}")
    return name


def worktree_layout(root, projects):
    """Pair administrative directories and checkouts without following external pointers."""
    checkouts = {root / entry["path"] / ".git" for entry in projects if entry["metadata"] != "directory"}
    admins = {}
    replacements = {}

    def pointer(path, prefix=""):
        info = path.lstat()
        if redirected(info) or not stat.S_ISREG(info.st_mode) or info.st_size > 32768:
            raise ValueError("Invalid worktree pointer")
        line = os.fsdecode(path.read_bytes()).rstrip("\r\n")
        if not line.startswith(prefix) or not line[len(prefix):]:
            raise ValueError("Invalid worktree pointer")
        return Path(os.path.abspath(path.parent / line[len(prefix):]))

    def relative_link(path, destination, prefix=""):
        relative = Path(os.path.relpath(destination, path.parent)).as_posix()
        replacements[path] = os.fsencode(prefix + relative + "\n")

    for entry in projects:
        if entry["metadata"] != "directory":
            continue
        common = root / entry["path"] / ".git"
        registry = common / "worktrees"
        if not os.path.lexists(registry):
            continue
        if redirected(registry.lstat()) or not registry.is_dir():
            raise ValueError("Invalid worktree registry")
        registered = list(registry.iterdir())
        if not registered:
            continue
        for admin in registered:
            if redirected(admin.lstat()) or not admin.is_dir():
                raise ValueError("Invalid worktree administration directory")
            marker = pointer(admin / "gitdir")
            if marker not in checkouts or marker in admins or pointer(marker, "gitdir: ") != admin:
                raise ValueError("Select a common parent containing all linked worktrees")
            if pointer(admin / "commondir") != common or (admin / "config.worktree").exists():
                raise ValueError("Unsupported worktree metadata or per-worktree configuration")
            admins[marker] = admin
            relative_link(marker, admin, "gitdir: ")
            relative_link(admin / "gitdir", marker)
            relative_link(admin / "commondir", common)

        config = common / "config"
        if redirected(config.lstat()) or not config.is_file():
            raise ValueError("Unsupported worktree configuration")
        with tempfile.TemporaryDirectory() as temp:
            copy = Path(temp) / "config"
            copy.write_bytes(config.read_bytes())
            for key, value in (("core.repositoryformatversion", "1"), ("extensions.relativeWorktrees", "true")):
                subprocess.run(["git", "config", "--file", str(copy), key, value],
                               check=True, capture_output=True, timeout=60)
            replacements[config] = copy.read_bytes()
    if admins.keys() != checkouts:
        raise ValueError("Select a common parent containing all linked worktrees")
    return admins, replacements


def snapshot(root):
    preview = inspect_root(root)
    if preview["issues"]:
        raise ValueError("Source inventory has errors; inspect the preview")
    excluded = {entry["path"]: entry["reason"] for entry in preview["excluded"]}
    if "." in excluded or "link_or_offline" in excluded.values():
        raise ValueError("Source contains a link, offline item or excluded root; review the preview")
    paths = [root / name for name in preview["directories"]]
    paths.extend(root / f["path"] for f in preview["files"])
    indexed_modes = {}
    admins, replacements = worktree_layout(root, preview["projects"])
    for entry in preview["projects"]:
        project = root / entry["path"]
        gitdir = project / ".git"
        if gitdir not in admins and any(os.path.lexists(gitdir / flag) for flag in (
                "config.worktree", "commondir", "modules", "objects/info/alternates", "shallow")):
            raise ValueError("Linked worktree, submodule or non-standalone Git repository; archive not created")
        def git(*args):
            env = {key: value for key, value in os.environ.items() if not key.upper().startswith("GIT_")}
            # Filesystems without ownership records (exFAT, FAT32) make Git report
            # "dubious ownership" for every repository it opens. Announce each
            # repository directory so a backup stored on an external disk works
            # without manual global configuration.
            safe = []
            for candidate in (project, *project.parents):
                safe.extend(["-c", f"safe.directory={candidate}"])
            return subprocess.run(["git", "--no-optional-locks", "-C", str(project), *safe, *args],
                                  env=env, capture_output=True, timeout=60)
        settings = git("config", "--local", "--get-regexp", r"^(core\.worktree|include.*\.path|extensions\.partialclone|remote\..*\.promisor)$")
        if settings.returncode != 1:
            raise ValueError("External Git configuration or repository location requires separate migration")
        index = git("ls-files", "--stage", "-z")
        if index.returncode:
            raise ValueError("Git index unavailable")
        for record in index.stdout.split(b"\0"):
            if not record:
                continue
            mode, filename = record.split(b"\t", 1)
            path = project / os.fsdecode(filename)
            if os.name == "nt" and mode.endswith(b" 0"):
                indexed_modes[path] = mode.split()[0] == b"100755"
            if mode.startswith((b"160000 ", b"120000 ")) or any(
                    parent.relative_to(root).as_posix() in excluded
                    for parent in (path, *path.parents) if parent.is_relative_to(root)):
                raise ValueError("Tracked item conflicts with exclusions or requires special handling")
        if gitdir in admins:
            paths.append(gitdir)
            continue
        pending = [gitdir]
        while pending:
            path = pending.pop()
            info = path.lstat()
            if redirected(info) or path.name.endswith((".lock", ".promisor")):
                raise ValueError("Git metadata busy, linked or dependent on external objects")
            paths.append(path)
            if stat.S_ISDIR(info.st_mode):
                pending.extend(path.iterdir())

    inventory = {}
    seen = set()
    for path in sorted(paths):
        name = safe_name(path.relative_to(root).as_posix())
        info = path.lstat()
        if redirected(info) or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
            raise ValueError("Unexpected file type")
        if name.casefold() in seen:
            raise ValueError("Case-insensitive path collision")
        seen.add(name.casefold())
        inventory[name] = file_signature(info)
    return inventory, excluded, replacements, indexed_modes


def transfer(reader, writer=None):
    digest = hashlib.sha256()
    size = 0
    while chunk := reader.read(CHUNK):
        if writer is not None:
            writer.write(chunk)
        digest.update(chunk)
        size += len(chunk)
    return size, digest.hexdigest()


def read_archive(path, target=None, compare=False):
    remaining = set()
    if compare:
        if target is None or redirected(target.lstat()) or not target.is_dir():
            raise ValueError("Comparison requires a local directory")
        pending = [target]
        while pending:
            for entry in pending.pop().iterdir():
                info = entry.lstat()
                if redirected(info) or not (stat.S_ISDIR(info.st_mode) or stat.S_ISREG(info.st_mode)):
                    raise ValueError(f"Unexpected linked or special item: {entry.name}")
                remaining.add(entry.relative_to(target).as_posix())
                if stat.S_ISDIR(info.st_mode):
                    pending.append(entry)
    with zipfile.ZipFile(path) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        if manifest["version"] != 1 or not isinstance(manifest["entries"], list):
            raise ValueError("Unsupported archive manifest")
        expected = ["manifest.json"]
        names = set()
        directories = set()
        for index, row in enumerate(manifest["entries"]):
            name = safe_name(row["path"])
            parent = name.rpartition("/")[0]
            if name.casefold() in names or (parent and parent not in directories):
                raise ValueError("Duplicate path or missing parent directory")
            names.add(name.casefold())
            dest = target / name if target is not None else None
            if compare:
                if name not in remaining:
                    raise ValueError(f"Missing restored entry: {name}")
                remaining.remove(name)
            if row["kind"] == "directory":
                directories.add(name)
                if compare and not dest.is_dir():
                    raise ValueError(f"Expected directory: {name}")
                if dest is not None and not compare:
                    dest.mkdir()
                continue
            if row["kind"] != "file":
                raise ValueError("Invalid entry type")
            if type(row.get("executable")) is not bool:
                raise ValueError(f"Invalid executable flag: {name}")
            blob = f"data/{index}"
            expected.append(blob)
            with archive.open(blob) as reader:
                if dest is None or compare:
                    size, digest = transfer(reader)
                else:
                    with dest.open("xb") as writer:
                        size, digest = transfer(reader, writer)
                    if os.name != "nt":
                        dest.chmod(0o700 if row["executable"] else 0o600)
            if size != row["size"] or digest != row["sha256"]:
                raise ValueError(f"Content verification failed: {name}")
            if compare:
                if os.name != "nt" and bool(dest.stat().st_mode & stat.S_IXUSR) != row["executable"]:
                    raise ValueError(f"Restored executable flag differs: {name}")
                with dest.open("rb") as restored:
                    if transfer(restored) != (size, digest):
                        raise ValueError(f"Restored content differs: {name}")
        if remaining:
            raise ValueError(f"Unexpected restored entry: {min(remaining)}")
        if sorted(archive.namelist()) != sorted(expected):
            raise ValueError("Unexpected or duplicate archive members")
        return len(names)


def backup(root, output):
    root = root.absolute()
    if not root.is_dir() or output.resolve().is_relative_to(root.resolve()) or os.path.lexists(output):
        raise ValueError("Choose a source folder and a new archive outside it")
    before, excluded, replacements, indexed_modes = snapshot(root)
    with tempfile.TemporaryDirectory(dir=output.parent) as temp:
        tmp = Path(temp) / "backup.zip"
        entries = []
        with zipfile.ZipFile(tmp, "x", compression=zipfile.ZIP_DEFLATED) as archive:
            for index, (name, signature) in enumerate(before.items()):
                mode = signature[0]
                if stat.S_ISDIR(mode):
                    entries.append({"path": name, "kind": "directory"})
                    continue
                with (root / name).open("rb") as reader, archive.open(f"data/{index}", "w", force_zip64=True) as writer:
                    if file_signature(os.fstat(reader.fileno())) != signature:
                        raise ValueError("Source file changed before copying")
                    replacement = replacements.get(root / name)
                    size, digest = transfer(reader if replacement is None else io.BytesIO(replacement), writer)
                if replacement is None and size != signature[1]:
                    raise ValueError("Source changed during backup")
                entries.append({"path": name, "kind": "file", "size": size,
                                "sha256": digest, "executable": indexed_modes.get(root / name, bool(mode & 0o111))})
            archive.writestr("manifest.json", json.dumps({"version": 1, "entries": entries, "excluded": excluded}))
        if snapshot(root) != (before, excluded, replacements, indexed_modes):
            raise ValueError("Source changed during backup; retry with applications closed")
        read_archive(tmp)
        if os.name == "nt":
            tmp.rename(output)
        else:
            tmp.chmod(0o600)
            os.link(tmp, output)
    return len(entries)


def restore(archive, target):
    if os.path.lexists(target):
        raise FileExistsError(target)
    with tempfile.TemporaryDirectory(dir=target.parent) as staging:
        tree = Path(staging) / "restore"
        tree.mkdir(mode=0o700)
        count = read_archive(archive, tree)
        if os.name == "nt":
            tree.rename(target)
        elif sys.platform == "linux":
            libc = ctypes.CDLL(None, use_errno=True)
            if libc.renameat2(-100, os.fsencode(tree), -100, os.fsencode(target), 1):
                err = ctypes.get_errno()
                raise OSError(err, os.strerror(err), target)
        else:
            raise ValueError("Restore requires Windows or Linux")
    return count


def main():
    parser = argparse.ArgumentParser(description="Резервная копия, проверка и восстановление одной папки")
    cmds = parser.add_subparsers(dest="action", required=True)
    for action, args in (("backup", ("source", "archive")), ("verify", ("archive",)),
                         ("restore", ("archive", "destination")), ("compare", ("archive", "destination"))):
        command = cmds.add_parser(action)
        for arg in args:
            command.add_argument(arg, type=Path)
    args = parser.parse_args()
    try:
        if args.action == "backup":
            count = backup(args.source.absolute(), args.archive)
        elif args.action == "restore":
            count = restore(args.archive, args.destination)
        elif args.action == "compare":
            count = read_archive(args.archive, args.destination, compare=True)
        else:
            count = read_archive(args.archive)
    except (OSError, ValueError, KeyError, TypeError, RuntimeError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        parser.exit(1, f"Ошибка: {exc}\n")
    print(f"Проверено записей: {count}")


if __name__ == "__main__":
    main()
