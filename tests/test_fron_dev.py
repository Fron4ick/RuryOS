import contextlib
import html.parser
import io
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts/development"))
import fron_dev as dev


class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.reg = dev.Registry(ROOT)

    def test_status_cards_do_not_inflate_acceptance(self):
        for task in self.reg.tasks.values():
            task["status"] = "VERIFIED"
        page = dev.report(self.reg)
        self.assertIn(f"<strong>{len(self.reg.tasks)}</strong>Проверено, ждёт приёмки", page)
        self.assertIn("(0.0%)", self.reg.progress().splitlines()[0])
        self.assertNotIn("@@VMRESULT@@", page)

    def test_commands(self):
        for command in "status next roadmap tasks progress blockers context handoff validate coverage doctor".split():
            with self.subTest(command=command), contextlib.redirect_stdout(io.StringIO()) as out:
                self.assertEqual(dev.main([command]), 0)
                self.assertTrue(out.getvalue().strip())

    def test_matrix_has_every_registered_row(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            dev.main(["coverage", "--matrix"])
        for rid, key, start, end, _ in self.reg.rows():
            self.assertIn(f"{rid}\t{key}\t{start}-{end}\t", out.getvalue())

    def test_coverage_json_task_filter(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(dev.main(["coverage", "--task", "M02-T01", "--json"]), 0)
        rows = json.loads(out.getvalue())
        self.assertEqual(len(rows), len(self.reg.requirements["M02-T01"]))
        self.assertTrue(all(row["task"] == "M02-T01" for row in rows))
        self.assertIn("section", rows[0])
        self.assertIn("start", rows[0])
        self.assertIn("end", rows[0])

    def test_coverage_json_full(self):
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(dev.main(["coverage", "--json"]), 0)
        rows = json.loads(out.getvalue())
        total = sum(map(len, self.reg.requirements.values()))
        self.assertEqual(len(rows), total)

    def test_coverage_json_rejects_matrix_and_unknown_task(self):
        for args in (["coverage", "--json", "--matrix"], ["coverage", "--json", "--task", "M99-T01"]):
            with self.subTest(args=args):
                with self.assertRaises(SystemExit):
                    dev.main(args)
        with self.assertRaises(SystemExit):
            dev.main(["coverage", "--task", "M99-T01", "--matrix"])
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(dev.main(["coverage", "--task", "M01-T01", "--matrix"]), 0)
        self.assertIn("R2-001\tM01-T01\t35-35\t", out.getvalue())

    def test_roadmap_matches_specification_and_registry(self):
        requirements = [body for _, task, _, _, body in self.reg.rows() if task == "M00-T06"]
        expected = [line for line in requirements if line.startswith("| M")]
        roadmap = (ROOT / "ROADMAP.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(expected, [line for line in roadmap if line.startswith("| M")])
        self.assertEqual(expected, [f"| {key} | {title} |" for key, title in self.reg.milestones.items()])
        self.assertEqual(set(self.reg.milestones), {key[:3] for key in self.reg.tasks})

    def test_independent_modules_can_advance_together(self):
        self.reg.tasks["M01-T01"].update(status="READY", depends=[])
        self.reg.tasks["M02-T01"].update(status="READY", depends=[])
        self.assertTrue({"M01-T01", "M02-T01"}.issubset(self.reg.upcoming()))

    def test_missing_requirement(self):
        self.reg.requirements["M00-T01"].popitem()
        with self.assertRaisesRegex(ValueError, "Пропущен"):
            self.reg.validate()

    def test_unknown_dependency(self):
        self.reg.tasks["M00-T01"]["depends"] = ["M99-T01"]
        with self.assertRaisesRegex(ValueError, "отсутствует зависимость"):
            self.reg.validate()

    def test_cycle(self):
        self.reg.tasks["M01-T01"]["depends"] = ["M01-T02"]
        self.reg.tasks["M01-T02"]["depends"] = ["M01-T01"]
        with self.assertRaisesRegex(ValueError, "Цикл"):
            self.reg.validate()

    def test_unknown_status(self):
        self.reg.tasks["M01-T01"]["status"] = "DONE"
        with self.assertRaisesRegex(ValueError, "статус"):
            self.reg.validate()

    def test_accepted_requires_evidence(self):
        self.reg.tasks["M01-T01"].update(status="ACCEPTED", evidence=[])
        with self.assertRaisesRegex(ValueError, "отчёт"):
            self.reg.validate()

    def test_verified_is_not_accepted(self):
        for task in self.reg.tasks.values():
            task["status"] = "VERIFIED"
        self.assertIn("(0.0%)", self.reg.progress().splitlines()[0])
        for task in self.reg.tasks.values():
            task["status"] = "ACCEPTED"
        self.assertIn("(100.0%)", self.reg.progress().splitlines()[0])

    def test_next_waits_for_dependency(self):
        self.reg.tasks["M01-T01"].update(status="READY", depends=["M01-T02"])
        self.reg.tasks["M01-T02"]["status"] = "IMPLEMENTED"
        self.assertNotIn("M01-T01", self.reg.upcoming())
        self.reg.tasks["M01-T02"]["status"] = "VERIFIED"
        self.assertIn("M01-T01", self.reg.upcoming())

    def test_module_progress_is_weighted_and_shared_with_dashboard(self):
        self.reg.tasks["M01-T01"].update(status="ACCEPTED", weight=3)
        self.reg.tasks["M01-T02"].update(status="VERIFIED", weight=5)
        rows = list(self.reg.milestone_progress())
        self.assertEqual(len(rows), len(self.reg.milestones))
        self.assertEqual(next(row[2:] for row in rows if row[0] == "M01"), ("1 / 2", "3/8 (37.5%)"))
        with patch.object(dev, "Registry", return_value=self.reg), contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(dev.main(["progress", "--milestones"]), 0)
        self.assertIn("3/8 (37.5%)", out.getvalue())
        self.assertIn("<td>3/8 (37.5%)</td>", dev.report(self.reg))

    def test_matrix_columns_cover_traceability(self):
        self.reg.tasks["M01-T01"].update(status="HARDWARE_PENDING", blocker="Нужен целевой ноутбук")
        doc = dev.report(self.reg)
        for header in ("Компонент", "Тесты", "Ручная проверка", "Ограничение", "Раздел"):
            self.assertIn(f"<th>{header}</th>", doc)
        self.assertIn("<td>Нужен целевой ноутбук</td>", doc)
        self.assertIn("tests/test_release_check.py", doc)
        self.assertEqual(dev.automatic_tests(self.reg.tasks["M01-T01"]), ["tests/test_release_check.py"])
        self.assertEqual(dev.automatic_tests(self.reg.tasks["M00-T01"]), [])

    def test_matrix_paths_are_links(self):
        doc = dev.report(self.reg)
        self.assertIn('<a href="../development/sessions/', doc)
        self.assertIn('<a href="../tests/test_release_check.py">', doc)
        self.assertIn('<a href="../installer/preflight/release_check.py">', doc)

    def test_matrix_supports_filters(self):
        doc = dev.report(self.reg)
        self.assertIn('id="stage"', doc)
        self.assertIn('id="status"', doc)
        self.assertIn('id="reset"', doc)
        self.assertIn('Сбросить', doc)

    def test_dashboard_lists_issues_and_versions(self):
        self.reg.tasks["M01-T01"].update(status="HARDWARE_PENDING", blocker="Нужен целевой ноутбук")
        self.reg.tasks["M01-T02"]["status"] = "ACCEPTED"
        doc = dev.report(self.reg)
        self.assertIn("Известные ошибки и ограничения", doc)
        self.assertIn("Нужен целевой ноутбук", doc)
        self.assertNotIn("M01-T02", [row[0] for row in dev.known_issues(self.reg.tasks)])
        self.assertIn("История версий", doc)
        for entry in dev.changelog_entries(ROOT):
            self.assertIn(entry, doc)

    def test_dashboard_links_and_escaping(self):
        class Links(html.parser.HTMLParser):
            def handle_starttag(parser, tag, attrs):
                if tag == "a":
                    path = dict(attrs)["href"]
                    if path.startswith(("https://", "http://")):
                        return
                    if path.startswith("#"):
                        self.assertIn(f'id="{path[1:]}"', doc)
                        return
                    self.assertTrue((ROOT / "development" / path).is_file(), path)
        self.reg.tasks["M00-T01"]["title"] = "<injected>"
        doc = dev.report(self.reg)
        self.assertNotIn("<injected>", doc)
        self.assertIn("&lt;injected&gt;", doc)
        self.assertNotIn("@@", doc)
        Links().feed(doc)

    def test_dashboard_includes_every_session_newest_first(self):
        doc = dev.report(self.reg)
        journal = doc[doc.index('<article id="sessions">'):doc.index('<article id="roadmap">')]
        sessions = sorted((ROOT / "development/sessions").glob("*.md"), reverse=True)
        offsets = [journal.index(f'href="sessions/{path.name}"') for path in sessions]
        self.assertEqual(offsets, sorted(offsets))
        for path in sessions:
            body = path.read_text(encoding="utf-8").strip().split("\n\n", 1)[1]
            first = body.split("\n\n")[0]
            snippet = first[3:] if first.startswith("## ") else first
            self.assertIn(html.escape(snippet.splitlines()[0]), journal)

    def test_dashboard_renders_diary_sections_links_and_code(self):
        doc = dev.report(self.reg)
        self.assertIn("<h3>Проверено в VirtualBox</h3>", doc)
        self.assertNotIn("<p>## Проверено в VirtualBox</p>", doc)
        self.assertIn('<a href="Fron-Desktop.png">', doc)
        self.assertIn("<pre>", doc)

    def test_diary_validation_rejects_changelog_paragraph_before_heading(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root / "development/sessions"
            folder.mkdir(parents=True)
            latest = folder / "20261228-1228-EKT-01-check.md"
            latest.write_text("# Сессия 1\n\n## Результат\n\nПроверка\n", encoding="utf-8")
            relative = latest.relative_to(root).as_posix()
            for name in ("PROJECT_STATE.md", "HANDOFF.md"):
                (root / name).write_text(f"# Состояние\n\n[Дневник]({relative})\n", encoding="utf-8")
            (root / "CHANGELOG.md").write_text("# История изменений\n\nСессия 1 · запись без заголовка\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "заголовка ##"):
                dev.validate_diary(root)

    def test_diary_validation_requires_latest_session_reference(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            folder = root / "development/sessions"
            folder.mkdir(parents=True)
            latest = folder / "20261228-1228-EKT-01-check.md"
            latest.write_text("# Сессия 1\n\n## Результат\n\nПроверка\n", encoding="utf-8")
            relative = latest.relative_to(root).as_posix()
            (root / "CHANGELOG.md").write_text(
                f"# История изменений\n\n## 2026-12-28 · сессия 1 · M00-T09\n\n[Дневник]({relative})\n",
                encoding="utf-8")
            (root / "PROJECT_STATE.md").write_text(f"# Состояние\n\n[Дневник]({relative})\n", encoding="utf-8")
            (root / "HANDOFF.md").write_text("# Передача\n\nНет ссылки.\n", encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "HANDOFF.md"):
                dev.validate_diary(root)

    def test_progress_counts_only_accepted_requirements(self):
        for task in self.reg.tasks.values():
            task["status"] = "VERIFIED"
        key = "M02-T01"
        self.reg.tasks[key]["status"] = "ACCEPTED"
        n = len(self.reg.requirements[key])
        total = sum(map(len, self.reg.requirements.values()))
        self.assertIn(f"{n}/{total} ({n / total:.1%})", self.reg.progress())

    def test_active_task_with_blocker_appears_in_issues(self):
        self.reg.tasks["M02-T01"].update(status="IN_PROGRESS", blocker="Требуется Live ISO")
        self.assertIn(("M02-T01", self.reg.tasks["M02-T01"]["title"], "IN_PROGRESS", "Требуется Live ISO"),
                      dev.known_issues(self.reg.tasks))

    def test_context_contains_latest_session_without_replaying_history(self):
        sessions = sorted((ROOT / "development/sessions").glob("*.md"))
        with contextlib.redirect_stdout(io.StringIO()) as output:
            dev.main(["context"])
        summary = output.getvalue()
        self.assertIn(sessions[-1].name, summary)
        self.assertIn("Текущая очередь", summary)
        self.assertLess(len(summary), len((ROOT / "HANDOFF.md").read_text(encoding="utf-8")))

    def test_stale_spec(self):
        with patch.object(Path, "read_text", return_value="# Changed"):
            with self.assertRaisesRegex(ValueError, "Текст ТЗ"):
                dev.Registry(ROOT)


if __name__ == "__main__":
    unittest.main()
