"""Unprivileged workstation panel for the COSMIC lab."""
import datetime
import json
import re
import os
from pathlib import Path
import platform
import signal
import shutil
import subprocess
import threading
import tomllib
import sys
from collections import deque
import time

import gi
gi.require_version("Gtk", "4.0")
gi.require_version("Gdk", "4.0")
from gi.repository import Gdk, GioUnix, GLib, Gtk

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import monitor
import history
import catalog
import help as help_text
import highlight
import i18n
import laptop
import nav
import shortcut
import welcome
from accent import resolve as resolve_accent
from assistant import view as assistant_view
sys.path.append(str(ROOT))
from installer.recovery.update_check import CRITICAL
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
from theme import DARK_CSS, LIGHT_CSS, theme_css, apply_accent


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


def code_label(command):
    """Monospace label with shell syntax highlighting (§14.3 code blocks)."""
    widget = Gtk.Label(xalign=0, hexpand=True)
    widget.add_css_class("mono")
    widget.set_markup(highlight.highlight(command))
    widget.set_selectable(True)
    return widget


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
    return installed, groups, history.last_transaction()


class Panel:
    def __init__(self):
        self.window = Gtk.ApplicationWindow(application=APP, title="Fron Hub")
        self.window.set_default_size(1100, 710)
        keys = Gtk.EventControllerKey.new()
        keys.connect("key-pressed", self._on_key)
        self.window.add_controller(keys)
        self.lang = "ru"
        self.dark_theme = True
        self.css_provider = Gtk.CssProvider()
        self.accent = resolve_accent()
        self.css_provider.load_from_data(apply_accent(theme_css(self.dark_theme), self.accent))
        Gtk.StyleContext.add_provider_for_display(Gdk.Display.get_default(), self.css_provider, 600)
        shell = box(False, 0)
        self.window.set_child(shell)
        side = box(True, 1)
        side.set_hexpand(False)
        side.set_size_request(186, -1)
        side.add_css_class("side")
        shell.append(side)
        brand = box()
        brand.set_margin_start(12)
        brand.append(Gtk.Image(icon_name="io.ruryos.Fron", pixel_size=26))
        brand.append(label("Fron Hub", "title"))
        side.append(brand)
        side.append(label("   СИСТЕМА", "muted"))
        self.order = 4
        self.reverse = True
        self.running = False
        self.prev_proc = {}
        self.rows = []
        self.frozen = False
        self.proc_filter = ""
        self.buttons = {}
        self.current = "Обзор"
        self.samples = [deque(maxlen=60) for _ in range(3)]
        self.ticks = self.report = None
        self.busy = False
        self.notice = ""
        self.charts = []
        self.timer = None
        self.last_sample = 0
        self.welcome_shown = False
        self.history = nav.History()
        self.favorites = nav.Favorites(Path.home() / ".config" / "ruryos" / "favorites.txt")
        self.assistant = None
        self.assistant_busy = False
        self.assistant_result = None
        self.assistant_question = ""
        self.assistant_message = ""
        for name in nav.SECTIONS:
            b = button(i18n.tr(name, self.lang), lambda n=name: self.go(n))
            side.append(b)
            icons = ["computer-symbolic", "computer-symbolic", "utilities-system-monitor-symbolic", "speedometer-symbolic", "emblem-system-symbolic",
                     "view-grid-symbolic", "package-x-generic-symbolic", "applications-development-symbolic", "utilities-terminal-symbolic", "preferences-system-symbolic", "input-keyboard-symbolic", "system-run-symbolic", "document-revert-symbolic",
                     "drive-harddisk-symbolic", "emblem-documents-symbolic", "applications-multimedia-symbolic", "applications-science-symbolic", "help-browser-symbolic"]
            content = box()
            content.append(Gtk.Image(icon_name=icons[len(self.buttons)]))
            content.append(label(i18n.tr(name, self.lang), "", True))
            b.set_child(content)
            self.buttons[name] = b
        spacer = box()
        spacer.set_vexpand(True)
        side.append(spacer)
        self.stamp = label(i18n.tr("Загрузка…", self.lang), "muted")
        self.stamp.set_margin_start(10)
        side.append(self.stamp)
        self.refresh_button = button(i18n.tr("Обновить данные", self.lang), self.refresh)
        side.append(self.refresh_button)
        page = box(True, 9)
        page.add_css_class("page")
        shell.append(page)
        bar = box()
        self.heading = label(i18n.tr("Обзор", self.lang), "title", True)
        bar.append(self.heading)
        self.search = Gtk.SearchEntry(placeholder_text=i18n.tr("Найти программу или пакет", self.lang))
        self.search.set_size_request(290, -1)
        self.search.connect("search-changed", lambda _: self.render())
        bar.append(self.search)
        self.lang_button = button(i18n.tr("Язык", self.lang), self.toggle_language)
        bar.append(self.lang_button)
        self.theme_button = button(i18n.tr("Тема", self.lang), self.toggle_theme)
        bar.append(self.theme_button)
        self.back_button = button(i18n.tr("Назад", self.lang), self.go_back)
        bar.append(self.back_button)
        self.help_button = button(i18n.tr("Справка", self.lang), self.show_help)
        bar.append(self.help_button)
        page.append(bar)
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        self.body = box(True, 7)
        scroll.set_child(self.body)
        page.append(scroll)
        self.installed, self.groups = {}, {}
        self.window.maximize()
        self.window.connect("close-request", self.close)
        self.window.present()
        self.refresh()

    def refresh(self):
        self.refresh_button.set_sensitive(False)
        self.stamp.set_text(i18n.tr("Чтение системы…", self.lang))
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
            self.stamp.set_text(i18n.tr("Ошибка чтения", self.lang))
            return
        self.installed, self.groups, self.transaction = data
        self.stamp.set_text(datetime.datetime.now().strftime("Обновлено   %H:%M:%S"))
        self.render()
        if not self.welcome_shown and welcome.should_show():
            self.welcome_shown = True
            self.show_welcome()

    def go(self, name):
        self.history.visit(name)
        self.current = name
        self.search.set_text("")
        self.render()
        if name == "Диагностика" and not self.report and not self.busy:
            self.check(False)

    def go_back(self):
        previous = self.history.back()
        if previous is None:
            self.stamp.set_text(i18n.tr("Нет предыдущего раздела", self.lang))
            return
        self.current = previous
        self.search.set_text("")
        self.render()

    def _on_key(self, controller, keyval, keycode, state):
        """Fron Hub keyboard shortcuts (§14.3): Ctrl+F/Q/B/L/T."""
        if not state & Gdk.ModifierType.CONTROL_MASK:
            return False
        key = (Gdk.keyval_name(keyval) or "").casefold()
        if key == "f":
            self.search.grab_focus()
            return True
        if key == "q":
            self.window.close()
            return True
        if key == "b":
            self.go_back()
            return True
        if key == "l":
            self.toggle_language()
            return True
        if key == "t":
            self.toggle_theme()
            return True
        return False

    def toggle_theme(self):
        self.dark_theme = not self.dark_theme
        self.css_provider.load_from_data(apply_accent(theme_css(self.dark_theme), self.accent))
        self.stamp.set_text(i18n.tr("Тёмная тема", self.lang) if self.dark_theme else i18n.tr("Светлая тема", self.lang))

    def toggle_language(self):
        self.lang = "en" if self.lang == "ru" else "ru"
        self.relabel()
        self.render()

    def relabel(self):
        """Обновить подписи навигации и шапки под текущий язык (§14.3)."""
        for name, b in self.buttons.items():
            content = b.get_child()
            if content is not None:
                ch = content.get_first_child()
                while ch is not None:
                    if isinstance(ch, Gtk.Label):
                        ch.set_text(i18n.tr(name, self.lang))
                    ch = ch.get_next_sibling()
        self.refresh_button.set_label(i18n.tr("Обновить данные", self.lang))
        self.lang_button.set_label(i18n.tr("Язык", self.lang))
        self.theme_button.set_label(i18n.tr("Тема", self.lang))
        self.back_button.set_label(i18n.tr("Назад", self.lang))
        self.help_button.set_label(i18n.tr("Справка", self.lang))
        self.search.set_placeholder_text(i18n.tr("Найти программу или пакет", self.lang))

    def close(self, *_):
        if self.timer:
            GLib.source_remove(self.timer)
            self.timer = None
        return False

    def plot(self, area, ctx, width, height, index):
        color = [(0.40, 0.92, 0.78), (0.50, 0.70, 1), (1, 0.74, 0.43)][index]
        ctx.set_source_rgba(1, 1, 1, 0.1)
        ctx.set_line_width(1)
        for i in range(11):
            x = i * width / 10
            ctx.move_to(x, 4)
            ctx.line_to(x, height-4)

        for i in range(5):
            y = 4 + i * (height-8)/4
            ctx.move_to(0, y)
            ctx.line_to(width, y)
        ctx.stroke()
        values = self.samples[index]
        if not values:
            return
        for i, value in enumerate(values):
            x = width * (60-len(values)+i)/59
            y = height-4 - (height-8)*value/100
            ctx.line_to(x, y)
        ctx.set_source_rgb(*color)
        ctx.set_line_width(1.6)
        ctx.stroke_preserve()
        ctx.line_to(width, height)
        ctx.line_to(width*(60-len(values))/59, height)
        ctx.set_source_rgba(*color, 0.14)
        ctx.fill()

    def tick(self):
        if not self.window.get_mapped():
            return True
        try:
            ticks, sizes = monitor.sample()
            now = time.monotonic()
            if now - self.last_sample > 2.5:
                self.ticks = None
                for history in self.samples:
                    history.clear()
            self.last_sample = now
            values = [monitor.load(self.ticks, ticks)] + [100*u/t for u, t in sizes]
            self.ticks = ticks
            if self.current == "Обзор" and not self.running and not self.frozen:
                self.running = True
                threading.Thread(target=self.process_sample, daemon=True).start()
            for i, (metric, info, area) in enumerate(self.charts):
                if values[i] is None:
                    continue
                self.samples[i].append(values[i])
                metric.set_text(f"{values[i]:.1f} %")
                if i:
                    used, total = sizes[i-1]
                    info.set_text(f"{used/2**30:.1f} из {total/2**30:.1f} ГиБ")
                area.queue_draw()
        except (OSError, KeyError, ValueError, ZeroDivisionError):
            self.stamp.set_text(i18n.tr("Данные недоступны", self.lang))
        return True

    def resources(self):
        compact = self.current == "Обзор"
        charts = box(not compact, 0 if compact else 6)
        charts.set_homogeneous(True)
        self.body.append(charts)
        for index, name in enumerate(("Процессор", "Оперативная память", "Системный диск  /")):
            card = box(True, 3)
            card.add_css_class("card")
            top = box()
            top.append(label(name, "green", True))
            info = label(f"{os.cpu_count()} логических CPU" if not index else "", "muted")
            metric = label("…", "title")
            if not compact:
                top.append(info)
            top.append(metric)
            card.append(top)
            graph = Gtk.DrawingArea(content_height=92 if compact else 106)
            graph.set_draw_func(self.plot, index)
            self.charts.append((metric, info, graph))
            card.append(graph)
            bottom = box()
            if compact:
                bottom.append(info)
            scale = label("60 с   ·   0–100%", "muted", True)
            scale.set_xalign(1)
            bottom.append(scale)
            card.append(bottom)
            charts.append(card)
        self.tick()
        self.timer = GLib.timeout_add(1000, self.tick)

    def check(self, online):
        if self.busy:
            return
        self.busy = True
        self.notice = "Проверка системы…"
        self.render()
        def worker():
            try:
                report = monitor.diagnose(online)
            except (ValueError, KeyError, TypeError, OSError, subprocess.SubprocessError):
                report = None
            GLib.idle_add(self.received, report)
        threading.Thread(target=worker, daemon=True).start()

    def received(self, report):
        self.busy = False
        self.report = report
        self.notice = "" if report else "Нет данных. Проверьте установку fronctl."
        self.render()

    def save(self):
        try:
            self.notice = "Сохранено в ~/" + monitor.export(self.report, Path.home())
        except OSError:
            self.notice = "Не удалось создать файл. Повторите через секунду."
        self.render()

    def diagnostics(self):
        row = box()
        row.append(button(i18n.tr("Проверить систему", self.lang), lambda: self.check(False)))
        row.append(button(i18n.tr("Проверить зеркала и новости", self.lang), lambda: self.check(True)))
        if self.report and not self.busy:
            row.append(button(i18n.tr("Сохранить отчёт", self.lang), self.save))
        row.set_sensitive(not self.busy)
        self.body.append(row)
        if self.notice:
            self.body.append(label(self.notice, "muted"))
        if self.busy or not self.report:
            return
        checks = self.report["checks"]
        mode = "Сеть и система" if self.report["mode"] == "online" else "Локальная проверка"
        self.body.append(label(mode + "   ·   " + self.report["time"][11:19] +
                               "   ·   Обновления не устанавливаются", "muted"))
        cards = box()
        cards.set_homogeneous(True)
        states = {False: ("Требуют внимания", "bad"), None: ("Нет данных", "warn"), True: ("В норме", "green")}
        for key in (True, False, None):
            title, style = states[key]
            card = box()
            card.add_css_class("card")
            card.append(label(title, "muted", True))
            card.append(label(str(list(checks.values()).count(key)), style))
            cards.append(card)
        self.body.append(cards)
        for key, (title, style) in states.items():
            for field, value in checks.items():
                if value is key:
                    row = box()
                    row.append(label(monitor.CHECKS[field], "", True))
                    row.append(label(title, style))
                    self.body.append(row)

    def launch(self, info, name):
        try:
            context = self.window.get_display().get_app_launch_context()
            context.unsetenv("GSK_RENDERER")
            info.launch([], context)
            self.stamp.set_text(i18n.tr("Запуск · ", self.lang) + name)
        except GLib.Error:
            self.stamp.set_text(i18n.tr("Ошибка запуска", self.lang))

    def process_sample(self):
        try:
            import psutil
            now = time.monotonic()
            fresh, rows = {}, []
            for proc in psutil.process_iter():
                try:
                    with proc.oneshot():
                        key = (proc.pid, proc.create_time())
                        times = proc.cpu_times()
                        total = times.user + times.system
                        fresh[key] = (now, total)
                        last = self.prev_proc.get(key)
                        percent = max(0, (total-last[1])*100/(now-last[0])) if last else 0
                        rows.append((proc.pid, proc.name()[:25], proc.status(),
                                     proc.num_threads(), proc.memory_info().rss, percent, key[1]))
                except (psutil.Error, OSError):
                    continue
            self.prev_proc = fresh
            ram = psutil.swap_memory()
            avg = "  ".join(f"{n:.2f}" for n in os.getloadavg())
            minutes = int((time.time()-psutil.boot_time())/60)
            summary = (f"Процессы {len(rows)}   │   Потоки {sum(r[3] for r in rows)}"
                       f"   │   Load avg {avg}   │   Swap {ram.used/2**20:.0f} / {ram.total/2**20:.0f} МиБ"
                       f"   │   Uptime {minutes//60} ч {minutes%60:02} мин")
        except (ImportError, OSError, ValueError):
            rows, summary = [], "Недоступно · проверьте python-psutil и /proc"
        GLib.idle_add(self.show_processes, rows, summary)

    def show_processes(self, rows, summary):
        self.running = False
        if self.frozen:
            return
        self.rows = rows
        self.summary_text = summary
        if self.current == "Обзор" and not self.search.get_text():
            self.summary.set_text(summary)
            self.sort_processes()

    def sort_processes(self, index=None):
        if index is not None:
            self.reverse = not self.reverse if index == self.order else index in (3, 4, 5)
            self.order = index
        for i, (head, name) in enumerate(self.headers):
            arrow = "  ▼" if self.reverse else "  ▲"
            head.set_label(name + (arrow if i == self.order else ""))
        query = self.proc_filter.casefold()
        rows = sorted((r for r in self.rows if query in r[1].casefold() or query in str(r[0])),
                      key=lambda row: row[self.order], reverse=self.reverse)
        self.counter.set_text(f"{min(len(rows), len(self.cells))} из {len(rows)}")
        self.visible_rows = rows[:len(self.cells)]
        for i, cells in enumerate(self.cells):
            cells[0].get_parent().set_sensitive(i < len(rows))
            values = [""] * 6
            if i < len(rows):
                pid, name, state, threads, rss, percent, born = rows[i]
                values = [str(pid), name, state, str(threads), f"{rss/2**20:.1f}", f"{percent:.1f}"]
            for widget, value in zip(cells, values):
                if widget.get_text() != value:
                    widget.set_text(value)
            if i < len(rows) and rows[i][5] >= 10:
                cells[5].add_css_class("hot")
            else:
                cells[5].remove_css_class("hot")

    def inspect_row(self, index):
        if index >= len(self.visible_rows):
            return
        import psutil
        pid, name, state, threads, rss, cpu, born = self.visible_rows[index]
        dialog = Gtk.Window(title=f"{name} · PID {pid}", transient_for=self.window, modal=True)
        panel = box(True)
        for side in ("top", "bottom", "start", "end"):
            getattr(panel, "set_margin_" + side)(18)
        dialog.set_child(panel)
        panel.append(label(f"{name}   ·   PID {pid}   ·   {state}", "green"))
        panel.append(label(f"CPU {cpu:.1f}%    RSS {rss/2**20:.1f} МиБ    Потоки {threads}", "mono"))
        panel.append(label(i18n.tr("Запуск ", self.lang) + time.strftime("%d.%m.%Y %H:%M:%S", time.localtime(born))))
        message = label("SIGTERM может привести к потере несохранённых данных.")
        panel.append(message)
        actions = box()
        panel.append(actions)
        actions.append(button(i18n.tr("Закрыть", self.lang), dialog.close))

        def verify():
            proc = psutil.Process(pid)
            if (not os.getuid() or pid in (1, os.getpid()) or proc.create_time() != born
                    or proc.name()[:25] != name or set(proc.uids()) != {os.getuid()}):
                raise PermissionError

        def terminate():
            send.set_sensitive(False)
            try:
                fd = os.pidfd_open(pid)
                try:
                    verify()
                    signal.pidfd_send_signal(fd, signal.SIGTERM)
                finally:
                    os.close(fd)
                message.set_text("SIGTERM отправлен. Проверьте состояние в таблице.")
            except (OSError, psutil.Error):
                message.set_text(i18n.tr("Сигнал не отправлен. Процесс изменился или недоступен.", self.lang))

        send = button(i18n.tr("Завершить (SIGTERM)", self.lang), terminate)
        actions.append(send)
        try:
            verify()
        except (OSError, psutil.Error):
            send.set_sensitive(False)
            message.set_text(i18n.tr("Завершение недоступно для этого процесса.", self.lang))
        dialog.present()

    def filter_rows(self, entry):
        self.proc_filter = entry.get_text().strip()
        self.sort_processes()

    def pause_rows(self, toggle):
        self.frozen = toggle.get_active()
        toggle.set_label(i18n.tr("Продолжить", self.lang) if self.frozen else i18n.tr("Пауза", self.lang))

    def overview(self):
        info = box()
        info.add_css_class("section")
        info.append(label("CachyOS Linux", "green"))
        info.append(label(platform.release() + "   /   COSMIC", "mono", True))
        names = set().union(*self.groups.values())
        info.append(label(f"Профиль {len(names.intersection(self.installed))}/{len(names)}    ·    Пакеты {len(self.installed)}"))
        self.body.append(info)
        self.summary = label(getattr(self, "summary_text", "Чтение процессов…"), "mono")
        self.summary.add_css_class("strip")
        self.resources()
        self.body.append(self.summary)
        tools = box()
        tools.append(label(i18n.tr("Процессы", self.lang), "green"))
        self.counter = label("", "muted", True)
        tools.append(self.counter)
        entry = Gtk.Entry(placeholder_text=i18n.tr("Имя процесса или PID", self.lang), text=self.proc_filter)
        entry.set_width_chars(23)
        entry.connect("changed", self.filter_rows)
        tools.append(entry)
        toggle = Gtk.ToggleButton(active=self.frozen, label="Продолжить" if self.frozen else "Пауза")
        toggle.connect("toggled", self.pause_rows)
        tools.append(toggle)
        self.body.append(tools)
        table = Gtk.Grid(column_spacing=1, hexpand=True)
        table.add_css_class("table")
        self.headers, self.cells = [], []
        for i, title in enumerate(("PID", "Процесс", "Состояние", "Потоки", "RSS, МиБ", "CPU, %")):
            head = button(title, lambda n=i: self.sort_processes(n))
            head.set_hexpand(i == 1)
            if i == 5:
                head.set_tooltip_text("100 % соответствует одному логическому процессору")
            table.attach(head, i, 0, 1, 1)
            self.headers.append((head, title))
        for r in range(25):
            cells = []
            for i in range(6):
                cell = label("", "mono")
                if i == 4:
                    cell.add_css_class("memory")
                cell.set_xalign(0 if i in (1, 2) else 1)
                cell.set_size_request((78, 200, 150, 100, 120, 110)[i], 24)
                if r % 2 == 0:
                    cell.add_css_class("even")
                cell.set_margin_end(3)
                if i == 0:
                    select = button("", lambda n=r: self.inspect_row(n))
                    select.set_child(cell)
                    select.set_tooltip_text("Сведения и завершение процесса")
                    table.attach(select, i, r+1, 1, 1)
                else:
                    table.attach(cell, i, r+1, 1, 1)
                cells.append(cell)
            self.cells.append(cells)
        self.sort_processes()
        self.body.append(table)

    def snapshots(self):
        heading = box()
        heading.append(label("Snapper   /   root", "green", True))
        heading.append(label(f"Свободно на /   {shutil.disk_usage('/').free / 2**30:.1f} ГиБ", "mono"))
        self.body.append(heading)
        self.body.append(label(i18n.tr("Снимок корневого подтома Btrfs не заменяет резервную копию личных файлов.", self.lang)))
        self.body.append(label(i18n.tr("Для новых снимков действует очистка Snapper по количеству (number).", self.lang), "muted"))
        bar = box()
        self.body.append(bar)
        for verb, text in (("list", "Показать снимки"), ("create", "Создать снимок…")):
            action = button(text, lambda v=verb: self.run_snapshot(v))
            action.set_sensitive(not getattr(self, "snapshot_busy", False))
            bar.append(action)
        self.body.append(label(getattr(self, "snapshot_message", "Подтвердите выбранное действие в окне Polkit."), "green"))
        rows = getattr(self, "snapshot_rows", None)
        if rows is None:
            return
        self.body.append(label(f"Всего снимков   {len(rows)}     ·     Сначала новые", "muted"))
        for index, values in enumerate([("Номер", "Дата и время", "Тип", "Очистка")] + [
                (str(r["number"]), r["date"], r["type"], r["cleanup"] or "—")
                for r in reversed(rows)]):
            row = box()
            if index % 2 == 0:
                row.add_css_class("section")
            for value, width in zip(values, (100, 290, 150, 140)):
                cell = label(value, "mono" if index else "green")
                cell.set_size_request(width, -1)
                row.append(cell)
            self.body.append(row)

    def run_snapshot(self, verb, preparation=False):
        if getattr(self, "snapshot_busy", False):
            return
        self.snapshot_busy = True
        self.snapshot_message = "Ожидание Polkit и Snapper…"
        self.snapshot_rows = None
        if preparation:
            self.preparation = self.snapshot_message
        self.render()

        def done(message, rows):
            self.snapshot_busy = False
            self.snapshot_message = time.strftime("%H:%M:%S   ·   ") + message
            self.snapshot_rows = rows
            if preparation:
                self.preparation = self.snapshot_message
            if self.current in ("Снимки", "Пакеты") and not self.search.get_text():
                self.render()

        def worker():
            rows = None
            try:
                result = subprocess.run(
                    ["/usr/bin/pkexec", "--disable-internal-agent",
                     "/usr/local/libexec/fron-snapshots", verb],
                    capture_output=True, timeout=180)
                if result.returncode == 126:
                    message = "Действие отменено."
                elif result.returncode == 127:
                    message = "Нет авторизации. Проверьте агент Polkit и установку помощника."
                elif result.returncode:
                    message = "Состояние не подтверждено. Запросите список перед повтором."
                else:
                    data = json.loads(result.stdout)
                    rows = data["rows"]
                    message = f"Создан снимок №{data['created']}" if data["created"] else "Список обновлён"
                    if rows is None:
                        message += " · список недоступен"
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
                message = "Нет ответа помощника. Проверьте список перед повтором."
            GLib.idle_add(done, message, rows)
        threading.Thread(target=worker, daemon=True).start()

    def services(self):
        bar = box()
        user = Gtk.CheckButton(label="Мои службы", active=getattr(self, "user_scope", True))
        failed = Gtk.CheckButton(label="Только сбои")
        query = Gtk.Entry(placeholder_text=i18n.tr("Имя или описание службы", self.lang), hexpand=True)
        status = label("", "mono")
        result = label("", "green")
        listing = box(True, 2)
        entries = {}
        progress = [False]

        def draw(*_):
            while child := listing.get_first_child():
                listing.remove(child)
            q = query.get_text().strip().casefold()
            errors = sum(item["active"] == "failed" for item in entries.values())
            active = sum(item["active"] == "active" for item in entries.values())
            found = 0
            for name, item in sorted(entries.items(), key=lambda pair: (
                    pair[1]["active"] != "failed", pair[1]["active"] != "active", pair[0])):
                if failed.get_active() and item["active"] != "failed":
                    continue
                if q not in (name + " " + item["description"]).casefold():
                    continue
                found += 1
                row = box()
                title = button(name, lambda n=name: details(n))
                title.set_hexpand(True)
                title.set_tooltip_text(item["description"] or name)
                row.append(title)
                for key, width in (("active", 105), ("sub", 112), ("state", 130)):
                    cell = label(item[key], "mono")
                    cell.set_size_request(width, -1)
                    if item[key] == "failed":
                        cell.add_css_class("hot")
                    elif item[key] == "active":
                        cell.add_css_class("green")
                    row.append(cell)
                listing.append(row)
            scope = "Пользователь" if user.get_active() else "Система · только чтение"
            status.set_text(f"{scope}   │   Всего {len(entries)}   │   Активны {active}   │   Сбои {errors}   │   Найдено {found}")

        def details(name):
            item = entries[name]
            window = Gtk.Window(title="Служба systemd", modal=True, transient_for=self.window)
            panel = box(True)
            for side in ("top", "bottom", "start", "end"):
                getattr(panel, "set_margin_" + side)(18)
            window.set_child(panel)
            panel.append(label(name, "green"))
            desc = label(item["description"] or "Описание отсутствует")
            desc.set_wrap(True)
            desc.set_max_width_chars(72)
            panel.append(desc)
            panel.append(label("   /   ".join(item[k] for k in ("active", "sub", "state")), "mono"))
            actions = box()
            actions.append(button(i18n.tr("Закрыть", self.lang), window.close))
            own = Path("/proc/self/cgroup").read_text().strip().split("/")
            if (user.get_active() and name not in own and not progress[0]
                    and re.fullmatch(r"[a-zA-Z0-9_:][a-zA-Z0-9_:@.-]*\.service", name)
                    and not name.endswith("@.service")):
                panel.append(label(i18n.tr("Действие затронет текущий сеанс. Автозапуск не изменится.", self.lang)))
                def apply(verb):
                    window.destroy()
                    load(verb, name)
                running = item["active"] == "active"
                for verb, text in (("start", "Запустить"), ("restart", "Перезапустить"), ("stop", "Остановить")):
                    if (verb == "start") == running:
                        continue
                    if verb != "stop" and item["state"].startswith("masked"):
                        continue
                    actions.append(button(text, lambda v=verb: apply(v)))
            else:
                panel.append(label(i18n.tr("Доступен только просмотр.", self.lang), "muted"))
            panel.append(actions)
            window.present()

        def load(verb=None, name=None):
            if progress[0]:
                return
            progress[0] = True
            self.user_scope = local = user.get_active()
            bar.set_sensitive(False)
            listing.set_sensitive(False)
            result.set_text(i18n.tr("Запрос к systemd…", self.lang))
            base = ["/usr/bin/systemctl", "--no-pager", "--no-ask-password",
                    "--user" if local else "--system"]

            def done(data, message):
                progress[0] = False
                entries.clear()
                entries.update(data)
                bar.set_sensitive(True)
                listing.set_sensitive(True)
                result.set_text(message)
                draw()

            def worker():
                message = ""
                data = {}
                try:
                    if verb:
                        if not local or verb not in ("start", "stop", "restart"):
                            raise ValueError
                        code = subprocess.run(base + [verb, "--", name], capture_output=True, timeout=30).returncode
                        message = f"{name} · {verb} · " + ("выполнено" if not code else f"ошибка {code}")
                    def read_units(cmd):
                        args = base + [cmd, "--type=service", "--output=json"]
                        if cmd == "list-units":
                            args.append("--all")
                        return json.loads(subprocess.check_output(args, timeout=12, stderr=subprocess.PIPE))
                    loaded = read_units("list-units")
                    files = read_units("list-unit-files")
                    for unit in loaded:
                        data[unit["unit"]] = dict(unit, state="—")
                    for file in files:
                        data.setdefault(file["unit_file"], dict(active="inactive", sub="—",
                                        description=""))["state"] = file["state"]
                    if name in data:
                        message += " · " + data[name]["active"]
                except subprocess.TimeoutExpired:
                    message = "Истекло время ожидания. Обновите список для проверки состояния."
                except (OSError, ValueError, KeyError, subprocess.SubprocessError):
                    message = "Не удалось получить состояние systemd. Повторите запрос."
                    data.clear()
                GLib.idle_add(done, data, message)
            threading.Thread(target=worker, daemon=True).start()

        user.connect("toggled", lambda _: load())
        failed.connect("toggled", draw)
        query.connect("changed", draw)
        for widget in (user, failed, query, button(i18n.tr("Обновить список", self.lang), load)):
            bar.append(widget)
        for widget in (bar, status, result, label(i18n.tr("Служба   /   Состояние   /   Подсостояние   /   Файл юнита", self.lang), "muted"), listing):
            self.body.append(widget)
        load()

    def check_updates(self):
        self.updating = True
        self.update_text = "Синхронизация отдельной базы пакетов…"
        self.preparation = ""
        self.review = {}
        self.review_filter = ""
        self.review_group = 0
        self.render()
        profile = set().union(*self.groups.values())

        def worker():
            try:
                result = subprocess.run(["/usr/bin/checkupdates", "--nocolor"],
                                        capture_output=True, text=True, errors="replace", timeout=120)
                lines = result.stdout.strip().splitlines()
                if result.returncode == 2:
                    text = "Обновлений в репозиториях нет"
                elif result.returncode == 0 and lines:
                    review = monitor.review_updates(lines, CRITICAL, profile)
                    text = f"Доступно обновлений: {len(lines)}"
                    GLib.idle_add(self.updates_ready, text, review)
                    return
                else:
                    text = f"Ошибка checkupdates ({result.returncode}). Проверьте сеть и зеркала."
            except ValueError:
                text = "Не удалось разобрать список обновлений"
            except subprocess.TimeoutExpired:
                text = "Проверка превысила 120 секунд"
            except OSError:
                text = "Не удалось запустить checkupdates из pacman-contrib"
            GLib.idle_add(self.updates_ready, text)

        threading.Thread(target=worker, daemon=True).start()

    def updates_ready(self, text, review=None):
        self.updating = False
        self.review = review or {}
        self.update_text = time.strftime("%H:%M:%S   ·   ") + text
        if self.current == "Пакеты" and not self.search.get_text():
            self.render()

    def filter_updates(self, *_):
        self.review_filter = self.update_filter.get_text()
        self.review_group = self.group_filter.get_selected()
        groups = list(self.review.values())
        if self.review_group:
            groups = [groups[self.review_group - 1]]
        query = self.review_filter.strip().casefold()
        matches = [line for group in groups for line in group if query in line.casefold()]
        self.update_output.set_text(chr(10).join([f"Показано: {len(matches)}", *matches]))

    def upgrade(self):
        try:
            subprocess.Popen(["/usr/bin/ghostty", "--wait-after-command=true", "-e",
                              "/usr/bin/pkexec", "--disable-internal-agent",
                              "/usr/local/libexec/fron-upgrade", "full"])
            self.preparation = "Проверьте результат в терминале и повторите проверку обновлений."
            self.review = {}
            self.update_text = self.preparation
        except OSError:
            self.preparation = "Не удалось открыть Ghostty."
        self.render()

    def request_history(self):
        self.history_pending = True
        self.history_notice = "Ожидание Polkit…"
        self.render()

        def done(data, notice):
            self.history_pending = False
            self.history_notice = notice
            self.transaction = data
            if self.current == "Пакеты" and not self.search.get_text():
                self.render()

        def worker():
            try:
                result = subprocess.run(["/usr/bin/pkexec", "--disable-internal-agent",
                                         "/usr/local/libexec/fron-history", "last"],
                                        capture_output=True, timeout=120)
                data = json.loads(result.stdout) if not result.returncode else None
                notice = "" if data else "История недоступна или запрос отменён."
            except (OSError, ValueError, subprocess.TimeoutExpired):
                data, notice = None, "Нет ответа помощника."
            GLib.idle_add(done, data, notice)
        threading.Thread(target=worker, daemon=True).start()

    def history(self):
        data = self.transaction
        if not data:
            return
        names = {"upgraded": "Обновлено", "installed": "Установлено", "removed": "Удалено",
                 "downgraded": "Понижено", "reinstalled": "Переустановлено"}
        changes = data["changes"]
        counts = {key: sum(op == key for op, _, _ in changes) for key in names}
        state = "завершена" if data["done"] else "нет отметки о завершении"
        self.body.append(label(f"Транзакция pacman   ·   {data['time']}   ·   {state}", "green" if data["done"] else "hot"))
        summary = "    │    ".join(f"{names[k]}   {n}" for k, n in counts.items() if n)
        self.body.append(label(summary, "mono"))
        running = platform.release()
        ready = (Path("/usr/lib/modules") / running / "modules.dep").is_file()
        line = f"Активное ядро   {running}"
        if not ready or Path("/run/reboot-required").exists():
            line += "    ·    Требуется перезагрузка"
        self.body.append(label(line, "muted" if ready else "hot"))
        query = Gtk.Entry(placeholder_text=i18n.tr("Поиск по истории последней транзакции", self.lang))
        self.body.append(query)
        output = label("", "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

        def filter_history(entry):
            q = entry.get_text().strip().casefold()
            rows = [f"{names[op]:<17} {name:<30} {versions}"
                    for op, name, versions in sorted(changes, key=lambda item: (item[1] not in CRITICAL, item[1]))
                    if q in (name + " " + versions).casefold()]
            output.set_text(chr(10).join(rows) or "Нет совпадений")
        query.connect("changed", filter_history)
        filter_history(query)

    def package_review(self):
        controls = box()
        busy = getattr(self, "updating", False) or getattr(self, "snapshot_busy", False)
        check = button(i18n.tr("Проверить обновления", self.lang), self.check_updates)
        check.set_sensitive(not busy)
        controls.append(check)
        controls.append(label(getattr(self, "update_text", "Репозитории pacman · без установки"), "mono", True))
        self.body.append(controls)
        if not getattr(self, "review", None):
            if Path("/usr/local/libexec/fron-history").is_file():
                action = button(i18n.tr("История pacman…", self.lang), self.request_history)
                action.set_sensitive(not busy and not getattr(self, "history_pending", False))
                controls.append(action)
                if getattr(self, "history_notice", ""):
                    self.body.append(label(self.history_notice, "muted"))
            if not busy:
                self.history()
            return
        create = button(i18n.tr("Только снимок…", self.lang), lambda: self.run_snapshot("create", True))
        create.set_sensitive(not busy)
        controls.append(create)
        upgrade = button(i18n.tr("Обновить систему…", self.lang), self.upgrade)
        upgrade.set_sensitive(not busy and Path("/usr/local/libexec/fron-upgrade").is_file())
        controls.append(upgrade)
        if self.preparation:
            self.body.append(label(self.preparation, "green"))
        summary = box()
        for name, items in self.review.items():
            summary.append(label(f"{name}   {len(items)}", "mono", True))
        summary.append(label(f"Свободно на /   {shutil.disk_usage('/').free / 2**30:.1f} ГиБ", "mono"))
        self.body.append(summary)
        if self.review["Важные"]:
            self.body.append(label(i18n.tr("Затронуты системные компоненты. Проверьте новости Arch и CachyOS перед обновлением.", self.lang), "hot"))
        self.body.append(label(i18n.tr("Полное обновление создаст новый снимок / и запросит подтверждение pacman. Фильтр влияет только на список.", self.lang), "muted"))
        bar = box()
        self.group_filter = Gtk.DropDown.new_from_strings(["Все пакеты", *self.review])
        self.group_filter.set_selected(self.review_group)
        self.update_filter = Gtk.Entry(placeholder_text=i18n.tr("Пакет или версия", self.lang), text=self.review_filter, hexpand=True)
        bar.append(self.group_filter)
        bar.append(self.update_filter)
        self.body.append(bar)
        self.update_output = label("", "mono")
        self.update_output.set_selectable(True)
        self.update_output.set_wrap(True)
        self.update_filter.connect("changed", self.filter_updates)
        self.group_filter.connect("notify::selected", self.filter_updates)
        self.filter_updates()
        self.body.append(self.update_output)

    def run_power(self, verb, profile=None):
        if getattr(self, "power_busy", False):
            return
        self.power_busy = True
        self.power_message = "Ожидание Polkit…"
        self.render()

        def done(message, profile_name):
            self.power_busy = False
            self.power_message = time.strftime("%H:%M:%S   ·   ") + message
            if profile_name:
                self.power_profile = profile_name
            if self.current == "Управление" and not self.search.get_text():
                self.render()

        def worker():
            argv = ["/usr/bin/pkexec", "--disable-internal-agent",
                    "/usr/local/libexec/fron-power", verb]
            if profile:
                argv.append(profile)
            message, name = "Нет ответа помощника.", None
            try:
                result = subprocess.run(argv, capture_output=True, timeout=60)
                if result.returncode == 126:
                    message = "Действие отменено."
                elif result.returncode == 127:
                    message = "Нет авторизации. Проверьте агент Polkit и установку помощника."
                elif result.returncode:
                    message = "Профиль не подтверждён."
                else:
                    name = json.loads(result.stdout)["profile"]
                    message = f"Профиль: {name}"
            except (OSError, subprocess.TimeoutExpired, ValueError, KeyError):
                message = "Нет ответа помощника."
                name = None
            GLib.idle_add(done, message, name)
        threading.Thread(target=worker, daemon=True).start()

    def management_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Управление системой", self.lang), "green", True))
        header.append(label(i18n.tr("Действия §14.5; системные операции выполняются через Polkit.", self.lang), "muted"))
        self.body.append(header)
        self.body.append(label(i18n.tr("Профиль питания", self.lang), "green", True))
        profile_row = box()
        for display, ident in (("Eco", "power-saver"), ("Balanced", "balanced"), ("Performance", "performance")):
            action = button(display, lambda i=ident: self.run_power("set", i))
            action.set_sensitive(not getattr(self, "power_busy", False))
            profile_row.append(action)
        refresh = button(i18n.tr("Показать", self.lang), lambda: self.run_power("get"))
        refresh.set_sensitive(not getattr(self, "power_busy", False))
        profile_row.append(refresh)
        self.body.append(profile_row)
        status = getattr(self, "power_message", "Измените профиль питания; действие подтверждается в Polkit.")
        self.body.append(label(status, "green"))
        self.body.append(label(i18n.tr("Быстрые действия", self.lang), "green", True))
        quick = box()
        for caption, target in (("Создать снимок…", "Снимки"), ("Проверить обновления", "Пакеты"),
                                ("Диагностика", "Диагностика"), ("Службы", "Службы")):
            quick.append(button(caption, lambda t=target: self.go(t)))
        self.body.append(quick)
        self.body.append(label(i18n.tr("Остальные действия описаны ниже; установка/удаление и восстановление выполняются через fronctl.", self.lang), "muted"))
        text = catalog.format_management(self.search.get_text().strip(), self.lang)
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def hotkeys_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Горячие клавиши", self.lang), "green", True))
        header.append(label(i18n.tr("Сочетания mpv §10.4 и приложений по умолчанию.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_hotkeys(self.search.get_text().strip(), self.lang)
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def performance_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Производительность", self.lang), "green", True))
        header.append(label(i18n.tr("Профили питания и планировщики §6.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_performance(self.search.get_text().strip(), self.lang)
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def development_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Разработка", self.lang), "green", True))
        header.append(label(i18n.tr("Языки, базы данных, контейнеры и сетевые инструменты §12.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_development(self.search.get_text().strip(), self.lang)
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def laptop_page(self):
        """Раздел «Мой ноутбук» §14.4: оборудование, драйверы, ограничения."""
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Мой ноутбук", self.lang), "green", True))
        header.append(label(i18n.tr("Оборудование, драйверы и ограничения §14.4.", self.lang), "muted"))
        self.body.append(header)
        data = laptop.report()

        def row(title, value):
            panel = box()
            panel.add_css_class("card")
            panel.append(label(i18n.tr(title, self.lang), "muted"))
            panel.append(label(value, "mono"))
            self.body.append(panel)

        if data["model"]:
            row("Модель", data["model"])
        if data["cpu"]:
            row("Процессор", data["cpu"])
        if data["ram_gib"] is not None:
            row("Память", str(data["ram_gib"]) + " ГиБ")
        for name, driver in data["gpus"]:
            row("Графика", name + " · драйвер " + driver)
        for kind, temp in data["temperatures"]:
            row("Температура", kind + " · " + str(temp) + " °C")
        bat = data["battery"]
        if bat:
            parts = ["ёмкость " + str(bat["capacity"]) + "%", "статус " + str(bat["status"])]
            if bat["cycles"]:
                parts.append("циклов " + str(bat["cycles"]))
            if bat["health"] is not None:
                parts.append("здоровье " + str(bat["health"]) + "%")
            row("Аккумулятор", " · ".join(parts))
        for iface, driver, up in data["wifi"]:
            row("Wi-Fi", iface + " · драйвер " + driver + " · " +
                i18n.tr("подключено" if up else "не подключено", self.lang))
        row("MUX", i18n.tr("не обнаружен" if not data["mux"]["detected"] else "обнаружен", self.lang))
        notes = box()
        notes.add_css_class("section")
        notes.append(label(i18n.tr("Известные ограничения", self.lang), "warn", True))
        self.body.append(notes)
        for note in data["notes"]:
            self.body.append(label("• " + note, "muted"))

    def disks_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Диски", self.lang), "green", True))
        header.append(label(i18n.tr("Файловые системы, тома и внешние устройства §7.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_disks(self.search.get_text().strip(), self.lang)
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def multimedia_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Мультимедиа", self.lang), "green", True))
        header.append(label(i18n.tr("Профили mpv, скрипты, шейдеры и кодеки §10.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_multimedia(self.search.get_text().strip(), self.lang)
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def wiki_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label("Wiki", "green", True))
        header.append(label(i18n.tr("Офлайн-база знаний: основные источники документации §27.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_wiki(self.search.get_text().strip())
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def experimental_page(self):
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Экспериментальные технологии", self.lang), "green", True))
        header.append(label(i18n.tr("Каталог §17: описание, установка, удаление и ограничения.", self.lang), "muted"))
        self.body.append(header)
        text = catalog.format_reserve(self.search.get_text().strip())
        if not text:
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))
            return
        output = label(text, "mono")
        output.set_selectable(True)
        output.set_wrap(True)
        self.body.append(output)

    def assistant_page(self):
        if self.assistant is None:
            try:
                from assistant.engine import Assistant
                self.assistant = Assistant(ROOT)
            except Exception as exc:
                self.body.append(label(i18n.tr("Помощник недоступен: ", self.lang) + type(exc).__name__, "bad"))
                return
        config = self.assistant.config
        header = box()
        header.add_css_class("section")
        header.append(label(i18n.tr("Помощник", self.lang), "green", True))
        header.append(label("AI только читает данные и предлагает команды; Fron Hub не исполняет их автоматически.", "muted"))
        self.body.append(header)
        self.body.append(label(assistant_view.status(config, self.lang), "mono"))
        settings = box()
        mode_choices = assistant_view.modes(self.lang)
        mode_drop = Gtk.DropDown.new_from_strings([title for _, title in mode_choices])
        keys = [key for key, _ in mode_choices]
        mode_drop.set_selected(keys.index(config.get("mode", "disabled")) if config.get("mode") in keys else 0)
        provider_choices = assistant_view.providers()
        provider_ids = [key for key, _ in provider_choices]
        provider_drop = Gtk.DropDown.new_from_strings([title for _, title in provider_choices])
        provider_drop.set_selected(provider_ids.index(config["provider"]) if config.get("provider") in provider_ids else 0)
        model_entry = Gtk.Entry(placeholder_text=i18n.tr("Модель (например, llama3 или gpt-4o-mini)", self.lang),
                                text=config.get("model", ""), hexpand=True)

        def save_settings():
            mode = keys[mode_drop.get_selected()]
            provider = provider_ids[provider_drop.get_selected()]
            try:
                assistant_view.update_settings(self.assistant, mode, provider, model_entry.get_text())
                self.assistant_message = "Настройки сохранены"
                self.assistant_result = None
            except (OSError, ValueError) as exc:
                self.assistant_message = "Ошибка настроек: " + str(exc)
            self.render()

        settings.append(label(i18n.tr("Режим", self.lang), "muted"))
        settings.append(mode_drop)
        settings.append(label(i18n.tr("Провайдер", self.lang), "muted"))
        settings.append(provider_drop)
        settings.append(model_entry)
        settings.append(button(i18n.tr("Применить", self.lang), save_settings))
        self.body.append(settings)
        if self.assistant_message:
            self.body.append(label(self.assistant_message, "muted"))
        consents = config.get("privacy", {})
        consent_row = box()
        for key, title in assistant_view.consent_labels(self.lang):
            check = Gtk.CheckButton(label=title)
            check.set_active(bool(consents.get(key)))

            def consent_toggled(btn, consent=key):
                try:
                    self.assistant.set_consent(consent, btn.get_active())
                    self.assistant_message = "Согласие обновлено"
                except (OSError, ValueError) as exc:
                    self.assistant_message = "Ошибка сохранения согласия: " + str(exc)
                self.render()

            check.connect("toggled", consent_toggled)
            consent_row.append(check)
        self.body.append(label(i18n.tr("Согласия для удалённых API (локальные запросы их не требуют)", self.lang), "muted"))
        self.body.append(consent_row)
        ask_row = box()
        self.assistant_input = Gtk.Entry(placeholder_text=i18n.tr("Вопрос по системе или документации", self.lang),
                                         text=self.assistant_question, hexpand=True)
        self.assistant_input.connect("changed", lambda entry: setattr(self, "assistant_question", entry.get_text()))
        self.assistant_input.connect("activate", lambda _: self.ask_assistant())
        ask_row.append(self.assistant_input)
        ask_button = button(i18n.tr("Спросить", self.lang), self.ask_assistant)
        ask_button.set_sensitive(not self.assistant_busy)
        ask_row.append(ask_button)
        self.body.append(ask_row)
        if self.assistant_busy:
            self.body.append(label(i18n.tr("Подготовка ответа…", self.lang), "muted"))
            return
        if self.assistant_result is not None:
            output = label(assistant_view.format_result(self.assistant_result), "mono")
            output.set_selectable(True)
            output.set_wrap(True)
            self.body.append(output)
        else:
            self.body.append(label(i18n.tr("Задайте вопрос. В режиме «Отключён» ответ строится только по локальной документации проекта.", self.lang), "muted"))

    def ask_assistant(self):
        if self.assistant_busy or self.assistant is None:
            return
        question = self.assistant_question.strip()
        if not question:
            self.assistant_message = "Введите вопрос."
            self.render()
            return
        self.assistant_busy = True
        self.assistant_message = ""
        self.assistant_result = None
        self.render()
        assistant = self.assistant

        def worker():
            try:
                result = assistant.ask(question)
            except Exception as exc:
                result = {"ok": False, "error": "Ошибка помощника: " + type(exc).__name__,
                          "sources": [], "source_refs": "", "scenarios": [], "needs_consent": [], "facts": {}}
            GLib.idle_add(self.assistant_ready, result)

        threading.Thread(target=worker, daemon=True).start()

    def assistant_ready(self, result):
        self.assistant_busy = False
        self.assistant_result = result
        if self.current == "Помощник" and not self.search.get_text():
            self.render()

    def render(self):
        self.close()
        self.charts.clear()
        while child := self.body.get_first_child():
            self.body.remove(child)
        q = self.search.get_text().strip().casefold()
        page = "Поиск" if q else self.current
        self.heading.set_text(i18n.tr(page, self.lang))
        for key, b in self.buttons.items():
            (b.add_css_class if key == page else b.remove_css_class)("active")
        if page == "Экспериментальные":
            self.experimental_page()
            return
        if page == "Мой ноутбук":
            self.laptop_page()
            return
        if page == "Wiki":
            self.wiki_page()
            return
        if page == "Мультимедиа":
            self.multimedia_page()
            return
        if page == "Разработка":
            self.development_page()
            return
        if page == "Диски":
            self.disks_page()
            return
        if page == "Горячие клавиши":
            self.hotkeys_page()
            return
        if page == "Производительность":
            self.performance_page()
            return
        if page == "Управление":
            self.management_page()
            return
        if page == "Помощник":
            self.assistant_page()
            return
        if not self.groups:
            return
        if page == "Снимки":
            self.snapshots()
        if page == "Службы":
            self.services()
        if page == "Обзор":
            self.overview()
        if page == "Ресурсы":
            self.resources()
        elif page == "Диагностика":
            self.diagnostics()
        if page in ("Программы", "Поиск"):
            grid = Gtk.Grid(column_spacing=1, row_spacing=1, column_homogeneous=True)
            num = 0
            for name, appid, package in CATALOG:
                if q not in (name + " " + package).casefold():
                    continue
                info = GioUnix.DesktopAppInfo.new_from_filename("/usr/share/applications/" + appid + ".desktop")
                if not info:
                    continue
                tile = button("", lambda i=info, n=name: self.launch(i, n))
                content = box()
                content.append(Gtk.Image(gicon=info.get_icon(), pixel_size=26))
                details = box(True, 2)
                details.append(label(name))
                details.append(label(self.installed.get(package, "Открыть"), "muted"))
                content.append(details)
                tile.set_child(content)
                grid.attach(tile, num % 3, num // 3, 1, 1)
                num += 1
            if num:
                self.body.append(grid)
        if page == "Пакеты":
            self.package_review()
            self.body.append(label(i18n.tr("Пакеты профиля", self.lang), "green"))
        if page in ("Пакеты", "Поиск"):
            for group, names in self.groups.items():
                for name in names:
                    if q in (name + " " + group).casefold():
                        row = box()
                        row.append(label(name, "green", True))
                        row.append(label(group, "muted"))
                        row.append(label(self.installed.get(name, "Не установлен")))
                        self.body.append(row)
        if page == "Команды" and not q and self.favorites.list():
            self.body.append(label(i18n.tr("Избранное", self.lang), "green", True))
            for command in self.favorites.list():
                row = box()
                row.append(code_label(command))
                row.append(button("☆", lambda c=command: self.toggle_favorite(c)))
                row.append(button(i18n.tr("Копировать", self.lang), lambda c=command: self.copy(c)))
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
                row.append(code_label(command))
                star = "★" if self.favorites.contains(command) else "☆"
                row.append(button(star, lambda c=command: self.toggle_favorite(c)))
                row.append(button(i18n.tr("Копировать", self.lang), lambda c=command: self.copy(c)))
                self.body.append(row)
        if not self.body.get_first_child():
            self.body.append(label(i18n.tr("Совпадений нет", self.lang), "muted"))

    def copy(self, command):
        self.window.get_clipboard().set(command)
        self.stamp.set_text(i18n.tr("Скопировано", self.lang))

    def toggle_favorite(self, command):
        if self.favorites.contains(command):
            self.favorites.remove(command)
        else:
            self.favorites.add(command)
        self.render()

    def show_help(self):
        window = Gtk.Window(title=help_text.title(self.current, self.lang), modal=True, transient_for=self.window)
        window.set_default_size(520, 420)
        page = box(True, 10)
        page.set_margin_start(14)
        page.set_margin_end(14)
        page.set_margin_top(14)
        page.set_margin_bottom(14)
        page.append(label(help_text.title(self.current, self.lang), "title", True))
        content = label(help_text.text_for(self.current, self.lang))
        content.set_wrap(True)
        content.set_selectable(True)
        content.set_xalign(0)
        content.set_yalign(0)
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scroll.set_child(content)
        page.append(scroll)
        hotkey = shortcut.availability()
        if hotkey["available"]:
            page.append(label(i18n.tr("Глобальная горячая клавиша: доступна (cosmic-config найден)", self.lang), "muted"))
        else:
            page.append(label(i18n.tr("Глобальная горячая клавиша: недоступна — ", self.lang) + "; ".join(hotkey["reasons"]), "muted"))
        page.append(button(i18n.tr("Закрыть", self.lang), window.close))
        window.set_child(page)
        window.present()

    def show_welcome(self):
        summary = ""
        report = self.report
        if isinstance(report, dict) and isinstance(report.get("checks"), dict):
            checks = report["checks"]
            passed = sum(1 for value in checks.values() if value is True)
            summary = "проверок пройдено {}/{}".format(passed, len(checks))
        text = welcome.build_welcome(len(self.installed), self.groups, summary, self.lang)
        window = Gtk.Window(title="Fron Hub — первый запуск", modal=True, transient_for=self.window)
        window.set_default_size(560, 460)
        page = box(True, 10)
        page.set_margin_start(14)
        page.set_margin_end(14)
        page.set_margin_top(14)
        page.set_margin_bottom(14)
        page.append(label(i18n.tr("Добро пожаловать", self.lang), "title", True))
        content = label(text)
        content.set_wrap(True)
        content.set_selectable(True)
        content.set_xalign(0)
        content.set_yalign(0)
        scroll = Gtk.ScrolledWindow(vexpand=True, hexpand=True)
        scroll.set_child(content)
        page.append(scroll)
        page.append(button(i18n.tr("Начать работу", self.lang), lambda: (welcome.mark_shown(), window.close())))
        window.set_child(page)
        window.present()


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
