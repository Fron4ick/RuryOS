"""First-login welcome content for Fron Hub (§16, R16-012). GTK-free and unit-testable on Windows."""

from pathlib import Path

from hub import i18n


MARKER_NAME = "fron-welcome-shown"


GUIDE = [
    "Обзор — сводка системы, процессы и последняя транзакция pacman.",
    "Ресурсы — графики процессора, памяти и диска /.",
    "Диагностика — проверка зеркал и новостей, отчёт в JSON.",
    "Пакеты — версии профилей и проверка обновлений.",
    "Команды — готовые команды fronctl с копированием в буфер.",
    "Службы — systemd list-units и действия пользовательских служб.",
    "Снимки — снимки Btrfs через Snapper с подтверждением Polkit.",
    "Помощник — AI-ассистент; по умолчанию отвечает по локальной документации.",
]


def marker_path(home=None):
    """Path of the first-run marker file."""
    root = Path(home) if home else Path.home()
    return root / ".config" / "ruryos" / MARKER_NAME


def should_show(home=None):
    """True until the user closes the welcome window once."""
    return not marker_path(home).is_file()


def mark_shown(home=None):
    """Record that the welcome window was shown (idempotent)."""
    path = marker_path(home)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("shown\n", encoding="utf-8")
    return path


def guide_text(lang="ru"):
    return "\n".join("• " + i18n.tr(line, lang) for line in GUIDE)


def build_summary(installed_count, groups, doctor, lang="ru"):
    """One-paragraph install status and check summary from live data."""
    lines = []
    lines.append(i18n.tr("Установлено пакетов в системе: ", lang) + str(installed_count) + ".")
    if groups:
        per = "; ".join("{}: {}".format(name, len(names)) for name, names in sorted(groups.items()))
        lines.append(i18n.tr("Пакеты профилей: ", lang) + per + ".")
    else:
        lines.append(i18n.tr("Состав профилей пока не прочитан — обновите данные в панели.", lang))
    if doctor:
        lines.append(i18n.tr("Результаты проверки: ", lang) + str(doctor).strip())
    else:
        lines.append(i18n.tr("Диагностика ещё не выполнялась — запустите её из раздела «Диагностика».", lang))
    return " ".join(lines)


def build_welcome(installed_count, groups, doctor, lang="ru"):
    """Full welcome text shown on first login."""
    parts = [
        i18n.tr("Добро пожаловать в Fron Hub — центр системы RuryOS.", lang),
        "",
        i18n.tr("Разделы панели:", lang),
        guide_text(lang),
        "",
        build_summary(installed_count, groups, doctor, lang),
    ]
    return "\n".join(parts)
