import json
from contextlib import closing
from html.parser import HTMLParser
from pathlib import Path
import sqlite3
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "migration/windows"))
import export_profiles as profiles
import migration_backup
import check_bookmarks


class LinkReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.urls = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            self.urls.append(dict(attrs)["href"])


class ProfileExportTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.base = Path(temp.name)
        self.archive = self.base / "export.zip"
        self.chrome = self.base / "chrome"
        self.chrome.mkdir()
        self.url = "https://example.test/?x=1&y=2"
        self.data = json.dumps({"roots": {"bookmark_bar": {"name": "Папка", "type": "folder", "children": [
            {"type": "url", "name": 'A < B', "url": self.url}]}}})
        (self.chrome / "Bookmarks").write_text(self.data)
        (self.chrome / "Login Data").write_bytes(b"private")

    def firefox(self):
        root = self.base / "firefox"
        root.mkdir()
        db = sqlite3.connect(root / "places.sqlite")
        with db:
            db.executescript("""
                CREATE TABLE moz_places(id INTEGER PRIMARY KEY, url TEXT);
                CREATE TABLE moz_bookmarks(id INTEGER PRIMARY KEY,parent INTEGER,guid TEXT,type INTEGER,
                                           title TEXT,fk INTEGER,position INTEGER);
                INSERT INTO moz_places VALUES(1,'https://bookmark.test'),(2,'https://private-history.test');
                INSERT INTO moz_bookmarks VALUES(1,0,'root________',2,'root',NULL,0),
                (2,1,'menu________',2,'Menu',NULL,0),(3,2,'link',1,'Example',1,0),
                (4,2,'sep',3,'',NULL,1),(5,1,'tags________',2,'Tags',NULL,1),
                (6,5,'tag',1,'Duplicate',1,0);
            """)
        db.close()
        return root

    def test_multi_profile_cli_roundtrip(self):
        firefox = self.firefox()
        for kind in ("zed", "vscode"):
            folder = self.base / kind
            (folder / "snippets").mkdir(parents=True)
            (folder / "settings.json").write_bytes(b'// comment\r\n{"theme":"dark"}')
            (folder / "snippets/python.json").write_bytes(b'{}')
            (folder / "private.sqlite").write_bytes(b'private')
        (self.chrome / "AccountBookmarks").write_text(self.data)
        cmd = [sys.executable, profiles.__file__, "--chromium", self.chrome, "--firefox", firefox,
               "--vscode", self.base / "vscode", "--zed", self.base / "zed", "--output", self.archive]
        subprocess.run(cmd, check=True, capture_output=True)
        dest = self.base / "unpacked"
        migration_backup.restore(self.archive, dest)
        migration_backup.read_archive(self.archive, dest, compare=True)
        files = {f.relative_to(dest).as_posix() for f in dest.rglob("*") if f.is_file()}
        self.assertEqual(files, {"chromium-1/bookmarks.html", "chromium-1/account-bookmarks.html",
            "firefox-1/bookmarks.html", "zed-1/settings.json", "vscode-1/settings.json",
            "zed-1/snippets/python.json", "vscode-1/snippets/python.json"})
        for path, url in (("chromium-1/bookmarks.html", self.url), ("firefox-1/bookmarks.html", "https://bookmark.test")):
            parser = LinkReader()
            text = (dest / path).read_text(encoding="utf-8")
            parser.feed(text)
            self.assertEqual(parser.urls, [url])
            self.assertNotIn("private-history", text)
        self.assertIn("A &lt; B", (dest / "chromium-1/bookmarks.html").read_text(encoding="utf-8"))
        self.assertEqual((dest / "zed-1/settings.json").read_bytes(), (self.base / "zed/settings.json").read_bytes())

    def test_wal_and_invalid_json_leave_no_archive(self):
        firefox = self.firefox()
        (firefox / "places.sqlite-wal").write_bytes(b"pending")
        with self.assertRaises(ValueError):
            profiles.export([("chromium", self.chrome), ("firefox", firefox)], self.archive)
        self.assertFalse(self.archive.exists())
        (self.chrome / "Bookmarks").write_text("{")
        with self.assertRaises(ValueError):
            profiles.export([("chromium", self.chrome)], self.archive)
        self.assertFalse(self.archive.exists())

    def test_collision_and_empty_settings(self):
        with self.assertRaises(ValueError):
            profiles.export([("vscode", self.chrome)], self.archive)
        with self.assertRaises(ValueError):
            profiles.export([("chromium", self.chrome)], self.chrome / "out.zip")
        self.archive.write_bytes(b"existing")
        with self.assertRaises(ValueError):
            profiles.export([("chromium", self.chrome)], self.archive)
        self.assertEqual(self.archive.read_bytes(), b"existing")

    def test_multiple_profiles_kept_separate(self):
        profiles.export([("chromium", self.chrome), ("chromium", self.chrome)], self.archive)
        dest = self.base / "unpacked"
        migration_backup.restore(self.archive, dest)
        self.assertEqual((dest / "chromium-1/bookmarks.html").read_bytes(),
                         (dest / "chromium-2/bookmarks.html").read_bytes())

    def test_compare_after_import_at_normal_cli(self):
        firefox = self.firefox()
        with closing(sqlite3.connect(firefox / "places.sqlite")) as db, db:
            db.execute("UPDATE moz_bookmarks SET title='' WHERE guid='link'")
        profiles.export([("chromium", self.chrome), ("firefox", firefox)], self.archive)
        dest = self.base / "restored"
        migration_backup.restore(self.archive, dest)
        imported = self.base / "Bookmarks"
        root = json.loads(self.data)["roots"]["bookmark_bar"]
        wrapper = {"type": "folder", "name": "Импортировано", "children": [root]}
        def check(html, flag, source, code):
            run = subprocess.run([sys.executable, check_bookmarks.__file__, dest / html, flag, source],
                                 capture_output=True)
            self.assertEqual(run.returncode, code, run.stderr)
            self.assertNotIn(b"https://", run.stdout + run.stderr)
        def save():
            imported.write_text(json.dumps({"roots": {"bookmark_bar": wrapper}}), encoding="utf-8")
        save()
        check("chromium-1/bookmarks.html", "--chromium-file", imported, 0)
        check("firefox-1/bookmarks.html", "--firefox-profile", firefox, 0)
        self.assertIn('HREF="https://bookmark.test"></A>', (dest / "firefox-1/bookmarks.html").read_text())
        root["children"][0]["url"] += "/changed"
        save()
        check("chromium-1/bookmarks.html", "--chromium-file", imported, 1)
        (dest / "chromium-1/bookmarks.html").write_text("<html>broken</html>")
        check("chromium-1/bookmarks.html", "--chromium-file", imported, 2)

    def test_bookmark_tree_fidelity(self):
        item = ("url", 'Кавычки " & <', "https://example.test/?q=&amp;")
        other = ("url", "", "https://example.test/other")
        separator = ("separator", "", None)
        nodes = [("folder", "Пустая", []), ("folder", "Ещё", [item, separator, item, other])]
        path = self.base / "bookmarks.html"
        path.write_text(profiles.bookmark_html(nodes), encoding="utf-8")
        self.assertEqual(check_bookmarks.expected_nodes(path), nodes)
        self.assertTrue(check_bookmarks.compare(nodes, [other, *nodes, other]))
        for children in ([item, separator, other], [item, other, separator, item], [item, item, other]):
            self.assertFalse(check_bookmarks.compare(nodes, [nodes[0], ("folder", "Ещё", children)]))
