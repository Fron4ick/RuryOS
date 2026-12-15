import io
import json
from pathlib import Path
import subprocess
import tempfile
import tomllib
import unittest
from unittest.mock import patch

from installer.devtools import devtools as tools


class DevelopmentProfileTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)

    def test_traceability(self):
        profile = tools.read_profile()
        requirements = Path(__file__).resolve().parents[1] / "development/requirements.toml"
        with requirements.open("rb") as stream:
            ids = set(tomllib.load(stream)["requirements"]["M09-T01"])
        self.assertEqual(set(profile), ids - {"R12-1-001"})
        self.assertEqual(len({pkg for row in profile.values() for pkg in row}), 31)

    def test_bad_package_profile(self):
        path = self.root / "bad.toml"
        original = tools.PROFILE.read_text(encoding="utf-8")
        for old, new in [("R12-1-002", "R12-1-999"), ('"git"', '"--option"'),
                         ('"git"', '"git-lfs"'), ('["perf"]', '[]')]:
            with self.subTest(old=old, new=new):
                path.write_text(original.replace(old, new), encoding="utf-8")
                with self.assertRaises(ValueError):
                    tools.read_profile(path)

    def test_installed_package_with_missing_program(self):
        profile = {"R12-1-002": ["github-cli"], "R12-1-004": ["gcc"]}
        actual = tools.coverage(profile, {"github-cli", "gcc"},
                                lambda name, path: name not in ("gh", "g++"))
        self.assertEqual(actual["missing_commands"], ["gh", "g++"])
        self.assertEqual(actual["missing"], [])
        self.assertEqual(actual["complete"], 0)

    def test_command_alone_does_not_prove_package(self):
        result = tools.coverage({"R12-1-012": ["jq", "go-yq"]}, {"jq"},
                                lambda name, path: True)
        self.assertEqual(result["missing"], ["go-yq"])
        self.assertEqual(result["incomplete"], ["R12-1-012"])

    def test_cli_packages_does_not_query_machine(self):
        with patch.object(tools, "invoke") as run, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["packages"]), 0)
            run.assert_not_called()
            self.assertEqual(out.getvalue().split(), sum(tools.read_profile().values(), []))

    def test_smoke_refuses_root(self):
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=0, create=True), patch.object(
                tools, "invoke") as run, patch("sys.stderr", new_callable=io.StringIO):
            with self.assertRaises(SystemExit):
                tools.main(["smoke"])
            run.assert_not_called()

    def test_isolated_environment(self):
        with patch.dict(tools.os.environ, {"GIT_DIR": "other", "GH_TOKEN": "secret"}), patch.object(
                tools.subprocess, "run", return_value=subprocess.CompletedProcess(
                    ["git"], 0, "ok\n")) as run:
            self.assertEqual(tools.invoke(self.root, "git", "status"), "ok")
        args = run.call_args.kwargs
        self.assertEqual(args["env"]["HOME"], str(self.root))
        self.assertNotIn("GH_TOKEN", args["env"])
        self.assertNotIn("GIT_DIR", args["env"])
        self.assertEqual(args["cwd"], self.root)
        self.assertTrue(args["check"])
        self.assertEqual(args["stdin"], subprocess.DEVNULL)

    def test_independent_checks_and_sanitized_error(self):
        def failing(project, run):
            raise subprocess.CalledProcessError(1, ["git", "secret"], stderr="private")

        def passing(project, run):
            self.assertEqual(project.parent, self.root)
            self.assertTrue(project.is_dir())

        results = tools.smoke(self.root, checks=[failing, passing])
        self.assertEqual(results, {"failing": "git exit 1", "passing": "ok"})

    def test_failure_reaches_cli(self):
        good = {"complete": 16, "total": 16, "incomplete": [], "missing": [], "missing_commands": []}
        with patch.object(tools.sys, "platform", "linux"), patch.object(
                tools.os, "geteuid", return_value=1000, create=True), patch.object(
                tools, "invoke", return_value="git"), patch.object(
                tools, "coverage", return_value=good), patch.object(
                tools, "smoke", return_value={"git": "git exit 1"}), patch(
                "sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(tools.main(["smoke"]), 1)
            self.assertFalse(json.loads(out.getvalue())["ok"])
