"""Tests for the Fron Hub assistant tab presentation and settings (§15)."""

import unittest
from pathlib import Path

from hub.assistant import config as cfgmod
from hub.assistant import view

ROOT = Path(__file__).resolve().parents[1]


class FakeAssistant:
    def __init__(self, config=None):
        self.config = config or cfgmod.default_config()
        self.saved = 0

    def save(self):
        self.saved += 1
        return "assistant.toml"


class AssistantViewTests(unittest.TestCase):
    def test_mode_and_provider_choices_cover_spec(self):
        self.assertEqual([key for key, _ in view.modes()], ["disabled", "local", "cloud"])
        choices = dict(view.providers())
        for provider in ("openai", "anthropic", "gemini", "openrouter", "ollama", "llamacpp", "custom"):
            self.assertIn(provider, choices)
        self.assertEqual(view.provider_title("ollama"), "Ollama")

    def test_status_default_is_disabled(self):
        status = view.status(cfgmod.default_config())
        self.assertIn("AI отключён", status)

    def test_modes_english(self):
        titles = [title for _, title in view.modes("en")]
        self.assertEqual(titles, ["Disabled", "Local model", "Cloud API"])

    def test_status_english(self):
        status = view.status(cfgmod.default_config(), "en")
        self.assertIn("AI disabled", status)

    def test_risk_label_english(self):
        self.assertEqual(view.risk_label("high", "en"), "high")

    def test_consent_labels_english(self):
        labels = dict(view.consent_labels("en"))
        self.assertEqual(labels["consent_system"], "Send system information")

    def test_format_disabled_answer_and_sources(self):
        result = {"disabled": True, "ok": False, "answer": "Локальная справка",
                  "source_refs": "[1] README.md:1 — Введение", "sources": []}
        text = view.format_result(result)
        self.assertIn("AI отключён", text)
        self.assertIn("Локальная справка", text)
        self.assertIn("[1] README.md:1", text)

    def test_format_commands_shows_safety_fields_and_blockers(self):
        result = {"ok": True, "provider": "ollama", "model": "llama3", "answer": "Предложение",
                  "source_refs": "", "commands": [
                      {"text": "ls -la", "purpose": "Список файлов", "privileges": "пользователь",
                       "files": [], "consequences": ["чтение каталога"], "risk": "low",
                       "blocked": False, "blockers": []},
                      {"text": "mkfs.ext4 /dev/sda", "purpose": "Форматирование", "privileges": "root",
                       "files": ["/dev/sda"], "consequences": ["удаление данных"], "risk": "high",
                       "blocked": True, "blockers": ["filesystem creation is blocked"]},
                  ]}
        text = view.format_result(result)
        self.assertIn("Ответ · Ollama · llama3", text)
        self.assertIn("Команда: ls -la", text)
        self.assertIn("Риск: низкий", text)
        self.assertIn("Требуется подтверждение пользователя", text)
        self.assertIn("Команда: mkfs.ext4 /dev/sda", text)
        self.assertIn("Заблокировано: filesystem creation is blocked", text)
        self.assertIn("Файлы: /dev/sda", text)

    def test_format_consent_and_error_states(self):
        consent = view.format_result({"ok": False, "consent_required": ["consent_logs"],
                                      "answer": "Перед отправкой требуется согласие"})
        self.assertIn("Требуется согласие: consent_logs", consent)
        error = view.format_result({"ok": False, "error": "provider is unreachable"})
        self.assertIn("Ответ не получен", error)
        self.assertIn("provider is unreachable", error)

    def test_update_settings_validates_and_persists(self):
        assistant = FakeAssistant()
        view.update_settings(assistant, "local", "ollama", " llama3 ")
        self.assertEqual(assistant.saved, 1)
        self.assertEqual(assistant.config["mode"], "local")
        self.assertEqual(assistant.config["provider"], "ollama")
        self.assertEqual(assistant.config["model"], "llama3")
        self.assertEqual(assistant.config["providers"]["ollama"]["model"], "llama3")

    def test_update_settings_rejects_invalid_combination_without_save(self):
        assistant = FakeAssistant()
        before = dict(assistant.config)
        with self.assertRaises(ValueError):
            view.update_settings(assistant, "local", "openai", "gpt-4o-mini")
        self.assertEqual(assistant.saved, 0)
        self.assertEqual(assistant.config, before)

    def test_fron_panel_includes_assistant_page(self):
        source = (ROOT / "hub" / "fron.py").read_text(encoding="utf-8")
        self.assertIn('"Помощник"', source)
        self.assertIn("assistant_view", source)
        self.assertIn("assistant_page", source)
        self.assertIn("ask_assistant", source)


if __name__ == "__main__":
    unittest.main()
