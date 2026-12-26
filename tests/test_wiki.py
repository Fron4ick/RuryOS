import io
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.wiki import wiki as tools


class WikiSourcesTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        sources = tools.read_sources()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M14-T01"])
        self.assertEqual(set(sources), tools.SOURCE_IDS)
        self.assertEqual(set(sources), ids)
        self.assertEqual(len(sources), 18)

    def test_all_urls_https(self):
        for row in tools.read_sources().values():
            self.assertTrue(row["url"].startswith("https://"), row["url"])

    def test_bad_source(self):
        path = self.root / "bad.toml"
        original = tools.HERE.joinpath("sources.toml").read_text(encoding="utf-8")
        for old, new in [("schema = 1", "schema = 2"), ("R27-001", "R27-999"),
                         ("https://wiki.cachyos.org/", "http://wiki.cachyos.org/")]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_sources(path)

    def test_by_topic_groups(self):
        grouped = tools.by_topic(tools.read_sources())
        self.assertIn("CachyOS", grouped)
        self.assertIn("Мультимедиа", grouped)
        self.assertIn("mpv.io/manual", " ".join(grouped["Мультимедиа"]))

    def test_cli_sources(self):
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["sources"]), 0)
            payload = json.loads(out.getvalue())
            self.assertIn("CachyOS", payload)
