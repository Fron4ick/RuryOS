"""Compare a restored RuryOS bookmark HTML file with a closed browser profile."""
import argparse
from html.parser import HTMLParser
from pathlib import Path
import sqlite3

from export_profiles import bookmark_html, chromium_nodes, firefox_nodes, local_file


class BookmarkReader(HTMLParser):
    def __init__(self):
        super().__init__()
        self.nodes = []
        self.stack = []
        self.next_list = self.nodes
        self.field = None
        self.title = ""
        self.href = None

    def handle_starttag(self, tag, attrs):
        if tag == "dl":
            if self.next_list is None:
                raise ValueError("Повреждена вложенность папок")
            self.stack.append(self.next_list)
            self.next_list = None
        elif tag in ("a", "h3"):
            self.field, self.title = tag, ""
            self.href = dict(attrs).get("href")
        elif tag == "hr" and self.stack:
            self.stack[-1].append(("separator", "", None))

    def handle_data(self, data):
        if self.field:
            self.title += data

    def handle_endtag(self, tag):
        if tag == "dl" and self.stack:
            self.stack.pop()
        elif tag == self.field and self.stack:
            if tag == "h3":
                self.next_list = []
                self.stack[-1].append(("folder", self.title, self.next_list))
            elif self.href is not None:
                self.stack[-1].append(("url", self.title, self.href))
            self.field = None


def expected_nodes(path):
    raw = local_file(path).read_text(encoding="utf-8")
    parser = BookmarkReader()
    parser.feed(raw)
    parser.close()
    # Accept only our export format. An ignored HTML element must never pass comparison.
    if bookmark_html(parser.nodes) != raw:
        raise ValueError("Ожидается исходный bookmarks.html из восстановленного архива RuryOS")
    if not parser.nodes:
        raise ValueError("В экспорте отсутствуют записи для сверки")
    return parser.nodes


def compare(expected, actual):
    # Importers may add a wrapper folder or put an imported group beside existing bookmarks.
    pending = [actual]
    while pending:
        siblings = pending.pop()
        for i, node in enumerate(siblings):
            if node == expected[0] and siblings[i:i + len(expected)] == expected:
                return True
            if node[0] == "folder":
                pending.append(node[2])
    return False


def main():
    parser = argparse.ArgumentParser(description="Сверка закладок после импорта без вывода адресов")
    parser.add_argument("html", type=Path)
    browser = parser.add_mutually_exclusive_group(required=True)
    browser.add_argument("--chromium-file", type=Path, help="Bookmarks или AccountBookmarks закрытого профиля")
    browser.add_argument("--firefox-profile", type=Path, help="каталог закрытого профиля Firefox")
    args = parser.parse_args()
    try:
        expected = expected_nodes(args.html)
        actual = chromium_nodes(args.chromium_file) if args.chromium_file else firefox_nodes(args.firefox_profile)
        if not compare(expected, actual):
            parser.exit(1, "Полное совпадение дерева закладок в выбранном профиле не найдено.\n")
        print("Найдена вся группа закладок с исходными названиями, адресами и порядком.")
    except (OSError, ValueError, TypeError, KeyError, AttributeError, RecursionError, sqlite3.Error):
        parser.exit(2, "Ошибка чтения экспорта или профиля. Проверьте формат файлов и закройте браузер.\n")


if __name__ == "__main__":
    main()
