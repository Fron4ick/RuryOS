import io
import json
from pathlib import Path
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.reserve import reserve as tools


class ReserveCardsTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        cards = tools.read_cards()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M07-T06"])
        self.assertEqual(set(cards), tools.CARD_IDS)
        self.assertEqual(ids - set(cards), {"R17-001", "R17-002", "R17-026", "R17-027"})
        self.assertEqual(len(cards), 23)

    def test_every_card_complete(self):
        for rid, card in tools.read_cards().items():
            for field in tools.FIELDS:
                self.assertTrue(card[field].strip(), f"{rid}.{field}")

    def test_bad_card(self):
        path = self.root / "bad.toml"
        original = tools.HERE.joinpath("reserve.toml").read_text(encoding="utf-8")
        for old, new in [("schema = 1", "schema = 2"), ("R17-003", "R17-999"),
                         ('name = "KDE Plasma"', 'name = ""')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_cards(path)

    def test_extract_packages(self):
        cards = tools.read_cards()
        packages = tools.extract_packages(cards)
        self.assertIn("plasma", packages)
        self.assertIn("hyprland", packages)
        self.assertIn("wine", packages)
        self.assertIn("bottles", packages)
        self.assertNotIn("JetBrains", packages)

    def test_cli_cards_does_not_query_machine(self):
        with patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["cards"]), 0)
            payload = json.loads(out.getvalue())
            self.assertEqual(set(payload), tools.CARD_IDS)

    def test_check_refuses_non_linux(self):
        with patch.object(tools.sys, "platform", "win32"), patch(
                "sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["check"])
