import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "installer/preflight"))
import release_check as release


class ReleaseTests(unittest.TestCase):
    def test_digest_and_filename_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            image = Path(tmp) / release.IMAGE
            checksum = image.with_suffix(".iso.sha256")
            image.write_bytes(b"fixture")
            digest = hashlib.sha256(b"fixture").hexdigest()
            for name in (release.IMAGE, "*" + release.IMAGE, "./" + release.IMAGE):
                checksum.write_text(f"{digest}  {name}\n")
                self.assertEqual(release.verify_image(image, checksum)["sha256"], digest)
            image.write_bytes(b"changed")
            with self.assertRaises(ValueError):
                release.verify_image(image, checksum)
            checksum.write_text(f"{digest}  wrong.iso\n")
            with self.assertRaisesRegex(ValueError, "одного файла"):
                release.verify_image(image, checksum)

    def test_manifest_cli_exit_codes(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "packages.txt"
            complete = "".join(f"{k} {v}\n" for k, v in release.PACKAGES.items())
            for data, code in ((complete, 0), ("", 1), (complete.replace("0.13.1", "0.12.0"), 1)):
                path.write_text(data)
                reply = subprocess.run([sys.executable, release.__file__, "manifest", str(path)],
                                       capture_output=True, text=True)
                self.assertEqual(reply.returncode, code)
                self.assertEqual(set(json.loads(reply.stdout)), set(release.PACKAGES))
        with self.assertRaises(ValueError):
            release.package_report(complete + complete)
