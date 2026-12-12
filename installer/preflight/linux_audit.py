#!/usr/bin/env python3
"""Read-only hardware inventory for a CachyOS live or installed system."""
import argparse
import ctypes
import html
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path


def optional_text(path):
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip() or None
    except OSError:
        return None


def dmi(directory, fields):
    values = {key: optional_text(directory / attribute) for key, attribute in fields.items()}
    if not any(values.values()):
        raise ValueError("unavailable DMI group")
    return [values]


def cpu_info(proc):
    groups = {}
    for block in (proc / "cpuinfo").read_text(encoding="utf-8").strip().split("\n\n"):
        fields = {}
        for line in block.splitlines():
            key, sep, value = line.partition(":")
            if sep:
                fields[key.strip()] = value.strip()
        if "processor" in fields:
            model = fields.get("model name")
            flags = tuple(sorted(set(fields.get("flags", "").split())))
            groups[model, flags] = groups.get((model, flags), 0) + 1
    if not groups:
        raise ValueError("unrecognized CPU inventory")
    return [{"model": model, "flags": list(flags) or None, "logical_processors": count}
            for (model, flags), count in groups.items()]


def hex_id(path, digits):
    value = path.read_text(encoding="ascii").strip().lower().removeprefix("0x")
    if not re.fullmatch(f"[0-9a-f]{{{digits}}}", value):
        raise ValueError("invalid bus identifier")
    return value


def pci(sysfs):
    rows = []
    for device in sorted((sysfs / "bus/pci/devices").iterdir()):
        code = hex_id(device / "class", 6)
        pair = hex_id(device / "vendor", 4) + ":" + hex_id(device / "device", 4)
        driver = device / "driver"
        rows.append({"pci_model": pair, "class": code,
                     "driver": driver.readlink().name if driver.is_symlink() else None})
    return rows


def usb(sysfs):
    rows = []
    for device in sorted((sysfs / "bus/usb/devices").iterdir()):
        if ":" in device.name:  # Interface directories belong to a parent USB device.
            continue
        rows.append({"usb_model": hex_id(device / "idVendor", 4) + ":" + hex_id(device / "idProduct", 4)})
    return rows


def disk_health(number):
    device = os.path.realpath(f"/dev/block/{number}")
    result = subprocess.run(["smartctl", "--json", "--health", "--attributes", device],
                            capture_output=True, timeout=10)
    if result.returncode < 0 or result.returncode & 3:
        raise ValueError("device unavailable")
    data = json.loads(result.stdout)
    if not isinstance(data, dict):
        raise ValueError("invalid SMART document")
    status = data.get("smart_status", {})
    log = data.get("nvme_smart_health_information_log", {})
    metrics = {}
    if isinstance(status, dict) and type(status.get("passed")) is bool:
        metrics["smart_passed"] = status["passed"]
    if isinstance(log, dict):
        for field in ("critical_warning", "temperature", "percentage_used", "media_errors", "available_spare"):
            if type(log.get(field)) is int:
                metrics[field] = log[field]
    if not metrics:
        raise ValueError("missing SMART metrics")
    return [metrics]


def firmware_interfaces(directory, bus):
    found = set()
    for path in directory.iterdir():
        if bus == "acpi":
            value = optional_text(path / "hid")
            if value and re.fullmatch(r"[A-Z0-9]{3,8}", value):
                found.add(value)
        else:
            match = re.fullmatch(r"([0-9a-f]{8}(?:-[0-9a-f]{4}){3}-[0-9a-f]{12})(?:-\d+)?",
                                 path.name, re.IGNORECASE)
            if match:
                found.add(match[1].upper())
    return [{"interface_id": value} for value in sorted(found)]


def batteries(sysfs):
    rows = []
    for path in sorted((sysfs / "class/power_supply").iterdir()):
        if (path / "type").read_text().strip() != "Battery":
            continue
        row = {}
        for field in ("capacity", "charge_control_start_threshold", "charge_control_end_threshold"):
            value = optional_text(path / field)
            row[field] = int(value) if value and re.fullmatch(r"\d{1,3}", value) else None
        rows.append(row)
    return rows


def edid_properties(block):
    """Read model-level fields from a checksum-valid EDID 1.3/1.4 base block."""
    if (len(block) != 128 or block[:8] != bytes.fromhex("00 ff ff ff ff ff ff 00")
            or block[18:20] not in (b"\x01\x03", b"\x01\x04") or sum(block) % 256):
        return {}
    code = int.from_bytes(block[8:10], "big")
    letters = [(code >> shift) & 31 for shift in (10, 5, 0)]
    fields = {"edid_version": f"1.{block[19]}", "product_code": block[10:12][::-1].hex()}
    if not code & 0x8000 and all(1 <= letter <= 26 for letter in letters):
        fields["manufacturer_id"] = "".join(chr(64 + letter) for letter in letters)
    if block[21] and block[22]:
        fields.update(width_cm=block[21], height_cm=block[22])

    # The first detailed timing can describe the preferred progressive mode.
    timing = block[54:72]
    clock_hz = int.from_bytes(timing[:2], "little") * 10000
    preferred = block[19] == 4 or bool(block[24] & 2)
    if preferred and clock_hz and not (timing[17] & 0x80):
        width = timing[2] | ((timing[4] >> 4) << 8)
        height = timing[5] | ((timing[7] >> 4) << 8)
        hblank = timing[3] | ((timing[4] & 15) << 8)
        vblank = timing[6] | ((timing[7] & 15) << 8)
        if min(width, height, hblank, vblank) > 0:
            fields["preferred_resolution"] = f"{width}x{height}"
            fields["preferred_refresh_hz"] = round(clock_hz / ((width + hblank) * (height + vblank)), 3)
    return fields


def drm_displays(sysfs):
    rows = []
    for path in sorted((sysfs / "class/drm").iterdir()):
        if not re.fullmatch(r"card\d+-[A-Za-z0-9-]+-\d+", path.name):
            continue
        modes = optional_text(path / "modes")
        resolutions = [line for line in (modes or "").splitlines() if re.fullmatch(r"\d+x\d+", line)]
        row = {"connector": path.name, "connection": optional_text(path / "status"),
               "resolutions": list(dict.fromkeys(resolutions)) if modes else None}
        try:
            with (path / "edid").open("rb") as stream:
                row.update(edid_properties(stream.read(128)))
        except OSError:
            pass  # Connector status and DRM modes remain independently available.
        rows.append(row)
    return rows


def wayland_displays():
    if not os.environ.get("WAYLAND_DISPLAY"):
        raise ValueError("no Wayland session")
    result = subprocess.run(["wlr-randr", "--json"], capture_output=True, check=True, timeout=5)
    heads = json.loads(result.stdout)
    if not isinstance(heads, list):
        raise ValueError("invalid output list")
    rows = []
    for index, head in enumerate(heads, 1):
        if not isinstance(head, dict) or not isinstance(head.get("modes"), list):
            raise ValueError("invalid output description")
        name = head.get("name")
        connector = name if isinstance(name, str) and re.fullmatch(r"(?:eDP|DP|HDMI-A|DVI-[DI]|VGA|LVDS)-[\d-]+", name) else f"output-{index}"
        row = {"connector": connector, "active_resolution": None, "refresh_hz": None}
        for mode in head["modes"]:
            if not isinstance(mode, dict):
                raise ValueError("invalid display mode")
            if mode.get("current") is True and head.get("enabled") is not False:
                w, h, hz = mode.get("width"), mode.get("height"), mode.get("refresh")
                if type(w) is int and type(h) is int and min(w, h) > 0:
                    row["active_resolution"] = f"{w}x{h}"
                if type(hz) in (float, int) and 0 < hz < float("inf"):
                    row["refresh_hz"] = hz
        rows.append(row)
    return rows


def cooling(sysfs):
    rows = []
    for path in sorted((sysfs / "class/hwmon").iterdir()):
        for attr in sorted(path.iterdir()):
            if re.fullmatch(r"fan\d+_input|pwm\d+(?:_enable)?", attr.name):
                value = optional_text(attr)
                rows.append({"monitor": path.name, "channel": attr.name,
                             "reading": int(value) if value and value.isdecimal() else None})
    return rows


def mount_state(points):
    if not isinstance(points, list):
        return None
    if any(isinstance(point, str) and point for point in points):
        return True
    return False if all(point is None for point in points) else None


def block_devices():
    fields = "NAME,MAJ:MIN,TYPE,SIZE,START,PTTYPE,FSTYPE,MODEL,TRAN,LOG-SEC,RO,RM,ROTA,MOUNTPOINTS"
    result = subprocess.run(["lsblk", "--json", "--tree", "--bytes", "--output", fields],
                            capture_output=True, check=True, timeout=15,
                            env={**os.environ, "LC_ALL": "C"})
    nodes = json.loads(result.stdout)["blockdevices"]
    records = {}

    def visit(children, parent):
        if not isinstance(children, list):
            raise ValueError("invalid block tree")
        for device in children:
            if not isinstance(device, dict):
                raise ValueError("invalid block device record")
            number = device["maj:min"]
            if not isinstance(number, str) or not re.fullmatch(r"\d+:\d+", number):
                raise ValueError("invalid kernel device number")
            mounted = mount_state(device.get("mountpoints"))
            if number not in records:
                fs = device.get("fstype")
                if fs is not None and not isinstance(fs, str):
                    raise ValueError("invalid filesystem signature")
                kind = device["type"]
                if kind == "disk" and re.fullmatch(r"(?:/dev/)?zram[0-9]+", device.get("name") or ""):
                    kind = "zram"
                records[number] = {
                    "ref": f"block-{len(records) + 1}", "parents": [], "type": kind,
                    "size_bytes": int(device["size"]),
                    "start_sector": device.get("start") if kind == "part" else None,
                    "partition_table": device.get("pttype"), "filesystem": fs,
                    "encryption_signature": {"crypto_luks": "LUKS", "bitlocker": "BitLocker"}.get(
                        (fs or "").lower()),
                    "model": device.get("model") if kind == "disk" else None,
                    "transport": device.get("tran") if kind == "disk" else None,
                    "logical_sector_bytes": device.get("log-sec"),
                    "read_only": device.get("ro"), "removable": device.get("rm"),
                    "rotational": device.get("rota"),
                    "mounted": mounted,
                }
            row = records[number]
            if row["mounted"] != mounted:
                row["mounted"] = True if True in (row["mounted"], mounted) else None
            if row["type"] == "disk" and "smart_result" not in row:
                measurement = probe(lambda: disk_health(number))
                row["smart_result"] = measurement["status"]
                for metrics in measurement["items"]:
                    row.update(metrics)
            if parent and parent not in row["parents"]:
                row["parents"].append(parent)
            visit(device.get("children", []), row["ref"])

    visit(nodes, None)
    return list(records.values())


def secure_boot(sysfs):
    path = sysfs / "firmware/efi/efivars/SecureBoot-8be4df61-93ca-11d2-aa0d-00e098032b8c"
    data = path.read_bytes()
    if len(data) != 5 or data[4] not in (0, 1):
        raise ValueError("invalid SecureBoot variable")
    return [{"enabled": bool(data[4])}]


def sleep_states(sysfs):
    states = (sysfs / "power/state").read_text(encoding="ascii").split()
    if not states:
        raise ValueError("no power state data")
    modes = optional_text(sysfs / "power/mem_sleep")
    active = next((s[1:-1] for s in (modes or "").split() if s.startswith("[") and s.endswith("]")), None)
    return [{"states": states, "mem_modes": [s.strip("[]") for s in modes.split()] if modes else None,
             "selected_mem_mode": active}]


def probe(read):
    try:
        return {"status": "ok", "items": read()}
    except (OSError, ValueError, TypeError, KeyError, subprocess.SubprocessError):
        # Exceptions may contain paths, kernel device names or command output.
        return {"status": "unavailable", "items": []}


def collect(sysfs=Path("/sys"), proc=Path("/proc")):
    dmi_path = sysfs / "class/dmi/id"
    adapters = probe(lambda: pci(sysfs))

    def pci_group(graphics):
        return {"status": adapters["status"], "items": [
            item for item in adapters["items"] if item["class"].startswith("03") == graphics
        ]}

    sections = {
        "acpi": probe(lambda: firmware_interfaces(sysfs / "bus/acpi/devices", "acpi")),
        "wmi": probe(lambda: firmware_interfaces(sysfs / "bus/wmi/devices", "wmi")),
        "batteries": probe(lambda: batteries(sysfs)),
        "cooling": probe(lambda: cooling(sysfs)),
        "platform": probe(lambda: dmi(dmi_path, {"vendor": "sys_vendor", "model": "product_name",
                                                  "revision": "product_version"})),
        "board": probe(lambda: dmi(dmi_path, {"model": "board_name", "revision": "board_version"})),
        "bios": probe(lambda: dmi(dmi_path, {"vendor": "bios_vendor", "version": "bios_version"})),
        "cpu": probe(lambda: cpu_info(proc)),
        "graphics": pci_group(True), "controllers": pci_group(False),
        "usb": probe(lambda: usb(sysfs)),
        "block_devices": probe(block_devices),
        "drm_displays": probe(lambda: drm_displays(sysfs)),
        "wayland_displays": probe(wayland_displays),
        "secure_boot": probe(lambda: secure_boot(sysfs)),
        "tpm": probe(lambda: [{"major_version": optional_text(p / "tpm_version_major")}
                              for p in sorted((sysfs / "class/tpm").iterdir())
                              if re.fullmatch(r"tpm\d+", p.name)]),
        "sleep": probe(lambda: sleep_states(sysfs)),
    }
    return {"schema_version": 1, "platform": "linux",
            "collected_utc": datetime.now(timezone.utc).isoformat(), "sections": sections}


TITLES = {"platform": "Ноутбук", "board": "Системная плата", "bios": "BIOS",
          "cpu": "Процессоры", "graphics": "Видеокарты PCI", "controllers": "Другие устройства PCI",
          "usb": "Модели USB", "block_devices": "Накопители и разделы",
          "secure_boot": "Secure Boot", "tpm": "Устройства TPM", "sleep": "Режимы сна"}

FIELD_TITLES = {"vendor": "Производитель", "model": "Модель", "revision": "Ревизия",
                "version": "Версия", "flags": "Флаги CPU", "logical_processors": "Логических процессоров",
                "driver": "Драйвер", "class": "Класс PCI", "pci_model": "PCI ID", "usb_model": "USB ID",
                "ref": "Номер в отчёте", "parents": "Родительские устройства", "type": "Тип",
                "size_bytes": "Размер, байт", "start_sector": "Первый сектор",
                "partition_table": "Таблица разделов", "filesystem": "Сигнатура файловой системы",
                "encryption_signature": "Обнаружена сигнатура шифрования", "transport": "Интерфейс",
                "enabled": "Включён", "major_version": "Версия TPM", "states": "Состояния системы",
                "mem_modes": "Доступные варианты сна", "selected_mem_mode": "Выбранный вариант сна"}


TITLES.update(acpi="Интерфейсы ACPI", wmi="Интерфейсы WMI", batteries="Батареи", cooling="Охлаждение")
TITLES.update(drm_displays="Разъёмы и разрешения DRM", wayland_displays="Активные режимы Wayland")
FIELD_TITLES.update(connector="Выход", connection="Подключение", resolutions="Поддерживаемые разрешения",
                    active_resolution="Текущее разрешение", refresh_hz="Частота режима, Гц")
FIELD_TITLES.update(interface_id="ID интерфейса", monitor="Монитор", channel="Канал hwmon",
                    reading="Показание канала", capacity="Заряд, %", smart_result="Доступность SMART",
                    charge_control_start_threshold="Порог начала зарядки, %",
                    charge_control_end_threshold="Порог окончания зарядки, %",
                    smart_passed="Самооценка SMART пройдена", critical_warning="Маска предупреждений NVMe",
                    temperature="Температура NVMe, °C", percentage_used="Использованный ресурс, %",
                    media_errors="Ошибки носителя", available_spare="Доступный резерв, %")


FIELD_TITLES.update(edid_version="Версия EDID", manufacturer_id="Код производителя панели",
                    product_code="Код модели панели", width_cm="Ширина по EDID, см",
                    height_cm="Высота по EDID, см", preferred_resolution="Предпочтительное разрешение по EDID",
                    preferred_refresh_hz="Предпочтительная частота по EDID, Гц")


FIELD_TITLES.update(logical_sector_bytes="Логический сектор, байт", read_only="Только чтение",
                    removable="Съёмный носитель", rotational="Вращающийся носитель",
                    mounted="Используется точка монтирования")


def render(report):
    parts = ['<!doctype html><html lang="ru"><meta charset="utf-8">',
             '<meta name="viewport" content="width=device-width, initial-scale=1">',
             '<title>Аппаратный отчёт Linux</title><style>body{font:1rem/1.5 system-ui;max-width:70rem;'
             'margin:auto;padding:1rem}dl{border-top:1px solid #999;display:grid;grid-template-columns:'
             'minmax(8rem,1fr) 3fr}dd{overflow-wrap:anywhere;margin:0}</style>',
             '<h1>Аппаратный отчёт Linux</h1>', html.escape(report["collected_utc"])]
    for name, section in report["sections"].items():
        parts.append(f'<h2>{html.escape(TITLES[name])}</h2>')
        if section["status"] == "unavailable":
            parts.append('<p>Нет данных от источника.</p>')
        elif not section["items"]:
            parts.append('<p>Источник опрошен. Записей нет.</p>')
        for item in section["items"]:
            parts.append("<dl>")
            for key, value in item.items():
                if isinstance(value, list):
                    value = ", ".join(value) or "—"
                if isinstance(value, bool):
                    value = "Да" if value else "Нет"
                if value is None:
                    value = "Нет данных"
                parts.append(f"<dt>{html.escape(FIELD_TITLES[key])}</dt><dd>{html.escape(str(value))}</dd>")
            parts.append("</dl>")
    return "\n".join(parts) + "\n</html>\n"


def publish(staging, target):
    if sys.platform != "linux":
        # Windows rename already fails when the destination exists.
        staging.rename(target)
        return
    # POSIX rename can replace an existing empty directory. Linux NOREPLACE
    # publishes the complete pair without racing another writer or a user mkdir.
    try:
        rename = ctypes.CDLL(None, use_errno=True).renameat2
    except AttributeError as exc:
        raise OSError("Для публикации требуется libc с renameat2") from exc
    rename.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int, ctypes.c_char_p, ctypes.c_uint]
    if rename(-100, os.fsencode(staging), -100, os.fsencode(target), 1) != 0:
        err = ctypes.get_errno()
        raise OSError(err, os.strerror(err), target)


def export(target):
    if os.path.lexists(target):
        raise FileExistsError(f"Каталог назначения уже существует: {target}")
    report = collect()
    with tempfile.TemporaryDirectory(dir=target.parent, prefix=".fron-audit-") as directory:
        staging = Path(directory)
        (staging / "hardware-report.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n",
                                                       encoding="utf-8")
        (staging / "hardware-report.html").write_text(render(report), encoding="utf-8")
        publish(staging, target)


def main():
    parser = argparse.ArgumentParser(description="Сохранить аппаратный отчёт Linux в новом каталоге")
    parser.add_argument("--output", type=Path, help="имя нового каталога, родитель должен существовать")
    args = parser.parse_args()
    if sys.platform != "linux":
        parser.exit(1, "Для аппаратного аудита требуется Linux.\n")
    target = args.output or Path(datetime.now().strftime("fron-audit-%Y%m%d-%H%M%S-%f"))
    try:
        export(target)
    except OSError as exc:
        parser.exit(1, f"Не удалось сохранить отчёт: {exc}\n")
    print(target.absolute())


if __name__ == "__main__":
    main()
