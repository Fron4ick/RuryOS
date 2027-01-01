"""GTK-free navigation state for Fron Hub (§14.3): history and favorites."""

from collections import deque
from pathlib import Path


SECTIONS = ("Обзор", "Мой ноутбук", "Ресурсы", "Производительность", "Диагностика", "Программы",
            "Пакеты", "Разработка", "Команды", "Управление", "Горячие клавиши", "Службы",
            "Снимки", "Диски", "Wiki", "Мультимедиа", "Экспериментальные", "Помощник")


class History:
    """A bounded back stack of visited sections."""

    def __init__(self, maxlen=40):
        self._stack = deque(maxlen=maxlen)
        self.current = None

    def visit(self, section):
        """Record that section is now current, pushing the previous one."""
        if self.current is not None and self.current != section:
            self._stack.append(self.current)
        self.current = section

    def back(self):
        """Return the previous section and make it current, or None."""
        if not self._stack:
            return None
        previous = self._stack.pop()
        self.current = previous
        return previous

    def clear(self):
        self._stack.clear()
        self.current = None


class Favorites:
    """A persisted set of favorite command strings."""

    def __init__(self, path=None):
        self.path = Path(path) if path else None
        self._items = set()
        if self.path is not None and self.path.is_file():
            for line in self.path.read_text(encoding="utf-8").splitlines():
                if line.strip():
                    self._items.add(line.strip())

    def add(self, command):
        self._items.add(command)
        self._save()

    def remove(self, command):
        self._items.discard(command)
        self._save()

    def contains(self, command):
        return command in self._items

    def list(self):
        return sorted(self._items)

    def _save(self):
        if self.path is None:
            return
        self.path.parent.mkdir(parents=True, exist_ok=True)
        if self._items:
            self.path.write_text("\n".join(sorted(self._items)) + "\n", encoding="utf-8")
        elif self.path.exists():
            self.path.unlink()