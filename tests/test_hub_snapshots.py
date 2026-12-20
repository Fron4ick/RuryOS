import io
import json
import runpy
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree

HUB = Path(__file__).resolve().parents[1] / "hub"


class SnapshotTests(unittest.TestCase):
    def invoke(self, args, uid=0):
        main = runpy.run_path(str(HUB / "fron-snapshots"))["main"]
        with patch("os.getuid", return_value=uid, create=True), patch("sys.argv", ["helper", *args]):
            return main()

    @patch("subprocess.check_output")
    def test_denied(self, call):
        for args in ([], ["delete"], ["list", "extra"], ["create", "--config", "home"]):
            self.assertEqual(self.invoke(args), 64)
        self.assertEqual(self.invoke(["create"], 1000), 64)
        call.assert_not_called()

    @patch("subprocess.check_output")
    def test_create_and_list(self, call):
        call.side_effect = [b"13", b'{"root":[{"number":0},{"number":13}]}']
        with redirect_stdout(io.StringIO()) as output:
            self.assertEqual(self.invoke(["create"]), 0)
        self.assertEqual(json.loads(output.getvalue()), {"created": 13, "rows": [{"number": 13}]})
        self.assertEqual(call.call_args_list[0].args[0][:4], ["/usr/bin/snapper", "-c", "root", "create"])
        self.assertIn("list", call.call_args.args[0])

    def test_authorization(self):
        actions = ElementTree.parse(HUB / "io.ruryos.fron.snapshots.policy").findall("action")
        self.assertEqual(len(actions), 2)
        for action in actions:
            self.assertEqual(action.findtext("defaults/allow_active"), "auth_admin")
            self.assertEqual(action.findtext("defaults/allow_inactive"), "no")
            self.assertEqual(action.findtext("defaults/allow_any"), "no")
            annotations = {node.get("key"): node.text for node in action.findall("annotate")}
            self.assertEqual(annotations["org.freedesktop.policykit.exec.path"], "/usr/local/libexec/fron-snapshots")
            self.assertEqual(annotations["org.freedesktop.policykit.exec.argv1"], action.get("id").split(".")[-1])
