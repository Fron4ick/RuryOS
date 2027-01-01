#!/usr/bin/env python3
"""Durable, resumable progress journal for installer stages.

This module stores progress only. It never touches disks, packages or
credentials; a future backend calls it before and after each stage.
"""
import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path

STATUSES = ("PENDING", "RUNNING", "DONE", "FAILED", "SKIPPED", "ROLLED_BACK")
FINISHED = {"DONE", "SKIPPED", "ROLLED_BACK"}
SECRET = re.compile(r"pass|secret|key|token|passphrase|credential|luks", re.IGNORECASE)


def redact(value):
    """Strip secret-like values so no credential is written to the journal."""
    if isinstance(value, dict):
        return {key: ("[скрыто]" if SECRET.search(str(key)) else redact(item))
                for key, item in value.items()}
    if isinstance(value, list):
        return [redact(item) for item in value]
    return value


def order(stages):
    """Validate stage definitions and return a stable dependency order."""
    if not isinstance(stages, dict) or not stages:
        raise ValueError("Опишите хотя бы один этап")
    for name, stage in stages.items():
        if not isinstance(name, str) or not name:
            raise ValueError("Некорректное имя этапа")
        depends = stage.get("depends", [])
        if not isinstance(depends, list) or any(dep not in stages for dep in depends):
            raise ValueError(f"Этап {name}: неизвестная зависимость")
    resolved, result = set(), []

    def visit(name, active):
        if name in active:
            raise ValueError(f"Цикл зависимостей у {name}")
        if name in resolved:
            return
        active.add(name)
        for dep in stages[name].get("depends", []):
            visit(dep, active)
        active.remove(name)
        resolved.add(name)
        result.append(name)

    for name in stages:
        visit(name, set())
    return result


def _now():
    return datetime.now(timezone.utc).isoformat()


class Journal:
    def __init__(self, path, data):
        self.path = Path(path)
        self.data = data

    @classmethod
    def create(cls, path, stages, dry_run=False, *, preview_digest=None):
        ordered = order(stages)
        data = {"schema_version": 1, "dry_run": bool(dry_run), "created_utc": _now(), "updated_utc": _now(),
                "order": ordered, "stages": {name: {"description": stages[name].get("description", ""),
                                                    "depends": list(stages[name].get("depends", [])),
                                                    "status": "PENDING", "attempts": 0, "updated_utc": _now(),
                                                    "detail": {}} for name in ordered}}
        journal = cls(path, data)
        if preview_digest is not None:
            data["preview_sha256"] = preview_digest
        journal.save(create=True)
        return journal

    @classmethod
    def load(cls, path):
        data = json.loads(Path(path).read_text(encoding="utf-8-sig"))
        if data.get("schema_version") != 1 or not isinstance(data.get("stages"), dict):
            raise ValueError("Неизвестный формат журнала")
        if sorted(data.get("order", [])) != sorted(data["stages"]):
            raise ValueError("Порядок этапов журнала рассогласован")
        return cls(Path(path), data)

    def save(self, create=False):
        self.data["updated_utc"] = _now()
        with tempfile.NamedTemporaryFile(dir=self.path.parent, delete=False, suffix=".tmp") as handle:
            temporary = Path(handle.name)
        try:
            temporary.write_text(json.dumps(self.data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
            if not create:
                os.replace(temporary, self.path)
            elif os.name == "nt":
                temporary.rename(self.path)
            else:
                os.link(temporary, self.path)
        finally:
            temporary.unlink(missing_ok=True)

    def set(self, name, status, detail=None):
        if name not in self.data["stages"]:
            raise ValueError(f"Неизвестный этап {name}")
        if status not in STATUSES:
            raise ValueError(f"Неизвестный статус {status}")
        stage = self.data["stages"][name]
        if status in {"RUNNING", "DONE"}:
            if not all(self.data["stages"][dep]["status"] == "DONE" for dep in stage["depends"]):
                raise ValueError(f"Зависимости этапа {name} ещё не завершены")
        if status == "RUNNING":
            stage["attempts"] += 1
        stage["status"] = status
        stage["detail"] = redact(detail or {})
        stage["updated_utc"] = _now()
        self.save()

    def rerun(self, name):
        """Reset a stage and everything that depends on it back to PENDING."""
        if name not in self.data["stages"]:
            raise ValueError(f"Неизвестный этап {name}")
        pending = {name}
        while True:
            extra = {other for other, stage in self.data["stages"].items()
                     if any(dep in pending for dep in stage["depends"])}
            if extra <= pending:
                break
            pending |= extra
        for target in pending:
            self.data["stages"][target]["status"] = "PENDING"
            self.data["stages"][target]["updated_utc"] = _now()
        self.save()
        return sorted(pending, key=self.data["order"].index)

    def next_stages(self):
        result = []
        for name in self.data["order"]:
            stage = self.data["stages"][name]
            if stage["status"] == "PENDING" and all(self.data["stages"][dep]["status"] == "DONE"
                                                    for dep in stage["depends"]):
                result.append(name)
        return result

    def report(self):
        lines = [f"Этапов: {len(self.data['order'])}"]
        for name in self.data["order"]:
            stage = self.data["stages"][name]
            lines.append(f"{name}  {stage['status']:11} попыток {stage['attempts']}  {stage['description']}")
        lines.append("Готовы к запуску: " + (", ".join(self.next_stages()) or "нет"))
        lines.append("Незавершённые: " + (", ".join(n for n in self.data["order"]
                                                   if self.data["stages"][n]["status"] not in FINISHED) or "нет"))
        return "\n".join(lines)


def verify_packages(journal, packages):
    if not journal.data.get("preview_sha256") or journal.data.get("dry_run") is not True:
        raise ValueError("Требуется журнал предпросмотра установки")
    journal.rerun("signatures")
    journal.set("signatures", "RUNNING")
    verified = {}
    try:
        if not packages:
            raise ValueError("Список пакетов пуст")
        with tempfile.TemporaryDirectory() as work:
            staged = Path(work) / "package"
            signature = Path(work) / "package.sig"
            for package in packages:
                if package.name in verified or not package.is_file():
                    raise ValueError("Повторяющееся имя пакета или отсутствующий файл")
                source_sig = package.with_name(package.name + ".sig")
                if not source_sig.is_file():
                    raise ValueError(f"Отсутствует подпись для {package.name}")
                shutil.copyfile(package, staged)
                shutil.copyfile(source_sig, signature)
                subprocess.run(["/usr/bin/pacman-key", "--verify", str(signature), str(staged)],
                               check=True, timeout=120, stdin=subprocess.DEVNULL)
                with staged.open("rb") as stream:
                    digest = hashlib.file_digest(stream, "sha256").hexdigest()
                with signature.open("rb") as stream:
                    verified[package.name] = {"name": package.name, "sha256": digest,
                                              "signature_sha256": hashlib.file_digest(stream, "sha256").hexdigest()}
    except (OSError, ValueError, subprocess.SubprocessError):
        journal.set("signatures", "FAILED")
        raise
    journal.set("signatures", "DONE", {"packages": list(verified.values())})


def main(argv=None):
    parser = argparse.ArgumentParser(description="Журнал прогресса этапов установщика (без выполнения операций)")
    commands = parser.add_subparsers(dest="action", required=True)
    init = commands.add_parser("init")
    init.add_argument("journal", type=Path)
    init.add_argument("stages", type=Path, help="JSON с описанием этапов: имя -> depends и description")
    init.add_argument("--dry-run", action="store_true")
    for action in ("plan", "next", "report"):
        commands.add_parser(action).add_argument("journal", type=Path)
    mark = commands.add_parser("set")
    mark.add_argument("journal", type=Path)
    mark.add_argument("stage")
    mark.add_argument("status", choices=STATUSES)
    verify = commands.add_parser("verify-packages")
    verify.add_argument("journal", type=Path)
    verify.add_argument("packages", type=Path, nargs="+")
    for action in ("rerun", "rollback"):
        command = commands.add_parser(action)
        command.add_argument("journal", type=Path)
        command.add_argument("stage")
    args = parser.parse_args(argv)
    try:
        if args.action == "init":
            if os.path.lexists(args.journal):
                parser.exit(1, f"Журнал уже существует: {args.journal}\n")
            stages = json.loads(args.stages.read_text(encoding="utf-8-sig"))
            journal = Journal.create(args.journal, stages, dry_run=args.dry_run)
        else:
            journal = Journal.load(args.journal)
        if args.action in ("init", "plan"):
            print("\n".join(f"{name}  {'  '.join(journal.data['stages'][name]['depends']) or '—'}"
                            f"  {journal.data['stages'][name]['description']}" for name in journal.data["order"]))
        elif args.action == "set":
            if journal.data.get("preview_sha256") and args.stage == "signatures" and args.status == "DONE":
                raise ValueError("Используйте verify-packages для проверки подписей")
            journal.set(args.stage, args.status)
            print(f"{args.stage} -> {args.status}")
        elif args.action == "verify-packages":
            verify_packages(journal, args.packages)
            print(f"Проверено пакетов: {len(args.packages)}")
        elif args.action == "rerun":
            print("Сброшены в PENDING: " + ", ".join(journal.rerun(args.stage)))
        elif args.action == "rollback":
            journal.set(args.stage, "ROLLED_BACK")
            print(f"{args.stage} -> ROLLED_BACK")
        elif args.action == "next":
            print("\n".join(journal.next_stages()) or "Нет готовых этапов")
        elif args.action == "report":
            print(journal.report())
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError) as err:
        parser.exit(1, f"Ошибка журнала: {err}\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
