"""Build a portable archive from a successful package-signature check."""
import argparse
import hashlib
import os
from pathlib import Path
import re
import tempfile
import zipfile

from install_journal import Journal


def file_hash(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def build(journal, cache, output):
    stage = journal.data["stages"]["signatures"]
    entries = stage["detail"].get("packages")
    if not journal.data.get("preview_sha256") or stage["status"] != "DONE" or not entries:
        raise ValueError("Сначала выполните verify-packages для всего набора")
    if os.path.lexists(output):
        raise FileExistsError(output)
    names = set()
    with tempfile.TemporaryDirectory(dir=output.parent) as work:
        staged = Path(work) / "kit.zip"
        with zipfile.ZipFile(staged, "x") as archive:
            for entry in entries:
                name = entry["name"]
                if not re.fullmatch(r"[a-zA-Z0-9@_+.-]+\.pkg\.tar(?:\.[a-z0-9]+)?", name) or name.casefold() in names:
                    raise ValueError("Недопустимое или повторяющееся имя пакета")
                names.add(name.casefold())
                for filename, key in ((name, "sha256"), (name + ".sig", "signature_sha256")):
                    expected = entry.get(key)
                    if not expected:
                        raise ValueError("Повторите verify-packages для записи хешей пакетов и подписей")
                    source = cache / filename
                    if source.is_symlink() or not source.is_file():
                        raise ValueError(f"Файл отсутствует или является ссылкой: {filename}")
                    digest = hashlib.sha256()
                    with source.open("rb") as reader, archive.open("packages/" + filename, "w", force_zip64=True) as writer:
                        while block := reader.read(1024 * 1024):
                            digest.update(block)
                            writer.write(block)
                    if digest.hexdigest() != expected:
                        raise ValueError(f"После проверки изменён файл {filename}")
            for doc in ("INSTALL-PLAN.md", "INSTALL-JOURNAL.md"):
                archive.write(Path(__file__).with_name(doc), "docs/" + doc)
        digest = file_hash(staged)
        if os.name == "nt":
            staged.rename(output)
        else:
            os.link(staged, output)
        return digest


def main():
    parser = argparse.ArgumentParser(description="Сборка и сверка офлайн-комплекта")
    commands = parser.add_subparsers(dest="action", required=True)
    create = commands.add_parser("build")
    for arg in ("journal", "cache", "archive"):
        create.add_argument(arg, type=Path)
    verify = commands.add_parser("verify")
    verify.add_argument("archive", type=Path)
    verify.add_argument("sha256")
    args = parser.parse_args()
    try:
        if args.action == "build":
            print(build(Journal.load(args.journal), args.cache, args.archive))
        elif file_hash(args.archive) != args.sha256.lower():
            raise ValueError("SHA-256 комплекта не совпадает")
        else:
            print("SHA-256 комплекта совпадает")
    except (OSError, ValueError, KeyError, TypeError, zipfile.LargeZipFile) as exc:
        parser.exit(1, f"Ошибка комплекта: {exc}\n")


if __name__ == "__main__":
    main()
