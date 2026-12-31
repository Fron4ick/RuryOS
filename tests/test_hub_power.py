import io
import json
import runpy
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

HUB = Path(__file__).resolve().parents[1] / "hub"


class PowerTests(unittest.TestCase):
    def invoke(self, args, uid=0):
        main = runpy.run_path(str(HUB / "fron-power"))["main"]
        with patch("os.getuid", return_value=uid, create=True), patch("sys.argv", ["helper", *args]):
            return main()

    @patch("subprocess.check_output")
    def test_denied(self, call):
        for args in ([], ["set"], ["set", "nuclear"], ["set", "balanced", "extra"], ["delete"]):
            self.assertEqual(self.invoke(args), 64)
        self.assertEqual(self.invoke(["get"], 1000), 64)
        call.assert_not_called()

    @patch("subprocess.check_output")
    def test_get(self, call):
        call.return_value = b"balanced\n"
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.invoke(["get"]), 0)
        self.assertEqual(json.loads(output.getvalue())["profile"], "balanced")
        self.assertEqual(json.loads(output.getvalue())["available"], ["power-saver", "balanced", "performance"])
        self.assertEqual(call.call_args.args[0][:2], ["/usr/bin/powerprofilesctl", "get"])

    @patch("subprocess.check_output")
    def test_set_whitelisted_profile(self, call):
        call.side_effect = [b"", b"performance\n"]
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.invoke(["set", "performance"]), 0)
        self.assertEqual(json.loads(output.getvalue()), {"profile": "performance"})
        self.assertEqual(call.call_args_list[0].args[0][:3], ["/usr/bin/powerprofilesctl", "set", "performance"])

    def test_authorization(self):
        actions = ElementTree.parse(HUB / "io.ruryos.fron.power.policy").findall("action")
        self.assertEqual(len(actions), 2)
        for action in actions:
            self.assertEqual(action.findtext("defaults/allow_inactive"), "no")
            self.assertEqual(action.findtext("defaults/allow_any"), "no")
            annotations = {node.get("key"): node.text for node in action.findall("annotate")}
            self.assertEqual(annotations["org.freedesktop.policykit.exec.path"], "/usr/local/libexec/fron-power")
            self.assertEqual(annotations["org.freedesktop.policykit.exec.argv1"], action.get("id").split(".")[-1])
        get = actions[0]
        set_action = actions[1]
        self.assertEqual(get.findtext("defaults/allow_active"), "yes")
        self.assertEqual(set_action.findtext("defaults/allow_active"), "auth_admin")


if __name__ == "__main__":
    unittest.main()