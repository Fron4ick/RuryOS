"""GTK-free catalog data for Fron Hub sections (§14.4, §17, §27)."""

from installer.reserve import reserve
from installer.wiki import wiki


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


def format_multimedia(query=""):
    """Return the multimedia catalog as readable text, optionally filtered."""
    needle = (query or "").casefold()
    lines = []
    for category, items in MULTIMEDIA:
        matched = [item for item in items
                   if not needle or needle in (item[0] + " " + item[1]).casefold()]
        if not matched:
            continue
        lines.append(category + ":")
        for name, purpose in matched:
            lines.append("  " + name + " — " + purpose)
    return "\n".join(lines)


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