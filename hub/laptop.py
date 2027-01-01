"""Данные раздела «Мой ноутбук» (§14.4, R14-4-002): оборудование, драйверы,
температура, аккумулятор, Wi-Fi, MUX, известные ограничения. GTK-free и
тестируемый на фикстурах через параметр root."""

from pathlib import Path
import subprocess


# Известные ограничения платформы GIGABYTE GAMING A16 (GA63) по данным проверок
# на целевом ноутбуке (сессии 104–105) и журналу ядра; список уточняется при
# новых наблюдениях владельца.
PLATFORM_NOTES = [
    "Панель: DRM-драйвер перечисляет до 1920×1200; режим 165 Гц не заявлен EDID.",
    "Гибридная графика ATPX: NVIDIA работает только при установленном драйвере nvidia-open-dkms.",
    "Vulkan требует пакет vulkan-radeon (RADV); без него vulkaninfo не находит устройств.",
    "Без драйвера NVIDIA дискретная видеокарта остаётся активной и расходует энергию.",
    "На GIGABYTE может загружаться посторонний модуль asus_wmi; системный WMI-модуль отсутствует.",
    "Подсветка клавиатуры и ограничение заряда не управляются стандартными интерфейсами.",
]


def read_text(path):
    try:
        return path.read_text(encoding="utf-8").strip()
    except (OSError, UnicodeDecodeError):
        return None


def model(root=Path("/")):
    """DMI-модель и семейство ноутбука."""
    dmi = root / "sys/class/dmi/id"
    product = read_text(dmi / "product_name")
    family = read_text(dmi / "product_family")
    if product and family and family not in product:
        return product + " (" + family + ")"
    return product or family


def cpu_model(root=Path("/")):
    """Модель процессора из /proc/cpuinfo."""
    text = read_text(root / "proc/cpuinfo") or ""
    for line in text.splitlines():
        if line.startswith("model name"):
            return line.partition(":")[2].strip() or None
    return None


def ram_gib(root=Path("/")):
    """Объём памяти в ГиБ из /proc/meminfo."""
    text = read_text(root / "proc/meminfo") or ""
    for line in text.splitlines():
        if line.startswith("MemTotal:"):
            parts = line.split()
            if len(parts) >= 2 and parts[1].isdigit():
                return round(int(parts[1]) / 1024 / 1024, 1)
    return None


def _driver_of(device):
    link = device / "driver"
    try:
        return Path(link.resolve()).name
    except OSError:
        return None


def gpus(root=Path("/"), lspci=None):
    """Список видеокарт: имя из lspci (или PCI-ID) и активный драйвер DRM."""
    names = {}
    if lspci is None:
        def lspci():
            try:
                out = subprocess.run(["lspci", "-nn"], capture_output=True, text=True, timeout=10)
                return out.stdout if out.returncode == 0 else ""
            except (OSError, subprocess.SubprocessError):
                return ""
    for line in (lspci() or "").splitlines():
        if "VGA" in line or "3D controller" in line or "Display controller" in line:
            ident = line.split(maxsplit=1)[0]
            names[ident] = line.strip()
    found = set()
    result = []
    for card in sorted((root / "sys/class/drm").glob("card[0-9]*")):
        device = card / "device"
        driver = _driver_of(device) or "—"
        uevent = read_text(device / "uevent") or ""
        ident = None
        for part in uevent.splitlines():
            if part.startswith("PCI_SLOT_NAME="):
                ident = part.partition("=")[2].strip().replace("0000:", "")
        name = names.get(ident)
        if name is None and ident:
            name = ident
        if name:
            found.add(ident)
            result.append((name, driver))
    for ident, name in names.items():
        if ident not in found:
            result.append((name, "не загружен"))
    return result


def temperatures(root=Path("/"), limit=6):
    """Температуры зон: список пар (имя зоны, °C), только с валидным значением."""
    rows = []
    for zone in sorted((root / "sys/class/thermal").glob("thermal_zone[0-9]*")):
        kind = read_text(zone / "type") or zone.name
        raw = read_text(zone / "temp")
        if raw is None or not raw.isdigit():
            continue
        rows.append((kind, int(raw) // 1000))
        if len(rows) >= limit:
            break
    return rows


def battery(root=Path("/")):
    """Аккумулятор BAT*: ёмкость, статус, циклы, здоровье; None, если данных нет."""
    for supply in sorted((root / "sys/class/power_supply").glob("BAT*")):
        kind = read_text(supply / "type")
        if kind != "Battery":
            continue
        capacity = read_text(supply / "capacity")
        status = read_text(supply / "status")
        cycles = read_text(supply / "cycle_count")
        full = read_text(supply / "charge_full")
        design = read_text(supply / "charge_full_design")
        health = None
        if full and design and design.isdigit() and int(design) > 0:
            health = round(100 * int(full) / int(design), 1)
        return {
            "name": supply.name,
            "capacity": capacity,
            "status": status,
            "cycles": cycles,
            "health": health,
        }
    return None


def wifi(root=Path("/")):
    """Беспроводные интерфейсы: имя, драйвер, наличие связи."""
    rows = []
    net = root / "sys/class/net"
    if not net.is_dir():
        return rows
    for iface in sorted(net.iterdir()):
        if not (iface / "device").exists():
            continue
        if not (iface / "wireless").exists():
            continue
        driver = _driver_of(iface / "device") or "—"
        carrier = read_text(iface / "carrier")
        rows.append((iface.name, driver, carrier == "1"))
    return rows


def mux():
    """Признак аппаратного MUX-переключателя: на GA63 не обнаружен (гибридный ATPX)."""
    return {"detected": False}


def report(root=Path("/"), lspci=None):
    """Сводный отчёт раздела для отображения."""
    return {
        "model": model(root),
        "cpu": cpu_model(root),
        "ram_gib": ram_gib(root),
        "gpus": gpus(root, lspci),
        "temperatures": temperatures(root),
        "battery": battery(root),
        "wifi": wifi(root),
        "mux": mux(),
        "notes": list(PLATFORM_NOTES),
    }