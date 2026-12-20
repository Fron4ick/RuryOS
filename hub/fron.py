"""Unprivileged workstation panel for the COSMIC lab."""
import datetime
import os
from pathlib import Path
import platform
import shutil
import subprocess
import threading
import tomllib

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GioUnix, GLib, Gtk

ROOT = Path(__file__).resolve().parents[1]
APP = Gtk.Application(application_id="io.ruryos.Fron")
CATALOG = [
    ("Ghostty", "com.mitchellh.ghostty", "ghostty"),
    ("Zed", "dev.zed.Zed", "zed"),
    ("Файлы", "com.system76.CosmicFiles", "cosmic-files"),
    ("Firefox", "firefox", "firefox"),
    ("Настройки", "com.system76.CosmicSettings", "cosmic-settings"),
    ("Монитор", "io.missioncenter.MissionCenter", "mission-center"),
    ("Blender", "blender", "blender"),
    ("Krita", "org.kde.krita", "krita"),
    ("GIMP", "gimp", "gimp"),
    ("Inkscape", "org.inkscape.Inkscape", "inkscape"),
    ("LibreOffice", "libreoffice-writer", "libreoffice-fresh"),
    ("KeePassXC", "org.keepassxc.KeePassXC", "keepassxc"),
    ("OBS Studio", "com.obsproject.Studio", "obs-studio"),
    ("Audacity", "audacity", "audacity"),
    ("Документы", "org.gnome.Papers", "papers"),
    ("Фото", "org.gnome.Loupe", "loupe"),
    ("Darktable", "org.darktable.darktable", "darktable"),
    ("mpv", "mpv", "mpv"),
]
CSS = b"""
window, viewport, scrolledwindow {background:#0e141e; color:#edf5ff;}
label {color:#edf5ff;}
.side {background:#151e2b; padding:24px 16px;}
.page {padding:16px 22px;}
.title {font-size:25px; font-weight:800;}
.big {font-size:28px; font-weight:700;}
.muted {color:#a7b9cc; font-size:14px;}
.green {color:#7aebcf; font-weight:bold;}
.hero {background:linear-gradient(115deg,#124943,#203756);border-radius:18px;padding:16px;}
.card {background:#192331; padding:12px; border-radius:14px;}
.page button,.side button,entry {background:#1b2737; color:#eff6ff; border:1px solid #2d3e51;
 border-radius:12px; box-shadow:none; padding:11px 14px;}
.page button:hover,.side button:hover {background:#2c4257;}
.side button.active {background:#23504c; border-color:#367364;}
button.active label {color:#92ffe0;}
progressbar trough {background:#344258;}
progressbar progress {background:#70dfc2; min-height:6px;}
"""


def box(vertical=False, spacing=12):
    return Gtk.Box(orientation=Gtk.Orientation.VERTICAL if vertical else Gtk.Orientation.HORIZONTAL,
                   spacing=spacing)


def label(text, style="", expand=False):
    widget = Gtk.Label(label=text, xalign=0, hexpand=expand)
    if style:
        widget.add_css_class(style)
    return widget


def button(text, call):
    b = Gtk.Button(label=text)
    b.connect("clicked", lambda _: call())
    return b


def read():
    cmd = ["pacman", "-Q"]
    raw = subprocess.check_output(cmd, text=True, timeout=12, stderr=subprocess.DEVNULL)
    installed = dict(row.split(maxsplit=1) for row in raw.splitlines())
    groups = {}
    for key, title in (("workstation", "Приложения"), ("terminal", "Терминал"),
                       ("devtools", "Разработка")):
        path = ROOT / "installer" / key / (key + ".toml")
        packages = tomllib.loads(path.read_text())["packages"]
        groups[title] = sorted(set().union(*packages.values()))
    return installed, groups


class Panel:
    def __init__(self):
        self.window = Gtk.ApplicationWindow(application=APP, title="Fron Hub")
        self.window.set_default_size(1100, 710)
        css = Gtk.CssProvider()
        css.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), css, 600)
        shell = box(False, 0)
        self.window.set_child(shell)
        side = box(True, 9)
        side.add_css_class("side")
        shell.append(side)
        brand = box()
        brand.append(Gtk.Image(icon_name="io.ruryos.Fron", pixel_size=38))
        brand.append(label("Fron Hub", "title"))
        side.append(brand)
        side.append(label("RuryOS    /    COSMIC", "muted"))
        self.buttons = {}
        self.current = "Обзор"
        for name in ("Обзор", "Программы", "Пакеты", "Команды"):
            b = button(name, lambda n=name: self.go(n))
            side.append(b)
            self.buttons[name] = b
        spacer = box()
        spacer.set_vexpand(True)
        side.append(spacer)
        self.stamp = label("Загрузка…", "muted")
        side.append(self.stamp)
        self.refresh_button = button("Обновить данные", self.refresh)
        side.append(self.refresh_button)
        page = box(True, 18)
        page.add_css_class("page")
        shell.append(page)
        bar = box()
        self.heading = label("Обзор", "title", True)
        bar.append(self.heading)
        self.search = Gtk.SearchEntry(placeholder_text="Найти программу или пакет")
        self.search.set_size_request(290, -1)
        self.search.connect("search-changed", lambda _: self.render())
        bar.append(self.search)
        page.append(bar)
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        self.body = box(True, 16)
        scroll.set_child(self.body)
        page.append(scroll)
        self.installed, self.groups = {}, {}
        self.window.maximize()
        self.window.present()
        self.refresh()

    def refresh(self):
        self.refresh_button.set_sensitive(False)
        self.stamp.set_text("Чтение системы…")
        def worker():
            try:
                data = read()
            except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                data = None
            GLib.idle_add(self.loaded, data)
        threading.Thread(target=worker, daemon=True).start()

    def loaded(self, data):
        self.refresh_button.set_sensitive(True)
        if not data:
            self.stamp.set_text("Ошибка чтения")
            return
        self.installed, self.groups = data
        self.stamp.set_text(datetime.datetime.now().strftime("Обновлено   %H:%M:%S"))
        self.render()

    def go(self, name):
        self.current = name
        self.search.set_text("")
        self.render()

    def launch(self, info, name):
        try:
            info.launch([], None)
            self.stamp.set_text("Запуск · " + name)
        except GLib.Error:
            self.stamp.set_text("Ошибка запуска")

    def overview(self):
        hero = box(True, 6)
        hero.add_css_class("hero")
        hero.append(label("CACHYOS   /   DEVELOPER", "green"))
        hero.append(label("Рабочая станция", "big"))
        hero.append(label(f"Linux {platform.release()}    ·    {len(self.installed)} пакетов в системе"))
        self.body.append(hero)
        cards = box()
        cards.set_homogeneous(True)
        all_names = set().union(*self.groups.values())
        disk = shutil.disk_usage("/")
        stats = [("Профиль", len(all_names.intersection(self.installed)), len(all_names), ""),
                 ("Свободно на диске", disk.free/2**30, disk.total/2**30, " ГиБ")]
        ram = {}
        for row in Path("/proc/meminfo").read_text().splitlines():
            if row.startswith(("MemTotal:", "MemAvailable:")):
                ram[row.split(":")[0]] = int(row.split()[1])/2**20
        stats.append(("Доступно памяти", ram["MemAvailable"], ram["MemTotal"], " ГиБ"))
        for title, count, total, unit in stats:
            card = box(True, 8)
            card.add_css_class("card")
            card.append(label(title, "muted"))
            card.append(label(f"{count:.1f}{unit}" if unit else f"{count} / {total}", "title"))
            card.append(Gtk.ProgressBar(fraction=count/total))
            cards.append(card)
        self.body.append(cards)
        self.body.append(label("Быстрый запуск", "title"))

    def render(self):
        while child := self.body.get_first_child():
            self.body.remove(child)
        q = self.search.get_text().strip().casefold()
        page = "Поиск" if q else self.current
        self.heading.set_text(page)
        for key, b in self.buttons.items():
            (b.add_css_class if key == page else b.remove_css_class)("active")
        if not self.groups:
            return
        if page == "Обзор":
            self.overview()
        if page in ("Обзор", "Программы", "Поиск"):
            grid = Gtk.Grid(column_spacing=12, row_spacing=12, column_homogeneous=True)
            num = 0
            for name, appid, package in CATALOG:
                if q not in (name + " " + package).casefold():
                    continue
                info = GioUnix.DesktopAppInfo.new_from_filename("/usr/share/applications/" + appid + ".desktop")
                if not info:
                    continue
                tile = button("", lambda i=info, n=name: self.launch(i, n))
                content = box()
                content.append(Gtk.Image(gicon=info.get_icon(), pixel_size=38))
                details = box(True, 2)
                details.append(label(name))
                details.append(label(self.installed.get(package, "Открыть"), "muted"))
                content.append(details)
                tile.set_child(content)
                grid.attach(tile, num % 3, num // 3, 1, 1)
                num += 1
                if page == "Обзор" and num == 9:
                    break
            if num:
                self.body.append(grid)
        if page in ("Пакеты", "Поиск"):
            for group, names in self.groups.items():
                for name in names:
                    if q in (name + " " + group).casefold():
                        row = box()
                        row.append(label(name, "green", True))
                        row.append(label(group, "muted"))
                        row.append(label(self.installed.get(name, "Не установлен")))
                        self.body.append(row)
        if page in ("Команды", "Поиск"):
            for action, title in (("status", "Состояние профиля"), ("plan", "План изменений"),
                                  ("doctor", "Диагностика"), ("benchmark", "Скорость поиска"),
                                  ("update --online", "Доступность репозиториев")):
                command = "fronctl " + action
                if q not in (command + " " + title).casefold():
                    continue
                row = box()
                row.append(label(title, "", True))
                row.append(label(command, "green"))
                row.append(button("Копировать", lambda c=command: self.copy(c)))
                self.body.append(row)
        if not self.body.get_first_child():
            self.body.append(label("Совпадений нет", "muted"))

    def copy(self, command):
        self.window.get_clipboard().set(command)
        self.stamp.set_text("Скопировано")


def activate(app):
    if window := app.get_active_window():
        window.present()
    else:
        Panel()


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Run in a user session")
    APP.connect("activate", activate)
    APP.run()
