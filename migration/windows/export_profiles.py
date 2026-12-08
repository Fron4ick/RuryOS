"""Export selected browser bookmarks and editor configuration to a migration archive."""
import argparse
from collections import defaultdict
import html
import json
import os
from pathlib import Path
import sqlite3
import stat
import tempfile

from migration_backup import backup, safe_name
from plan_migration import redirected


def local_file(path):
    info = path.lstat()
    if redirected(info) or not stat.S_ISREG(info.st_mode):
        raise ValueError(f"Expected a local regular file: {path.name}")
    return path


def chromium_nodes(path):
    roots = json.loads(local_file(path).read_text(encoding="utf-8"))["roots"]

    def convert(node):
        kind = node["type"]
        title = node["name"]
        if not isinstance(title, str):
            raise ValueError("Invalid bookmark title")
        if kind == "folder":
            return "folder", title, [convert(child) for child in node["children"]]
        if kind == "url" and isinstance(node["url"], str):
            return "url", title, node["url"]
        raise ValueError("Unsupported Chromium bookmark")
    return [convert(node) for node in roots.values()]


def firefox_nodes(profile):
    path = local_file(profile / "places.sqlite")
    for suffix in ("-wal", "-journal"):
        sidecar = Path(str(path) + suffix)
        if os.path.lexists(sidecar) and local_file(sidecar).stat().st_size:
            raise ValueError("Close Firefox and checkpoint its profile before export")
    db = sqlite3.connect(path.resolve().as_uri() + "?mode=ro&immutable=1", uri=True)
    try:
        children = defaultdict(list)
        root = None
        for ident, parent, guid, kind, title, url in db.execute(
            "SELECT b.id,b.parent,b.guid,b.type,b.title,p.url FROM moz_bookmarks b "
            "LEFT JOIN moz_places p ON b.fk=p.id ORDER BY b.parent,b.position,b.id"
        ):
            if guid == "root________":
                root = ident
            elif guid != "tags________":
                children[parent].append((ident, kind, title or "", url))
        if root is None:
            raise ValueError("Firefox bookmark root missing")

        def walk(parent):
            result = []
            for ident, kind, title, url in children[parent]:
                if kind == 2:
                    result.append(("folder", title, walk(ident)))
                elif kind == 1 and isinstance(url, str):
                    result.append(("url", title, url))
                elif kind == 3:
                    result.append(("separator", "", None))
                else:
                    raise ValueError("Unsupported Firefox bookmark")
            return result
        return walk(root)
    finally:
        db.close()


def bookmark_html(nodes):
    lines = ['<!DOCTYPE NETSCAPE-Bookmark-file-1>', '<META HTTP-EQUIV="Content-Type" CONTENT="text/html; charset=UTF-8">',
             '<TITLE>Bookmarks</TITLE>', '<H1>Bookmarks</H1>']

    def render(entries):
        lines.append("<DL><p>")
        for kind, title, value in entries:
            if kind == "folder":
                lines.append("<DT><H3>" + html.escape(title) + "</H3>")
                render(value)
            elif kind == "separator":
                lines.append("<HR>")
            else:
                lines.append(f'<DT><A HREF="{html.escape(value, quote=True)}">{html.escape(title)}</A>')
        lines.append("</DL><p>")
    render(nodes)
    return "\n".join(lines) + "\n"


def editor_files(profile, kind):
    names = ("settings.json", "keybindings.json", "tasks.json") if kind == "vscode" else (
        "settings.json", "keymap.json", "tasks.json")
    for name in names:
        if os.path.lexists(profile / name):
            yield local_file(profile / name)
    snippets = profile / "snippets"
    if os.path.lexists(snippets):
        if redirected(snippets.lstat()) or not snippets.is_dir():
            raise ValueError("Expected a local snippets directory")
        for path in sorted(snippets.iterdir()):
            if path.suffix.lower() in (".json", ".code-snippets"):
                yield local_file(path)


def export(selections, archive):
    if not selections or os.path.lexists(archive):
        raise ValueError("Select profiles and a new archive")
    for _, profile in selections:
        if not profile.is_dir() or redirected(profile.lstat()) or archive.resolve().is_relative_to(profile.resolve()):
            raise ValueError("Use a local profile directory and a separate archive location")
    with tempfile.TemporaryDirectory(dir=archive.parent) as tmp:
        bundle = Path(tmp) / "profiles"
        bundle.mkdir()
        counts = defaultdict(int)
        for kind, profile in selections:
            counts[kind] += 1
            dest = bundle / f"{kind}-{counts[kind]}"
            dest.mkdir()
            if kind == "chromium":
                sources = [(profile / "Bookmarks", "bookmarks.html"), (profile / "AccountBookmarks", "account-bookmarks.html")]
                available = [(path, name) for path, name in sources if os.path.lexists(path)]
                if not available:
                    raise ValueError("No Chromium bookmarks file found")
                for path, name in available:
                    (dest / name).write_text(bookmark_html(chromium_nodes(path)), encoding="utf-8")
            elif kind == "firefox":
                (dest / "bookmarks.html").write_text(bookmark_html(firefox_nodes(profile)), encoding="utf-8")
            else:
                files = list(editor_files(profile, kind))
                if not files:
                    raise ValueError(f"No supported {kind} settings found")
                for path in files:
                    relative = safe_name(path.relative_to(profile).as_posix())
                    output = dest / relative
                    output.parent.mkdir(exist_ok=True)
                    output.write_bytes(path.read_bytes())
        return backup(bundle, archive)


def main():
    parser = argparse.ArgumentParser(description="Архив выбранных закладок и настроек редакторов")
    parser.add_argument("--output", type=Path, required=True)
    kinds = ("chromium", "firefox", "vscode", "zed")
    for kind in kinds:
        parser.add_argument("--" + kind, type=Path, action="append", default=[], metavar="PROFILE")
    args = parser.parse_args()
    selections = [(kind, path) for kind in kinds for path in getattr(args, kind)]
    try:
        print("Проверено записей:", export(selections, args.output))
    except (OSError, ValueError, TypeError, KeyError, sqlite3.Error, RecursionError) as exc:
        parser.exit(1, f"Ошибка экспорта: {exc}\n")


if __name__ == "__main__":
    main()
