import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from templates.javascript import smoke


class JavaScriptTemplateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = Path(smoke.__file__).parent

    def test_all_templates_declared(self):
        names = [item.name for item in self.source.iterdir()
                 if (item / "package.json").is_file() or (item / "index.html").is_file()]
        self.assertEqual(set(names), set(smoke.TEMPLATES))

    def test_copy_template(self):
        smoke.copy_template(self.source / "react", self.root / "react")
        self.assertTrue((self.root / "react" / "package.json").is_file())
        self.assertTrue((self.root / "react" / "src" / "App.jsx").is_file())

    def test_missing_manifest_rejected(self):
        with self.assertRaises(ValueError):
            smoke.copy_template(self.root, self.root / "empty")

    def test_validate_parses(self):
        smoke.copy_template(self.source / "typescript", self.root / "typescript")
        result = smoke.validate(self.root / "typescript")
        self.assertEqual(result["name"], "rury-ts")
        self.assertGreaterEqual(result["sources"], 1)

    def test_plain_html_template_has_no_manifest(self):
        smoke.copy_template(self.source / "html_css_js", self.root / "html_css_js")
        result = smoke.validate(self.root / "html_css_js")
        self.assertEqual(result["name"], "html_css_js")
        self.assertGreaterEqual(result["sources"], 1)

    def test_verify_reports_all_templates(self):
        for name in smoke.TEMPLATES:
            smoke.copy_template(self.source / name, self.root / name)
        results = smoke.verify(self.root)
        self.assertEqual(set(results), set(smoke.TEMPLATES))
        self.assertTrue(all(isinstance(value, dict) for value in results.values()))

    def test_main_refuses_root(self):
        with patch.object(smoke.sys, "platform", "linux"), patch.object(
                smoke.os, "geteuid", return_value=0, create=True), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(smoke.main(), 2)
            self.assertFalse(json.loads(out.getvalue())["ok"])
