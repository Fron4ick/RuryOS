"""Export one explicitly selected, stopped WSL distribution. Never unregisters it."""
import argparse
import hashlib
import os
import re
from pathlib import Path
import subprocess
import tarfile
import tempfile
import time


def check_digest(path, expected, clock=time.monotonic):
    """Read only. Check latency after each completed OS read, including EOF."""
    if not re.fullmatch("[a-fA-F0-9]{64}", expected):
        raise ValueError("Нужна полная контрольная сумма SHA-256")
    digest = hashlib.sha256()
    total = 0
    with path.open("rb", buffering=0) as source:
        while True:
            start = clock()
            block = source.read(4 * 1024 * 1024)
            duration = clock() - start
            total += len(block)
            if duration > 10:
                raise TimeoutError(f"Медленное чтение ({duration:.2f} с), прочитано {total} байт. SHA-256 не проверен")
            if not block:
                break
            digest.update(block)
    if digest.hexdigest() != expected.lower():
        raise ValueError("SHA-256 не совпадает")
    return total


def distributions(running=False):
    cmd = ["wsl.exe", "--list", "--quiet"]
    if running:
        cmd.append("--running")
    data = subprocess.run(cmd, check=True, capture_output=True, timeout=30).stdout
    encoding = "utf-16" if data.startswith((b"\xff\xfe", b"\xfe\xff")) else (
        "utf-16-le" if b"\0" in data else "utf-8-sig")
    return [line.strip() for line in data.decode(encoding).splitlines() if line.strip()]


def verify(path):
    count = 0
    size = 0
    with tarfile.open(path, "r|") as archive:
        for member in archive:
            count += 1
            if member.isfile():
                with archive.extractfile(member) as reader:
                    while chunk := reader.read(1024 * 1024):
                        size += len(chunk)
    if not count or not size:
        raise ValueError("Empty WSL filesystem archive")
    return count, size


def export(name, output):
    if os.path.lexists(output):
        raise FileExistsError(output)
    if name not in distributions() or name in distributions(running=True):
        raise ValueError("Select an installed, stopped distribution")
    with tempfile.TemporaryDirectory(dir=output.parent) as tmp:
        staged = Path(tmp) / "rootfs.tar"
        subprocess.run(["wsl.exe", "--export", name, str(staged)], check=True)
        result = verify(staged)
        if os.name == "nt":
            staged.rename(output)
        else:
            os.link(staged, output)
        return result


def restore(name, destination, archive):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,63}", name):
        raise ValueError("Используйте новое имя из латинских букв, цифр, точки, дефиса и подчёркивания")
    if name.casefold() in {entry.casefold() for entry in distributions()}:
        raise ValueError("Имя WSL уже зарегистрировано")
    if os.path.lexists(destination):
        raise FileExistsError(destination)
    result = verify(archive)
    destination.mkdir()
    try:
        subprocess.run(["wsl.exe", "--import", name, str(destination.resolve()), str(archive.resolve()),
                        "--version", "2"], check=True)
    except (OSError, subprocess.SubprocessError) as exc:
        raise ValueError(f"Импорт прерван. Проверьте wsl.exe --list и каталог {destination} перед повтором") from exc
    if name.casefold() not in {entry.casefold() for entry in distributions()}:
        raise ValueError("После импорта регистрация WSL не подтверждена")
    return result


def main():
    parser = argparse.ArgumentParser(description="Список WSL, экспорт остановленного дистрибутива и проверка TAR")
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("list")
    create = commands.add_parser("export")
    create.add_argument("name")
    create.add_argument("archive", type=Path)
    commands.add_parser("verify").add_argument("archive", type=Path)
    digest = commands.add_parser("digest", help="Сверить SHA-256, остановиться после чтения дольше 10 с")
    digest.add_argument("archive", type=Path)
    digest.add_argument("sha256")
    recover = commands.add_parser("restore")
    recover.add_argument("name")
    recover.add_argument("directory", type=Path)
    recover.add_argument("archive", type=Path)
    args = parser.parse_args()
    try:
        if args.action == "list":
            print("\n".join(distributions()))
            return
        if args.action == "digest":
            print(f"SHA-256 совпадает, байт: {check_digest(args.archive, args.sha256)}")
            return
        if args.action == "restore":
            count, size = restore(args.name, args.directory, args.archive)
            print(f"Дистрибутив {args.name} зарегистрирован в WSL 2")
        elif args.action == "export":
            count, size = export(args.name, args.archive)
        else:
            count, size = verify(args.archive)
        print(f"Прочитано записей: {count}; байт в обычных файлах: {size}")
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError) as exc:
        parser.exit(1, f"Ошибка WSL: {exc}\n")


if __name__ == "__main__":
    main()
