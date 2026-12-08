"""Private key transfer to an explicitly selected RSA recipient (OpenSSL 3 CMS)."""
import argparse
import csv
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile


def executable(name):
    found = shutil.which(name)
    if found:
        return found
    if os.name == "nt" and name == "openssl":
        bundled = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/mingw64/bin/openssl.exe"
        if bundled.is_file():
            return str(bundled)
    raise FileNotFoundError(f"{name} missing from PATH")


def publish(path, data, private=False):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as file:
        tmp = Path(file.name)
        try:
            file.close()
            if private and os.name == "nt":
                owner = subprocess.check_output(["whoami.exe", "/user", "/fo", "csv", "/nh"])
                sid = next(csv.reader([owner.decode("ascii", errors="replace").strip()]))[-1]
                if not re.fullmatch(r"S-1-(?:\d+-)+\d+", sid):
                    raise ValueError("Cannot identify Windows file owner")
                subprocess.run(["icacls.exe", str(tmp), "/inheritance:r", "/grant:r", f"*{sid}:F"],
                               check=True, stdout=subprocess.DEVNULL)
                verify = (
                    "$ErrorActionPreference='Stop'; $a=Get-Acl -LiteralPath $env:FRON_ACL_PATH; "
                    "$sid=[Security.Principal.WindowsIdentity]::GetCurrent().User; "
                    "$r=@($a.GetAccessRules($true,$true,[Security.Principal.SecurityIdentifier])); "
                    "if (-not $a.AreAccessRulesProtected -or $a.GetOwner($sid.GetType()) -ne $sid "
                    "-or $r.Count -ne 1 -or $r[0].IdentityReference -ne $sid "
                    "-or $r[0].AccessControlType -ne 'Allow') {exit 3}"
                )
                check = subprocess.run([shutil.which("pwsh") or "powershell.exe", "-NoProfile", "-NonInteractive",
                                        "-Command", verify], env={**os.environ, "FRON_ACL_PATH":str(tmp)},
                                       capture_output=True)
                if check.returncode:
                    raise ValueError("Private Windows ACL could not be verified")
            tmp.write_bytes(data)
            if os.name == "nt":
                tmp.rename(path)
            else:
                os.link(tmp, path)
        finally:
            file.close()
            tmp.unlink(missing_ok=True)


def gpg_secret(home, fingerprint):
    if not re.fullmatch(r"(?:[a-fA-F0-9]{40}|[a-fA-F0-9]{64})", fingerprint):
        raise ValueError("A full OpenPGP fingerprint is required")
    if not home.is_dir():
        raise ValueError("GnuPG home directory is missing")
    result = subprocess.run([executable("gpg"), "--homedir", str(home), "--export-secret-keys",
                             fingerprint], stdout=subprocess.PIPE, check=True)
    if not result.stdout:
        raise ValueError("No secret key was exported")
    return result.stdout


def transfer(args):
    if os.path.lexists(args.output):
        raise FileExistsError(args.output)
    openssl = executable("openssl")
    if args.action == "restore":
        cmd = [openssl, "cms", "-decrypt", "-binary", "-inform", "DER", "-in", str(args.source),
               "-recip", str(args.certificate), "-inkey", str(args.identity)]
        result = subprocess.run(cmd, stdout=subprocess.PIPE, check=True)
    else:
        secret = gpg_secret(args.home, args.fingerprint) if args.action == "seal-gpg" else args.source.read_bytes()
        if not secret:
            raise ValueError("Empty key input")
        cmd = [openssl, "cms", "-encrypt", "-binary", "-aes-256-gcm", "-outform", "DER",
               "-recip", str(args.certificate), "-keyopt", "rsa_padding_mode:oaep",
               "-keyopt", "rsa_oaep_md:sha256"]
        result = subprocess.run(cmd, input=secret, stdout=subprocess.PIPE, check=True)
    publish(args.output, result.stdout, private=args.action == "restore")


def main():
    parser = argparse.ArgumentParser(description="Перенос ключа в CMS-контейнере для выбранного получателя")
    commands = parser.add_subparsers(dest="action", required=True)
    for name in ("seal", "seal-gpg", "restore"):
        cmd = commands.add_parser(name)
        if name == "seal-gpg":
            cmd.add_argument("--home", type=Path, required=True)
            cmd.add_argument("--fingerprint", required=True)
        else:
            cmd.add_argument("source", type=Path)
        cmd.add_argument("--certificate", type=Path, required=True)
        if name == "restore":
            cmd.add_argument("--identity", type=Path, required=True)
        cmd.add_argument("--output", type=Path, required=True)
    try:
        transfer(parser.parse_args())
    except (OSError, ValueError, subprocess.SubprocessError) as err:
        parser.exit(1, f"Ошибка переноса: {err}\n")


if __name__ == "__main__":
    main()
