import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from templates.python import smoke


class PythonTemplateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = Path(smoke.__file__).parent

    def test_all_templates_declared(self):
        names = [item.name for item in self.source.iterdir()
                 if (item / "pyproject.toml").is_file()]
        self.assertEqual(set(names), set(smoke.TEMPLATES))

    def test_copy_template(self):
        smoke.copy_template(self.source / "cli", self.root / "cli")
        self.assertTrue((self.root / "cli" / "pyproject.toml").is_file())
        self.assertTrue((self.root / "cli" / "src" / "rury_cli" / "__main__.py").is_file())

    def test_missing_pyproject_rejected(self):
        with self.assertRaises(ValueError):
            smoke.copy_template(self.root, self.root / "empty")

    def test_validate_parses_sources(self):
        smoke.copy_template(self.source / "cli", self.root / "cli")
        result = smoke.validate(self.root / "cli")
        self.assertEqual(result["name"], "rury-cli")
        self.assertGreaterEqual(result["sources"], 1)
        self.assertEqual(result["notebooks"], 0)

    def test_verify_reports_all_templates(self):
        for name in smoke.TEMPLATES:
            smoke.copy_template(self.source / name, self.root / name)
        results = smoke.verify(self.root)
        self.assertEqual(set(results), set(smoke.TEMPLATES))
        self.assertTrue(all(isinstance(value, dict) for value in results.values()))

    def test_bad_source_reported(self):
        smoke.copy_template(self.source / "cli", self.root / "cli")
        (self.root / "cli" / "src" / "rury_cli" / "__main__.py").write_text("def :\n")
        results = smoke.verify(self.root)
        self.assertEqual(results["cli"], "SyntaxError")

    def test_main_refuses_root(self):
        with patch.object(smoke.sys, "platform", "linux"), patch.object(
                smoke.os, "geteuid", return_value=0, create=True), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(smoke.main(), 2)
            self.assertFalse(json.loads(out.getvalue())["ok"])
