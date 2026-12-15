import io
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from templates.cpp import smoke


class CppTemplateTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = Path(smoke.__file__).parent
        smoke.copy_template(self.source, self.root)

    def test_matching_profiles(self):
        data = json.loads((self.root / "CMakePresets.json").read_text())
        profiles = {p["name"]: p for p in data["configurePresets"]}
        names = set(smoke.PRESETS) | {"vcpkg"}
        self.assertEqual(set(profiles), names | {"base"})
        self.assertEqual(profiles["base"]["generator"], "Ninja")
        self.assertEqual(profiles["base"]["binaryDir"], "${sourceDir}/build/${presetName}")
        self.assertEqual(profiles["sanitize"]["cacheVariables"]["RURY_SANITIZE"], "ON")
        self.assertIn("$env{VCPKG_ROOT}", profiles["vcpkg"]["cacheVariables"]["CMAKE_TOOLCHAIN_FILE"])
        self.assertEqual(profiles["vcpkg"]["condition"]["type"], "notEquals")
        for key in ("buildPresets", "testPresets"):
            self.assertEqual({p["name"]: p["configurePreset"] for p in data[key]},
                             {name: name for name in names})

    def test_only_explicit_project_files(self):
        self.assertEqual(set(smoke.FILES), {p.name for p in self.root.iterdir()})
        (self.root / ".clangd").unlink()
        other = self.root / "other"
        other.mkdir()
        with self.assertRaises(ValueError):
            smoke.copy_template(self.root, other)

    def write_database(self):
        folder = self.root / "build/sanitize"
        folder.mkdir(parents=True)
        path = folder / "compile_commands.json"
        rows = [{"file": name, "command": "gcc -fsanitize=address,undefined -fno-sanitize-recover=all"}
                for name in ("clamp.c", "main.cpp", "tests.cpp")]
        path.write_text(json.dumps(rows))
        return path, rows

    def test_both_sanitizers_on_all_sources(self):
        path, rows = self.write_database()
        smoke.verify_sanitizers(self.root)
        rows[1]["command"] = "gcc -fsanitize=address -fno-sanitize-recover=all"
        path.write_text(json.dumps(rows))
        with self.assertRaises(ValueError):
            smoke.verify_sanitizers(self.root)

    def test_checks_continue_without_external_profile(self):
        self.write_database()

        def execute(cmd, **kwargs):
            self.assertNotIn("VCPKG_ROOT", kwargs["env"])
            self.assertNotIn("vcpkg", cmd)
            self.assertEqual(kwargs["cwd"], self.root)
            self.assertEqual(kwargs["env"]["HOME"], str(self.root))
            self.assertEqual(kwargs["stdin"], subprocess.DEVNULL)
            self.assertTrue(kwargs["check"])
            if cmd[0] == "clang-format":
                raise subprocess.CalledProcessError(1, cmd, stderr="private")
            return subprocess.CompletedProcess(cmd, 0, "clamp_int" if cmd[0] == "lldb" else "")

        with patch.object(smoke.subprocess, "run", side_effect=execute) as run:
            results = smoke.verify(self.root)
        self.assertEqual(results["format"], "clang-format exit 1")
        self.assertEqual(results["gdb"], "ValueError")
        self.assertEqual(results["lldb"], "ok")
        self.assertEqual(len([call for call in run.call_args_list if call.args[0][0] == "ctest"]), 3)

    def test_smoke_refuses_root(self):
        with patch.object(smoke.sys, "platform", "linux"), patch.object(
                smoke.os, "geteuid", return_value=0, create=True), patch.object(
                smoke, "verify") as verify, patch("sys.stdout", new_callable=io.StringIO) as out:
            self.assertEqual(smoke.main(), 2)
            self.assertFalse(json.loads(out.getvalue())["ok"])
            verify.assert_not_called()
