"""GTK-free catalog data for Fron Hub sections (§14.4, §17, §27)."""

from installer.reserve import reserve
from installer.wiki import wiki

from hub import i18n


def reserve_cards():
    """Return the §17 reserve cards as (id, card) pairs sorted by name."""
    cards = reserve.read_cards()
    return sorted(cards.items(), key=lambda item: item[1]["name"].casefold())


def format_card(card):
    """Render one reserve card as readable plain text."""
    lines = [card["name"]]
    if card["description"]:
        lines.append("  " + card["description"])
    lines.append("  Установка: " + card["install"])
    lines.append("  Удаление: " + card["uninstall"])
    if card["requirements"]:
        lines.append("  Требования: " + card["requirements"])
    if card["limitations"]:
        lines.append("  Ограничения: " + card["limitations"])
    return "\n".join(lines)


def format_reserve(query=""):
    """Return the reserve catalog as text, optionally filtered by query."""
    needle = (query or "").casefold()
    blocks = []
    for rid, card in reserve_cards():
        haystack = (card["name"] + " " + card["description"] + " " + card["install"]).casefold()
        if needle and needle not in haystack:
            continue
        blocks.append(rid + " · " + format_card(card))
    return "\n\n".join(blocks)


MULTIMEDIA = [
    ("Профили изображения", [
        ("Native", "Исходное изображение (по умолчанию)"),
        ("Battery", "Минимальная нагрузка"),
        ("Cinema", "Качественное масштабирование фильмов"),
        ("Restoration", "Умеренная обработка низкокачественного видео"),
        ("Anime", "Anime4K"),
        ("HDR", "Tone mapping и обработка HDR"),
        ("Maximum Quality", "Тяжёлые шейдеры при достаточной производительности"),
    ]),
    ("Скрипты", [
        ("uosc", "Современный OSD"),
        ("thumbfast", "Превью при перемотке"),
    ]),
    ("Шейдеры", [
        ("Anime4K", "Улучшение аниме"),
        ("FSRCNNX", "Повышение резкости"),
    ]),
    ("Кодеки и инструменты", [
        ("ffmpeg", "Мультимедийный фреймворк"),
        ("libplacebo", "Обработка видео на GPU"),
        ("yt-dlp", "Загрузка медиа"),
    ]),
]

DEVELOPMENT = [
    ("Языки и среды", [
        ("Python", "uv, ruff, pyright, pytest, jupyter"),
        ("Rust", "rustup, cargo, rust-analyzer, clippy"),
        ("JavaScript/TypeScript", "pnpm, vite, playwright, biome"),
        ("C и C++", "шаблоны проектов"),
        ("C#/.NET", "dotnet SDK, ASP.NET Core"),
        ("csharp-ls", "LSP-сервер C# (внешний: dotnet tool)"),
        ("Java/Kotlin", "OpenJDK, Gradle, Maven, Kotlin"),
        ("Android SDK", "adb, fastboot, sdkmanager (внешний)"),
    ]),
    ("Базы данных", [
        ("PostgreSQL", "psql"),
        ("MariaDB", "mariadb"),
        ("SQLite", "sqlite3"),
        ("Valkey/Redis", "valkey-server"),
        ("DuckDB", "duckdb"),
        ("MongoDB", "mongodb-bin (внешний) или rootless-контейнер"),
    ]),
    ("Контейнеры", [
        ("Podman", "rootless-контейнеры"),
        ("Docker", "совместимый CLI"),
    ]),
    ("Сетевые инструменты", [
        ("Wireshark", "анализ трафика"),
        ("nmap", "сканирование сети"),
        ("iperf3", "тест пропускной способности"),
        ("Bruno", "API-клиент (внешний)"),
    ]),
]

HOTKEYS = [
    ("mpv", [
        ("Ctrl+0", "Профиль Native"),
        ("Ctrl+1", "Профиль Cinema"),
        ("Ctrl+2", "Профиль Restoration"),
        ("Ctrl+3", "Профиль Anime"),
        ("Ctrl+4", "Профиль Maximum Quality"),
        ("Ctrl+5", "Профиль Battery"),
        ("Ctrl+6", "Переключение tone-mapping"),
        ("Ctrl+7", "Переключение интерполяции"),
        ("Ctrl+8", "Переключение масштабирования"),
        ("Ctrl+9", "Переключение deband"),
        ("F8", "Справка по профилям"),
        ("F9", "Клавиши uosc"),
    ]),
    ("Прочие приложения", [
        ("Ghostty", "по умолчанию"),
        ("Zed", "по умолчанию"),
        ("Yazi", "по умолчанию"),
        ("Fish", "по умолчанию"),
    ]),
    ("Fron Hub", [
        ("Ctrl+F", "Фокус на поиск"),
        ("Ctrl+Q", "Закрыть окно"),
        ("Ctrl+B", "Назад по истории"),
        ("Ctrl+L", "Переключить язык"),
        ("Ctrl+T", "Переключить тему"),
    ]),
]

PERFORMANCE = [
    ("Профили питания", [
        ("Eco", "Минимальное энергопотребление"),
        ("Balanced", "Баланс по умолчанию"),
        ("Performance", "Максимальная производительность"),
    ]),
    ("Планировщики", [
        ("sched_ext", "Расширяемый планировщик"),
    ]),
    ("Бенчмарки", [
        ("fronctl benchmark", "Замеры производительности на целевом ноутбуке"),
    ]),
]

MANAGEMENT = [
    ("Управление системой", [
        ("Проверить состояние", "fronctl status"),
        ("Проверить обновления", "fronctl update --online"),
        ("Создать снимок", "Снимки → Создать (Polkit)"),
        ("Резервное копирование", "restic backup (внешний накопитель)"),
        ("Профиль питания", "powerprofilesctl set Eco|Balanced|Performance"),
        ("Установить приложение", "fronctl apply --profile <имя>"),
        ("Удалить приложение", "pacman -Rns <пакет>"),
        ("Восстановить конфигурацию", "fronctl apply"),
        ("Диагностика", "fronctl doctor"),
        ("Экспорт отчёта", "fronctl doctor (JSON в домашний каталог)"),
    ]),
]

DISKS = [
    ("Файловые системы", [
        ("exFAT", "exfatprogs"),
        ("NTFS", "ntfs-3g"),
        ("FAT", "dosfstools, mtools"),
        ("ext4", "e2fsprogs"),
        ("Btrfs", "btrfs-progs, Snapper"),
        ("XFS", "xfsprogs"),
        ("F2FS", "f2fs-tools"),
        ("UDF", "udftools"),
    ]),
    ("Шифрование и тома", [
        ("LUKS2", "cryptsetup"),
        ("LVM", "lvm2"),
        ("RAID", "mdadm"),
    ]),
    ("Внешние устройства", [
        ("MTP", "gvfs-mtp"),
        ("iOS", "libimobiledevice, ifuse"),
        ("SMB", "gvfs-smb"),
        ("NFS", "nfs-utils"),
    ]),
    ("Инструменты", [
        ("GParted", "разметка дисков"),
        ("udisks2", "монтирование и безопасное извлечение"),
    ]),
]


def _format_sections(sections, query="", lang="ru"):
    needle = (query or "").casefold()
    lines = []
    for category, items in sections:
        matched = [item for item in items
                   if not needle or needle in (item[0] + " " + item[1]).casefold()]
        if not matched:
            continue
        lines.append(i18n.tr(category, lang) + ":")
        for name, purpose in matched:
            lines.append("  " + name + " — " + i18n.tr(purpose, lang))
    return "\n".join(lines)


def format_multimedia(query="", lang="ru"):
    """Return the multimedia catalog as readable text, optionally filtered."""
    return _format_sections(MULTIMEDIA, query, lang)


def format_development(query="", lang="ru"):
    """Return the development catalog as readable text, optionally filtered."""
    return _format_sections(DEVELOPMENT, query, lang)


def format_disks(query="", lang="ru"):
    """Return the disks catalog as readable text, optionally filtered."""
    return _format_sections(DISKS, query, lang)


def format_hotkeys(query="", lang="ru"):
    """Return the hotkeys catalog as readable text, optionally filtered."""
    return _format_sections(HOTKEYS, query, lang)


def format_performance(query="", lang="ru"):
    """Return the performance catalog as readable text, optionally filtered."""
    return _format_sections(PERFORMANCE, query, lang)


def format_management(query="", lang="ru"):
    """Return the system management catalog (§14.5), optionally filtered."""
    return _format_sections(MANAGEMENT, query, lang)


def wiki_topics():
    """Return §27 documentation sources grouped by topic (topic -> [url])."""
    return wiki.by_topic(wiki.read_sources())


def format_wiki(query=""):
    """Return the Wiki as readable text: §27 sources grouped by topic."""
    needle = (query or "").casefold()
    lines = []
    for topic, urls in wiki_topics().items():
        haystack = (topic + " " + " ".join(urls)).casefold()
        if needle and needle not in haystack:
            continue
        lines.append(topic)
        for url in urls:
            lines.append("  " + url)
    return "\n".join(lines)