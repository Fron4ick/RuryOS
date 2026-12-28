"""GTK-free presentation helpers for the Fron Hub assistant tab (§15)."""

from copy import deepcopy

from . import config as _config


MODE_LABELS = {"disabled": "Отключён", "local": "Локальная модель", "cloud": "Облачный API"}
CONSENT_LABELS = (
    ("consent_system", "Передавать сведения о системе"),
    ("consent_logs", "Передавать журналы"),
    ("consent_files", "Передавать файлы"),
)
RISK_LABELS = {"low": "низкий", "medium": "средний", "high": "высокий"}


def modes():
    """Ordered (id, title) pairs for mode selection."""
    return [(key, MODE_LABELS[key]) for key in ("disabled", "local", "cloud")]


def providers():
    """Ordered (id, title) pairs for provider selection."""
    return [(key, row["title"]) for key, row in _config.PROVIDERS.items()]


def provider_title(provider):
    return _config.PROVIDERS.get(provider, {}).get("title", provider or "—")


def status(config):
    """Short status line shown above the assistant controls."""
    mode = config.get("mode", "disabled")
    if mode == "disabled":
        return "AI отключён · работает локальная справка без сети"
    provider = provider_title(config.get("provider", ""))
    model = config.get("model") or "не выбрана"
    return f"{MODE_LABELS.get(mode, mode)} · {provider} · модель {model}"


def update_settings(assistant, mode, provider, model):
    """Validate and atomically save non-secret settings changed from the UI."""
    trial = deepcopy(assistant.config)
    trial["mode"] = mode
    trial["provider"] = provider
    trial["model"] = (model or "").strip()
    _config.validate(trial)
    if trial["model"]:
        trial.setdefault("providers", {}).setdefault(provider, {})["model"] = trial["model"]
    assistant.config = trial
    assistant.save()
    return assistant.config


def format_result(result):
    """Render an Assistant.ask() result as readable, selectable plain text."""
    lines = []
    if result.get("disabled"):
        lines.append("AI отключён · ответ по локальной документации")
    elif result.get("consent_required"):
        lines.append("Требуется согласие: " + ", ".join(result["consent_required"]))
    elif result.get("ok"):
        provider = provider_title(result.get("provider", ""))
        model = result.get("model") or ""
        lines.append("Ответ · " + provider + (f" · {model}" if model else ""))
    else:
        lines.append("Ответ не получен")
        if result.get("error"):
            lines.append("Ошибка: " + str(result["error"]))
    answer = str(result.get("answer") or "").strip()
    if answer:
        lines.append("")
        lines.append(answer)
    refs = str(result.get("source_refs") or "").strip()
    if refs:
        lines.append("")
        lines.append("Источники:")
        lines.append(refs)
    commands = result.get("commands") or []
    if commands:
        lines.append("")
        lines.append("Предложенные команды (Fron Hub не исполняет их автоматически):")
        for item in commands:
            lines.append("")
            lines.append("Команда: " + str(item.get("text", "")))
            lines.append("Назначение: " + str(item.get("purpose") or "—"))
            lines.append("Полномочия: " + str(item.get("privileges") or "—"))
            files = item.get("files") or []
            if files:
                lines.append("Файлы: " + ", ".join(str(value) for value in files))
            consequences = item.get("consequences") or []
            if consequences:
                lines.append("Последствия: " + "; ".join(str(value) for value in consequences))
            lines.append("Риск: " + RISK_LABELS.get(str(item.get("risk", "")), str(item.get("risk", "—"))))
            if item.get("blocked"):
                blockers = item.get("blockers") or []
                lines.append("Заблокировано: " + ("; ".join(str(value) for value in blockers) or "опасная операция"))
            else:
                lines.append("Требуется подтверждение пользователя перед запуском.")
    return "\n".join(lines)
