"""Regression tests for profile command maps and traceability gaps."""

import unittest

from installer.devtools import toolkit
from installer.devtools import devtools, neural, containers, databases, dotnet, java, network, languages


PROFILE_MODULES = [
    ("installer.devtools.devtools", devtools),
    ("installer.devtools.containers", containers),
    ("installer.devtools.databases", databases),
    ("installer.devtools.dotnet", dotnet),
    ("installer.devtools.java", java),
    ("installer.devtools.network", network),
    ("installer.devtools.neural", neural),
    ("installer.devtools.languages", languages),
]


class CommandMapTests(unittest.TestCase):
    def test_all_command_values_are_tuples_of_strings(self):
        for name, module in PROFILE_MODULES:
            commands = getattr(module, "COMMANDS", None)
            if commands is None:
                continue
            for package, value in commands.items():
                with self.subTest(module=name, package=package):
                    self.assertIsInstance(value, tuple, f"{name}.COMMANDS[{package!r}] is {type(value).__name__}")
                    for command in value:
                        self.assertIsInstance(command, str)

    def test_storage_and_formats_maps_are_tuples(self):
        from installer.storage import storage
        from installer.formats import formats
        for module in (storage, formats):
            for package, value in module.COMMANDS.items():
                with self.subTest(module=module.__name__, package=package):
                    self.assertIsInstance(value, tuple)
                    for command in value:
                        self.assertIsInstance(command, str)

    def test_neural_onnx_cuda_command_key(self):
        self.assertIn("python-onnxruntime-cuda", neural.COMMANDS)
        profile = neural.read_profile()
        package = profile["R13-007"][0]
        self.assertEqual(package, "python-onnxruntime-cuda")
        actual = neural.coverage({"R13-007": [package]}, {package}, lambda name, path: False)
        self.assertEqual(actual["missing_commands"], [])
        self.assertEqual(actual["complete"], 1)

    def test_toolkit_path_includes_arch_perl_dirs(self):
        self.assertIn("/usr/bin/vendor_perl", toolkit.SYSTEM_PATH)
        self.assertIn("/usr/bin", toolkit.SYSTEM_PATH)

    def test_coverage_never_iterates_characters(self):
        for name, module in PROFILE_MODULES:
            if not hasattr(module, "coverage"):
                continue
            profile = module.read_profile()
            actual = module.coverage(profile, set(), lambda command, path: True)
            for command in actual["missing_commands"]:
                with self.subTest(module=name, command=command):
                    self.assertNotEqual(len(command), 1, f"{name} produced a single-character command")

    def test_error_messages_are_formatted(self):
        for name, module in PROFILE_MODULES:
            with open(module.__file__, encoding="utf-8") as stream:
                text = stream.read()
            self.assertNotIn("{{type(exc).__name__}}", text, name)


if __name__ == "__main__":
    unittest.main()