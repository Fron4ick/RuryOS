"""Offline development registry for Fron Linux Workstation (Python 3.11+)."""
import argparse
import hashlib
import html
import json
import os
import platform
import re
import shutil
import sys
import tomllib
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
VERIFIED = {"VERIFIED", "ACCEPTED"}
STATUSES = set("BACKLOG READY IN_PROGRESS BLOCKED IMPLEMENTED TESTING VERIFIED HARDWARE_PENDING NEEDS_REWORK ACCEPTED DEFERRED".split())
DIMENSIONS = {
    "implementation": "Реализация", "testing": "Тестирование",
    "documentation": "Документация", "hardware": "Аппаратная совместимость",
    "release": "Подготовка релиза",
}


def source_map(lines):
    """Classify source lines, retaining whole fenced examples as one item."""
    section = None
    fence = None
    result = {}
    for number, line in enumerate(lines, 1):
        if line.startswith("```"):
            if fence is None:
                fence = number
            else:
                result[fence, number] = section
                fence = None
            continue
        if fence is not None:
            continue
        heading = re.match(r"^#{1,2} (\d+(?:\.\d+)?)\. ", line)
        if heading:
            section = heading[1]
            continue
        if section is None or not line.strip() or line == "---":
            continue
        following = lines[number] if number < len(lines) else ""
        if any(re.fullmatch(r"\|[-:| ]+\|", s) for s in (line, following)):
            continue
        result[number, number] = section
    if fence is not None:
        raise ValueError("Незакрытый блок кода в ТЗ")
    return result


class Registry:
    def __init__(self, root):
        self.root = root
        folder = root / "development"
        with (folder / "tasks.toml").open("rb") as f:
            plan = tomllib.load(f)
        with (folder / "requirements.toml").open("rb") as f:
            source = tomllib.load(f)
        if plan["schema"] != 1 or source["schema"] != 1:
            raise ValueError("Неизвестная версия реестра")
        self.tasks = plan["tasks"]
        self.milestones = plan["milestones"]
        self.requirements = source["requirements"]
        spec = (root / "SPECIFICATION.md").read_text(encoding="utf-8").rstrip()
        self.lines = spec.splitlines()
        if hashlib.sha256(spec.encode()).hexdigest() != source["sha256"]:
            raise ValueError("Текст ТЗ изменился. Сверьте матрицу с новой редакцией.")
        self.validate()

    def validate(self):
        expected = source_map(self.lines)
        covered = set()
        ids = set()
        if set(self.requirements) != set(self.tasks):
            raise ValueError("Состав задач в двух реестрах различается")
        for key, task in self.tasks.items():
            if not re.fullmatch(r"M\d{2}-T\d{2,}", key) or key[:3] not in self.milestones:
                raise ValueError(f"{key}: неизвестный этап или формат ID")
            if task["status"] not in STATUSES or task["dimension"] not in DIMENSIONS:
                raise ValueError(f"{key}: неизвестный статус или показатель")
            if type(task["weight"]) is not int or task["weight"] < 1:
                raise ValueError(f"{key}: вес должен быть целым положительным числом")
            if task["status"] in VERIFIED and not task.get("evidence"):
                raise ValueError(f"{key}: требуется отчёт проверки")
            if task["status"] in {"BLOCKED", "HARDWARE_PENDING"} and not task.get("blocker"):
                raise ValueError(f"{key}: укажите причину блокировки")
            for path in task.get("files", []) + task.get("evidence", []):
                p = (self.root / path).resolve()
                if not p.is_relative_to(self.root) or not p.is_file():
                    raise ValueError(f"{key}: недоступен файл {path}")
            if not self.requirements[key]:
                raise ValueError(f"{key}: отсутствуют требования")
            for rid, span in self.requirements[key].items():
                loc = tuple(span)
                if rid in ids or not re.fullmatch(r"R\d+(?:-\d+)?-\d{3,}", rid):
                    raise ValueError(f"Некорректный или повторный ID {rid}")
                if loc in covered or expected.get(loc) != task["section"]:
                    raise ValueError(f"{rid}: неверная или повторная привязка к ТЗ")
                covered.add(loc)
                ids.add(rid)
        if covered != set(expected):
            missing = min(set(expected) - covered)
            raise ValueError(f"Пропущен пункт ТЗ в строке {missing[0]}")

        visited = set()
        active = set()

        def walk(key):
            if key in active:
                raise ValueError(f"Цикл зависимостей у {key}")
            if key in visited:
                return
            active.add(key)
            for dep in self.tasks[key]["depends"]:
                if dep not in self.tasks:
                    raise ValueError(f"{key}: отсутствует зависимость {dep}")
                walk(dep)
            active.remove(key)
            visited.add(key)

        for key in self.tasks:
            walk(key)

        validate_diary(self.root)

    def upcoming(self):
        return [key for key, t in self.tasks.items()
                if t["status"] in {"READY", "IN_PROGRESS", "NEEDS_REWORK"}
                and all(self.tasks[d]["status"] in VERIFIED for d in t["depends"])]

    def rows(self):
        for key, entries in self.requirements.items():
            for rid, (start, end) in entries.items():
                yield rid, key, start, end, "\n".join(self.lines[start-1:end])

    def matrix(self):
        for rid, key, start, end, body in self.rows():
            yield {"id": rid, "task": key, "section": self.tasks[key]["section"],
                   "start": start, "end": end, "text": body}

    def summary(self):
        counts = Counter(t["status"] for t in self.tasks.values())
        return "\n".join([f"{len(self.milestones)} этапов, задач: {len(self.tasks)}",
                          *(f"{k}: {v}" for k, v in sorted(counts.items()))])

    @staticmethod
    def accepted_weight(tasks):
        tasks = list(tasks)
        total = sum(t["weight"] for t in tasks)
        passed = sum(t["weight"] for t in tasks if t["status"] == "ACCEPTED")
        return f"{passed}/{total} ({passed / total:.1%})" if total else "нет задач"

    def milestone_progress(self):
        for key, title in self.milestones.items():
            tasks = [t for ident, t in self.tasks.items() if ident.split("-")[0] == key]
            accepted = sum(t["status"] == "ACCEPTED" for t in tasks)
            yield key, title, f"{accepted} / {len(tasks)}", self.accepted_weight(tasks)

    def progress(self):
        result = ["Принятый вес проекта: " + self.accepted_weight(self.tasks.values())]
        for dim, name in DIMENSIONS.items():
            result.append(name + ": " + self.accepted_weight(t for t in self.tasks.values() if t["dimension"] == dim))
        total = sum(map(len, self.requirements.values()))
        accepted = sum(len(self.requirements[k]) for k, t in self.tasks.items() if t["status"] == "ACCEPTED")
        result.append(f"Пункты ТЗ в принятых задачах: {accepted}/{total} ({accepted / total:.1%})")
        return "\n".join(result)


def show_tasks(reg, keys):
    return "\n".join(f"{k}  {reg.tasks[k]['status']:16} {reg.tasks[k]['title']}" for k in keys)


ISSUE_STATUSES = {"BLOCKED", "HARDWARE_PENDING", "NEEDS_REWORK"}
SESSION_NAME = re.compile(r"^(\d{4})(\d{2})(\d{2})-(\d{2})(\d{2})-EKT-(\d{2,3})-([a-z0-9][a-z0-9-]*)\.md$")
MARKDOWN_LINK = re.compile(r"\[([^\]]+)\]\(([^)\s]+)\)")


def validate_diary(root):
    """Check the session log, changelog headings and latest-session references."""
    folder = root / "development/sessions"
    files = sorted(folder.glob("*.md"))
    if not files:
        raise ValueError("Журнал сессий пуст")
    for expected, path in enumerate(files, 1):
        match = SESSION_NAME.fullmatch(path.name)
        if not match:
            raise ValueError(f"Протокол {path.name}: имя должно иметь вид YYYYMMDD-HHMM-EKT-NN-slug.md")
        serial = int(match.group(6))
        if serial != expected:
            raise ValueError(f"Протокол {path.name}: ожидается номер {expected:02d}")
        text = path.read_text(encoding="utf-8")
        first = text.splitlines()[0] if text.strip() else ""
        if not first.startswith("# "):
            raise ValueError(f"Протокол {path.name}: требуется заголовок первого уровня")
        if serial >= 27 and not re.search(r"^## ", text, re.M):
            raise ValueError(f"Протокол {path.name}: требуется раздел ##")
        for link in MARKDOWN_LINK.finditer(text):
            target = link.group(2)
            if target.startswith(("http://", "https://", "#")):
                continue
            resolved = (path.parent / target).resolve()
            try:
                resolved.relative_to(root.resolve())
            except ValueError:
                raise ValueError(f"Протокол {path.name}: ссылка вне репозитория {target}") from None
            if not resolved.is_file():
                raise ValueError(f"Протокол {path.name}: ссылка не найдена {target}")

    lines = (root / "CHANGELOG.md").read_text(encoding="utf-8").splitlines()
    headings = []
    for number, line in enumerate(lines, 1):
        if line.startswith("## "):
            headings.append(line)
            if not re.match(r"^## \d{4}-\d{2}-\d{2} · .+", line):
                raise ValueError(f"CHANGELOG.md:{number}: заголовок должен начинаться с даты")
        elif line.strip() and not headings and not (number == 1 and line.startswith("# ")):
            raise ValueError(f"CHANGELOG.md:{number}: запись должна начинаться с заголовка ##")
    if not headings:
        raise ValueError("CHANGELOG.md: нет разделов ##")

    latest = files[-1]
    match = SESSION_NAME.fullmatch(latest.name)
    serial = int(match.group(6))
    date = f"{match.group(1)}-{match.group(2)}-{match.group(3)}"
    if f"сессия {serial}" not in headings[0].lower():
        raise ValueError(f"CHANGELOG.md: первый заголовок не описывает сессию {serial}")
    if not headings[0].startswith(f"## {date} · "):
        raise ValueError(f"CHANGELOG.md: первый заголовок не соответствует дате {date}")
    latest_path = latest.relative_to(root).as_posix()
    for name in ("CHANGELOG.md", "PROJECT_STATE.md", "HANDOFF.md"):
        if latest_path not in (root / name).read_text(encoding="utf-8"):
            raise ValueError(f"{name}: нет ссылки на последний протокол {latest_path}")


def resolve_link(target, base, root, development):
    if target.startswith(("http://", "https://", "#")):
        return target
    if "://" in target:
        return None
    resolved = (base / target).resolve()
    try:
        resolved.relative_to(root.resolve())
    except ValueError:
        return None
    if not resolved.is_file():
        return None
    return Path(os.path.relpath(resolved, development)).as_posix()


def render_inline(text, base, root, development):
    esc = html.escape
    result = []
    position = 0
    for match in MARKDOWN_LINK.finditer(text):
        result.append(esc(text[position:match.start()]))
        href = resolve_link(match.group(2), base, root, development)
        if href is None:
            result.append(esc(match.group(0)))
        else:
            result.append(f'<a href="{esc(href)}">{esc(match.group(1))}</a>')
        position = match.end()
    result.append(esc(text[position:]))
    return "".join(result)


def render_note(body, base, root, development):
    """Render the small Markdown subset used by session protocols."""
    esc = html.escape
    lines = body.splitlines()
    blocks = []
    index = 0
    while index < len(lines):
        line = lines[index]
        if not line.strip():
            index += 1
            continue
        if line.startswith(("```", "~~~")):
            fence = line[:3]
            index += 1
            code = []
            while index < len(lines) and not lines[index].startswith(fence):
                code.append(lines[index])
                index += 1
            if index < len(lines):
                index += 1
            blocks.append(f"<pre>{esc(chr(10).join(code))}</pre>")
            continue
        if line.startswith("## "):
            blocks.append(f"<h3>{render_inline(line[3:].strip(), base, root, development)}</h3>")
            index += 1
            continue
        paragraph = [line]
        index += 1
        while index < len(lines) and lines[index].strip() and not lines[index].startswith(("```", "~~~", "## ")):
            paragraph.append(lines[index])
            index += 1
        blocks.append(f"<p>{render_inline(chr(10).join(paragraph), base, root, development)}</p>")
    return "".join(blocks)


def changelog_entries(root):
    """Version-history headings from CHANGELOG.md, in the order they are written."""
    entries = []
    for line in (root / "CHANGELOG.md").read_text(encoding="utf-8").splitlines():
        heading = re.match(r"^## (.+?)\s*$", line)
        if heading:
            entries.append(heading[1])
    return entries


def known_issues(tasks):
    """Open limitations derived from task statuses and recorded blockers."""
    return [(key, task["title"], task["status"], task.get("blocker", ""))
            for key, task in tasks.items() if task["status"] in ISSUE_STATUSES or task.get("blocker")]


def automatic_tests(task):
    """Test files declared for a task, from its implementation file list."""
    return [path for path in task.get("files", [])
            if "tests" in Path(path).parts or Path(path).name.startswith("test_")]


def link_paths(paths):
    """Render registry-relative paths as links into the repository from development/."""
    return ", ".join(f'<a href="../{html.escape(path)}">{html.escape(path)}</a>' for path in paths) if paths else ""


def report(reg):
    esc = html.escape

    def dependencies(key):
        task = reg.tasks[key]
        label = f"{esc(key)} · {esc(task['title'])}"
        if not task["depends"]:
            return f"<li>{label}</li>"
        children = "".join(dependencies(dep) for dep in task["depends"])
        return f"<li><details><summary>{label}</summary><ul>{children}</ul></details></li>"

    def links(folder):
        paths = sorted((reg.root / "development" / folder).glob("*.md"))
        return "".join(f'<li><a href="{esc(folder)}/{esc(p.name)}">{esc(p.stem)}</a></li>' for p in paths)

    sessions = []
    vm_result = ""
    development = reg.root / "development"
    for path in sorted((development / "sessions").glob("*.md"), reverse=True):
        content = path.read_text(encoding="utf-8").strip().split("\n\n", 1)
        title = content[0].lstrip("# ").strip()
        body = content[1] if len(content) > 1 else ""
        # Show only an explicitly dated observation from the most recent VM protocol.
        if not vm_result:
            excerpt = re.search(r"^## Проверено в VirtualBox\n\n([^\n]+)", body, re.M)
            if excerpt:
                vm_result = (f'<article class="vm"><h2>Проверено в VirtualBox</h2>'
                             f'<p>{esc(excerpt[1])}</p>'
                             f'<a href="sessions/{esc(path.name)}">{esc(title)}</a></article>')
        paragraphs = render_note(body, path.parent, reg.root, development)
        sessions.append(f'<details><summary>{esc(title)}</summary>{paragraphs}'
                        f'<a href="sessions/{esc(path.name)}">Открыть протокол</a></details>')

    def table(headers, rows, raw_columns=frozenset()):
        head = "".join(f"<th>{esc(h)}</th>" for h in headers)
        body = ""
        for row in rows:
            body += "<tr>"
            for index, cell in enumerate(row):
                body += f"<td>{cell if index in raw_columns else esc(str(cell))}</td>"
            body += "</tr>"
        return f"<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>"

    board = []
    for status in sorted({t["status"] for t in reg.tasks.values()}):
        cards = "".join(f"<li>{esc(k)} · {esc(t['title'])}</li>" for k,t in reg.tasks.items() if t["status"] == status)
        board.append(f"<details open><summary>{esc(status)} · {sum(t['status'] == status for t in reg.tasks.values())}</summary><ul>{cards}</ul></details>")
    counts = Counter(t["status"] for t in reg.tasks.values())
    status_labels = {
        "ACCEPTED": "Принято", "VERIFIED": "Проверено, ждёт приёмки",
        "IN_PROGRESS": "В работе", "HARDWARE_PENDING": "Ждёт оборудования",
        "BACKLOG": "В плане", "READY": "Готово к работе", "BLOCKED": "Заблокировано",
        "IMPLEMENTED": "Реализовано", "TESTING": "Тестируется", "NEEDS_REWORK": "На доработке",
        "DEFERRED": "Отложено",
    }
    status_cards = "".join(
        f'<a href="#tasks"><strong>{counts[k]}</strong>{esc(label)}</a>'
        for k, label in status_labels.items() if counts[k])
    parts = {
        "VMRESULT": vm_result, "STATUSCARDS": status_cards,
        "PROGRESS": esc(reg.progress()), "NEXT": esc(show_tasks(reg, reg.upcoming())),
        "BOARD": "".join(board), "SESSIONS": "".join(sessions), "SESSIONCOUNT": str(len(sessions)),
        "TASKCOUNT": str(len(reg.tasks)), "STAGECOUNT": str(len(reg.milestones)), "DECISIONS": links("decisions"),
        "GRAPH": "".join(dependencies(k) for k,t in reg.tasks.items() if t["depends"]),
        "TESTS": links("test-reports"), "RESEARCH": links("research"),
        "ROADMAP": table(["Этап", "Название", "Принято / задач", "Принятый вес"], reg.milestone_progress()),
        "TASKS": table(["Задача", "Название", "Статус", "Зависит от", "Блокировка"],
                       ((k,t["title"],t["status"],", ".join(t["depends"]),t.get("blocker","")) for k,t in reg.tasks.items())),
        "MATRIX": table(["ID", "Раздел", "Задача", "Строка", "Пункт ТЗ", "Компонент", "Файлы", "Тесты",
                         "Ручная проверка", "Статус", "Ограничение"],
                        ((rid, reg.tasks[k]["section"], k, start, body, reg.milestones[k[:3]],
                          link_paths(reg.tasks[k].get("files", [])),
                          link_paths(automatic_tests(reg.tasks[k])),
                          link_paths(reg.tasks[k].get("evidence", [])),
                          reg.tasks[k]["status"], reg.tasks[k].get("blocker", ""))
                         for rid,k,start,end,body in reg.rows()),
                        raw_columns={6, 7, 8}),
        "ISSUES": table(["Задача", "Название", "Статус", "Ограничение"], known_issues(reg.tasks)),
        "VERSIONS": "".join(f"<li>{esc(entry)}</li>" for entry in changelog_entries(reg.root)),
    }
    template = (Path(__file__).with_name("dashboard.html.in")).read_text(encoding="utf-8")
    return re.sub(r"@@([A-Z]+)@@", lambda m: parts[m[1]], template)


def main(argv=None):
    cli = argparse.ArgumentParser(prog="fron-dev", description="Состояние разработки RuryOS")
    cli.add_argument("command", choices="status next roadmap tasks progress blockers context handoff validate coverage report doctor".split())
    cli.add_argument("--matrix", action="store_true", help="Вывести строки матрицы для coverage")
    cli.add_argument("--milestones", action="store_true", help="Показать вклад принятых задач по этапам для progress")
    cli.add_argument("--json", action="store_true", help="Полная матрица coverage в JSON")
    cli.add_argument("--task", metavar="ID", help="Ограничить coverage одной задачей")
    args = cli.parse_args(argv)
    cmd = args.command
    if args.milestones and cmd != "progress":
        cli.error("--milestones применяется с progress")
    if args.json and (cmd != "coverage" or args.matrix):
        cli.error("--json применяется к coverage отдельно от --matrix")
    if args.matrix and cmd != "coverage":
        cli.error("--matrix применяется с coverage")
    if args.task is not None and cmd != "coverage":
        cli.error("--task применяется к coverage")
    if cmd == "doctor":
        print(f"Python {platform.python_version()} · {platform.system()}")
        for tool in ("git", "cargo", "qemu-system-x86_64"):
            print(f"{tool}: {shutil.which(tool) or 'не найден в PATH'}")
        return 0
    reg = Registry(ROOT)
    if cmd == "validate":
        dashboard = ROOT / "development/dashboard.html"
        if not dashboard.exists() or dashboard.read_text(encoding="utf-8") != report(reg):
            raise ValueError("Дашборд устарел. Выполните fron-dev report, затем validate.")
        print("OK · Дашборд актуален. Реестры, текст ТЗ, ссылки на доказательства и граф зависимостей согласованы.")
    elif cmd == "status":
        print(reg.summary())
    elif cmd == "tasks":
        print(show_tasks(reg, reg.tasks))
    elif cmd == "roadmap":
        for key, title in reg.milestones.items():
            print(key, title)
    elif cmd == "progress":
        print(reg.progress())
        if args.milestones:
            for key, title, count, weight in reg.milestone_progress():
                print(f"{key}  {title}  ·  принято задач {count}  ·  вес {weight}")
    elif cmd == "blockers":
        for key, task in reg.tasks.items():
            if task.get("blocker"):
                print(key, task["blocker"])
    elif cmd == "next":
        print(show_tasks(reg, reg.upcoming()) or "Доступных задач нет")
    elif cmd in {"context", "handoff"}:
        print(reg.summary())
        sessions = sorted((ROOT / "development/sessions").glob("*.md"))
        if sessions:
            print("Последняя сессия:", sessions[-1].relative_to(ROOT).as_posix())
        for name in ("PROJECT_STATE.md", "HANDOFF.md") if cmd == "handoff" else ("HANDOFF.md",):
            paragraphs = (ROOT / name).read_text(encoding="utf-8").strip().split("\n\n")
            print(name, paragraphs[1] if len(paragraphs) > 1 else paragraphs[0], sep="\n")
        print("\nТекущая очередь\n" + (show_tasks(reg, reg.upcoming()) or "Доступных задач нет"))
        print("\nБлокировки")
        for key, _, status, reason in known_issues(reg.tasks):
            print(key, status, reason)
    elif cmd == "coverage":
        if args.task is not None and args.task not in reg.tasks:
            cli.error(f"Неизвестная задача: {args.task}")
        rows = [r for r in reg.matrix() if args.task is None or r["task"] == args.task]
        if args.json:
            print(json.dumps(rows, ensure_ascii=True, indent=2))
        else:
            print(f"Пунктов исходного текста с привязкой к задаче: {len(rows)}")
            if args.matrix:
                for r in rows:
                    print(f"{r['id']}\t{r['task']}\t{r['start']}-{r['end']}\t{r['text']}")
    elif cmd == "report":
        # Generate completely before replacing the previous report.
        import os
        import tempfile
        dest = ROOT / "development/dashboard.html"
        with tempfile.NamedTemporaryFile(dir=dest.parent, delete=False, suffix=".tmp") as f:
            tmp = Path(f.name)
        try:
            tmp.write_text(report(reg), encoding="utf-8")
            os.replace(tmp, dest)
        finally:
            tmp.unlink(missing_ok=True)
        print(dest)
    return 0


def run():
    try:
        return main()
    except (OSError, ValueError, KeyError, TypeError) as err:
        print(f"Ошибка реестра: {err}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(run())
