"""First-login welcome content for Fron Hub (§16, R16-012). GTK-free and unit-testable on Windows."""

from pathlib import Path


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


def guide_text():
    return "\n".join("• " + line for line in GUIDE)


def build_summary(installed_count, groups, doctor):
    """One-paragraph install status and check summary from live data."""
    lines = []
    lines.append("Установлено пакетов в системе: " + str(installed_count) + ".")
    if groups:
        per = "; ".join("{}: {}".format(name, len(names)) for name, names in sorted(groups.items()))
        lines.append("Пакеты профилей: " + per + ".")
    else:
        lines.append("Состав профилей пока не прочитан — обновите данные в панели.")
    if doctor:
        lines.append("Результаты проверки: " + str(doctor).strip())
    else:
        lines.append("Диагностика ещё не выполнялась — запустите её из раздела «Диагностика».")
    return " ".join(lines)


def build_welcome(installed_count, groups, doctor):
    """Full welcome text shown on first login."""
    parts = [
        "Добро пожаловать в Fron Hub — центр системы RuryOS.",
        "",
        "Разделы панели:",
        guide_text(),
        "",
        build_summary(installed_count, groups, doctor),
    ]
    return "\n".join(parts)
