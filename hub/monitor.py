"""Local, unprivileged data for the Fron panel."""
import datetime
import json
import os
from pathlib import Path
import shutil
import subprocess


CHECKS = {
    "limine_access": "Меню Limine · ограничен доступ к /boot",
    "limine_menu": "Меню загрузчика Limine",
    "limine_linux-cachyos": "Загрузка основного ядра",
    "limine_linux-cachyos-lts": "Загрузка запасного ядра",
    "database_unlocked": "База pacman свободна",
    "pacman_consistent": "Целостность базы pacman",
    "critical_review_clear": "Нет критических обновлений в локальной базе",
    "root_reserve": "Запас места на системном диске",
    "boot_reserve": "Запас места в /boot",
    "esp_mounted": "Раздел EFI подключён",
    "linux-cachyos": "Основное ядро",
    "linux-cachyos-lts": "Резервное ядро LTS",
    "drm_driver": "Графический драйвер",
    "graphical.target": "Графический режим",
    "cosmic-greeter.service": "Вход в COSMIC",
    "NetworkManager.service": "Служба сети",
    "repository_set": "Состав репозиториев",
    "no_reboot_needed": "Перезагрузка не требуется",
    "arch_news": "Страница новостей Arch",
    "cachyos_news": "Страница новостей CachyOS",
    "profile": "Пакеты профиля разработчика",
    "database_path": "Путь к базе pacman",
    "cached_updates": "Данные об обновлениях",
    **{key: "Зеркало · " + key for key in ("core", "extra", "multilib", "cachyos")},
}


def cpu(line):
    fields = line.split()
    if fields[0] != "cpu" or len(fields) < 9:
        raise ValueError
    ticks = list(map(int, fields[1:9]))
    return sum(ticks), ticks[3] + ticks[4]


def load(previous, current):
    if previous is None or current[0] <= previous[0]:
        return None
    idle = (current[1] - previous[1]) / (current[0] - previous[0])
    return round(100 * (1 - min(1, max(0, idle))), 1)


def sample():
    with open("/proc/stat") as f:
        ticks = cpu(f.readline())
    ram = {k.rstrip(":"): int(v) for k, v, *_ in
           (row.split() for row in Path("/proc/meminfo").read_text().splitlines())}
    memory = ram["MemTotal"] * 1024
    disk = shutil.disk_usage("/")
    return ticks, [(memory - ram["MemAvailable"] * 1024, memory),
                   (disk.total - disk.free, disk.total)]


def decode(raw, online):
    checks = raw["checks"]
    if not isinstance(checks, dict) or not checks or not checks.keys() <= CHECKS.keys():
        raise ValueError
    if any(v is not None and type(v) is not bool for v in checks.values()):
        raise ValueError
    checks = dict(checks)
    if not online:
        checks["profile"] = not raw["missing"] if isinstance(raw.get("missing"), list) else None
    return {"time": datetime.datetime.now().astimezone().isoformat(timespec="seconds"),
            "mode": "online" if online else "local", "checks": checks}


def diagnose(online):
    args = ["update", "--online"] if online else ["doctor"]
    p = subprocess.run(["/usr/local/bin/fronctl", *args], text=True, capture_output=True,
                       timeout=65, env={"PATH": "/usr/bin", "LANG": "C.UTF-8"})
    if p.returncode not in (0, 1, 2):
        raise ValueError
    return decode(json.loads(p.stdout), online)


def export(report, home):
    path = home / datetime.datetime.now().strftime("fron-health-%Y%m%d-%H%M%S.json")
    with open(path, "x", encoding="utf-8", opener=lambda p, flags: os.open(p, flags, 0o600)) as f:
        json.dump(report, f, indent=2)
    return path.name


def review_updates(lines, critical, profile):
    """Classify checkupdates output without interpreting it as commands."""
    groups = {"Важные": [], "Профиль": [], "Остальные": []}
    for line in lines:
        fields = line.split()
        if len(fields) < 4 or fields[2] != "->":
            raise ValueError("unexpected checkupdates format")
        name = fields[0]
        group = "Важные" if name in critical else "Профиль" if name in profile else "Остальные"
        groups[group].append(line)
    return groups
