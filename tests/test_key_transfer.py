from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "migration/windows"))
import key_transfer as keys


class KeyTests(unittest.TestCase):
    def test_ssh_recipient_roundtrip(self):
        try:
            openssl = keys.executable("openssl")
        except FileNotFoundError:
            self.skipTest("OpenSSL missing")
        keygen = shutil.which("ssh-keygen")
        if not keygen:
            self.skipTest("OpenSSH missing")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            ssh = root / "id_ed25519"
            envelope = root / "key.cms"
            restored = root / "restored"
            cert = root / "recipient.pem"
            identity = root / "recipient.key"
            subprocess.run([keygen, "-q", "-t", "ed25519", "-N", "", "-f", ssh], check=True, capture_output=True)
            subprocess.run([openssl, "req", "-x509", "-newkey", "rsa:2048", "-noenc", "-days", "1",
                            "-subj", "/CN=Disposable", "-keyout", identity, "-out", cert], capture_output=True, check=True)
            cli = [sys.executable, keys.__file__]
            seal = [*cli, "seal", ssh, "--certificate", cert, "--output", envelope]
            recover = [*cli, "restore", envelope, "--certificate", cert, "--identity", identity, "--output", restored]
            subprocess.run(seal, capture_output=True, check=True)
            self.assertNotIn(b"OPENSSH PRIVATE KEY", envelope.read_bytes())
            self.assertNotEqual(subprocess.run(seal, capture_output=True).returncode, 0)
            wrong = root / "wrong.key"
            subprocess.run([openssl, "genpkey", "-algorithm", "RSA", "-out", wrong],
                           capture_output=True, check=True)
            wrong_cmd = [wrong if arg == identity else arg for arg in recover]
            self.assertNotEqual(subprocess.run(wrong_cmd, capture_output=True).returncode, 0)
            self.assertFalse(restored.exists())
            plaintext = subprocess.check_output([openssl, "cms", "-decrypt", "-binary", "-inform", "DER",
                                                 "-in", envelope, "-recip", cert, "-inkey", identity])
            self.assertEqual(ssh.read_bytes(), plaintext)
            recovered = subprocess.run(recover, capture_output=True)
            if recovered.returncode:
                self.assertIn(b"Private Windows ACL could not be verified", recovered.stderr)
                self.assertFalse(restored.exists())
            else:
                self.assertEqual(ssh.read_bytes(), restored.read_bytes())
                self.assertEqual(subprocess.check_output([keygen, "-y", "-f", restored]).split()[:2],
                                 Path(str(ssh)+".pub").read_bytes().split()[:2])
                restored.unlink()
            encrypted = bytearray(envelope.read_bytes())
            encrypted[-1] ^= 1
            envelope.write_bytes(encrypted)
            self.assertNotEqual(subprocess.run(recover, capture_output=True).returncode, 0)
            self.assertFalse(restored.exists())

    def test_gpg_selector_and_empty_export(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(keys, "executable", return_value="gpg"):
            with self.assertRaises(ValueError):
                keys.gpg_secret(Path(tmp), "short")
            fingerprint = "AB" * 20
            with patch.object(keys.subprocess, "run", return_value=subprocess.CompletedProcess([], 0, b"")) as run:
                with self.assertRaises(ValueError):
                    keys.gpg_secret(Path(tmp), fingerprint)
                self.assertEqual(run.call_args.args[0][-2:], ["--export-secret-keys", fingerprint])

    def test_native_disposable_openpgp(self):
        gpg = shutil.which("gpg")
        if not gpg or subprocess.run([gpg, "--version"], capture_output=True).returncode:
            self.skipTest("working GnuPG required")
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            home = root / "source"
            home.mkdir(mode=0o700)
            target = root / "imported"
            target.mkdir(mode=0o700)
            base = [gpg, "--batch", "--homedir", home]
            subprocess.run([*base, "--pinentry-mode", "loopback", "--passphrase", "",
                            "--quick-generate-key", "Disposable <test@example.invalid>", "ed25519",
                            "sign", "1d"], capture_output=True, check=True)
            listing = subprocess.check_output([*base, "--with-colons", "--list-secret-keys"]).decode()
            fingerprint = next(line.split(":")[9] for line in listing.splitlines() if line.startswith("fpr:"))
            packet = keys.gpg_secret(home, fingerprint)
            subprocess.run([gpg, "--batch", "--homedir", target, "--import"], input=packet,
                           capture_output=True, check=True)
            check = subprocess.check_output([gpg, "--homedir", target, "--with-colons", "--list-secret-keys"])
            self.assertIn(fingerprint.encode(), check)
