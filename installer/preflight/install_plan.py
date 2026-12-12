"""Build a non-executable storage preview from a single Linux audit report."""
import argparse
import hashlib
import json
from pathlib import Path

from install_journal import Journal


def checked_inventory(report):
    if report.get("platform") != "linux" or report.get("schema_version") != 1:
        raise ValueError("Требуется Linux-отчёт схемы 1")
    section = report["sections"]["block_devices"]
    if section["status"] != "ok":
        raise ValueError("Опрос накопителей не завершён")
    rows = {}
    for item in section["items"]:
        ref = item["ref"]
        if not isinstance(ref, str) or not ref or ref in rows:
            raise ValueError("Неоднозначный ID устройства")
        if type(item["size_bytes"]) is not int or item["size_bytes"] < 0:
            raise ValueError("Некорректный размер устройства")
        rows[ref] = item
    chains = {}

    def owners(ref, active):
        if ref not in rows or ref in active:
            raise ValueError("Нарушена топология накопителей")
        if ref not in chains:
            row = rows[ref]
            parents = row["parents"]
            if not isinstance(parents, list) or (row["type"] == "disk" and parents):
                raise ValueError("Некорректные родительские устройства")
            disks = {ref} if row["type"] == "disk" else set()
            for parent in parents:
                disks.update(owners(parent, active | {ref}))
            if not disks and row["type"] == "part":
                raise ValueError("Раздел без физического накопителя")
            chains[ref] = disks
        return chains[ref]
    for ref in rows:
        owners(ref, set())
    return rows, chains


def dual_extent(disk, children, requested, layout):
    if disk.get("partition_table") != "gpt" or disk.get("logical_sector_bytes") != 512:
        raise ValueError("Для расчёта требуется GPT с подтверждённым логическим сектором 512 байт")
    ranges = []
    for row in children:
        if row["type"] == "part":
            start, size = row.get("start_sector"), row["size_bytes"]
            if isinstance(start, str) and start.isdecimal():
                start = int(start)
            if type(start) is not int or start < 1 or size < 512 or size % 512:
                raise ValueError("Неизвестны границы разделов")
            ranges.append((start, start + size // 512))
    ranges.sort()
    if not ranges or any(end * 512 > disk["size_bytes"] for _, end in ranges):
        raise ValueError("Недостоверная карта разделов")
    gaps = [(a[1], b[0]) for a, b in zip(ranges, ranges[1:])]
    if any(left > right for left, right in gaps):
        raise ValueError("Пересекающиеся разделы")
    if layout is not None:
        table = layout["partitiontable"]
        if table.get("label") != "gpt" or table.get("sectorsize") != 512 or table.get("unit") != "sectors":
            raise ValueError("Геометрия sfdisk не соответствует отчёту")
        first, last = table["firstlba"], table["lastlba"]
        observed = sorted((p["start"], p["start"] + p["size"]) for p in table["partitions"])
        if (observed != ranges or not 1 <= first <= ranges[0][0] or
                not ranges[-1][1] <= last + 1 <= disk["size_bytes"] // 512):
            raise ValueError("Границы sfdisk расходятся с инвентаризацией")
        gaps = [(first, ranges[0][0]), *gaps, (ranges[-1][1], last + 1)]
    for left, right in gaps:
        aligned = (left + 2047) // 2048 * 2048
        if right - aligned >= requested * 2097152:
            return {"first_sector": aligned, "sector_count": requested * 2097152, "sector_bytes": 512}
    raise ValueError("Подтверждённого свободного интервала запрошенного размера нет")


def storage_layout(capacity_bytes, swap_gib=None):
    """Preview the EFI/LUKS2/Btrfs layout required by section 4.4 of the spec."""
    if capacity_bytes <= 0:
        raise ValueError("Неизвестный объём под систему")
    esp_gib = 4  # CachyOS headless example uses a 4G /boot partition for two kernels.
    root_gib = capacity_bytes // 2**30 - esp_gib - (swap_gib or 0)
    if swap_gib is not None and (type(swap_gib) is not int or swap_gib <= 0):
        raise ValueError("Размер swap задаётся целым числом GiB")
    if root_gib < 1:
        raise ValueError("Для выбранного размера не хватает места под корень")
    partitions = [{"mountpoint": "/boot", "size_gib": esp_gib, "fs_name": "vfat", "type": "boot"}]
    if swap_gib is not None:
        partitions.append({"mountpoint": "[SWAP]", "size_gib": swap_gib, "fs_name": "swap", "type": "swap"})
    partitions.append({"mountpoint": "/", "size_gib": root_gib, "fs_name": "btrfs", "type": "root",
                       "encryption": "LUKS2"})
    return {
        "bootloader": "limine",
        "fs_name": "btrfs",
        "mount_opts": "compress=zstd:3,noatime",
        "partitions": partitions,
        "subvolumes": [
            {"subvolume": "/@", "mountpoint": "/"},
            {"subvolume": "/@home", "mountpoint": "/home"},
            {"subvolume": "/@root", "mountpoint": "/root"},
            {"subvolume": "/@srv", "mountpoint": "/srv"},
            {"subvolume": "/@cache", "mountpoint": "/var/cache"},
            {"subvolume": "/@tmp", "mountpoint": "/var/tmp"},
            {"subvolume": "/@log", "mountpoint": "/var/log"},
            {"subvolume": "/@snapshots", "mountpoint": "/.snapshots"},
            {"subvolume": "/@containers", "mountpoint": "/var/lib/containers", "snapshots": False},
            {"subvolume": "/@vm", "mountpoint": "/var/lib/libvirt/images", "snapshots": False},
        ],
        "hibernation_candidate": swap_gib is not None,
        "requires_hardware_test": True,
    }


def plan(report, mode, target, keep=None, space=None, layout=None, swap_gib=None):
    rows, chains = checked_inventory(report)
    disks = {k: v for k, v in rows.items() if v["type"] == "disk"}
    if target not in disks or mode not in ("clean", "dual", "second"):
        raise ValueError("Укажите режим и ID физического диска из отчёта")
    disk = disks[target]
    children = [v for k, v in rows.items() if k != target and target in chains[k]]
    if any(len(chains[r["ref"]]) != 1 for r in children):
        raise ValueError("Общий том использует несколько дисков")
    if any(r["type"] != "part" or r["parents"] != [target] for r in children):
        raise ValueError("Активные дополнительные слои требуют отдельного анализа")
    if (disk["size_bytes"] <= 0 or disk.get("read_only") is not False or disk.get("removable") is not False
            or any(r.get("mounted") is not False for r in [disk, *children])):
        raise ValueError("Цель занята, съёмная, защищена от записи или требуется новый аудит")
    if mode == "second":
        if keep not in disks or keep == target or disk.get("rotational") is not False:
            raise ValueError("Выберите отдельный SSD и другой сохраняемый диск")
    elif keep is not None:
        raise ValueError("--keep применяется для второго SSD")
    result = {"mode": mode, "stage": "preview_only", "target": target, "model": disk.get("model"),
              "size_bytes": disk["size_bytes"], "current_table": disk.get("partition_table"),
              "whole_disk_filesystem": disk.get("filesystem"), "preserved_disks": sorted(disks.keys() - {target}),
              "existing": [{"ref": r["ref"], "type": r["type"], "bytes": r["size_bytes"],
                            "filesystem": r.get("filesystem"), "action": "preserve" if mode == "dual" else "replace"}
                           for r in children],
              "planned": ["EFI", "LUKS2", "Btrfs", "Limine", "linux-cachyos", "linux-cachyos-lts"],
              "requires_live_revalidation": True}
    if mode == "dual":
        if type(space) is not int or space <= 0:
            raise ValueError("Задайте требуемое свободное место через --space-gib")
        result["free_extent"] = dual_extent(disk, children, space, layout)
        capacity = result["free_extent"]["sector_count"] * result["free_extent"]["sector_bytes"]
    elif space is not None or layout is not None:
        raise ValueError("Геометрия свободного места применяется только для dual")
    else:
        capacity = disk["size_bytes"]
    result["storage_layout"] = storage_layout(capacity, swap_gib)
    return result


def preview_journal(path, report, preview):
    payload = json.dumps([report["sections"]["block_devices"], preview], sort_keys=True,
                         separators=(",", ":"), ensure_ascii=False).encode("utf-8")
    digest = hashlib.sha256(payload).hexdigest()
    stages = {
        "target": {"description": "Сверить цель и сохраняемые диски"},
        "layout": {"description": "Проверить план разметки", "depends": ["target"]},
        "signatures": {"description": "Проверить подписи пакетов"},
        "review": {"description": "Завершить проверку плана", "depends": ["layout", "signatures"]},
    }
    try:
        return Journal.create(path, stages, dry_run=True, preview_digest=digest)
    except FileExistsError:
        journal = Journal.load(path)
        if journal.data.get("preview_sha256") != digest or journal.data.get("dry_run") is not True:
            raise ValueError("Журнал относится к другому снимку или плану")
        return journal


def main():
    parser = argparse.ArgumentParser(description="Предпросмотр установки RuryOS по hardware-report.json")
    parser.add_argument("report", type=Path)
    parser.add_argument("mode", choices=["list", "clean", "dual", "second"])
    parser.add_argument("--target")
    parser.add_argument("--journal", type=Path, help="Создать или сверить журнал предпросмотра")
    parser.add_argument("--keep")
    parser.add_argument("--space-gib", type=int)
    parser.add_argument("--swap-gib", type=int, help="Дисковый swap для гибернации; только после аппаратной проверки")
    parser.add_argument("--layout", type=Path, help="Дополнительный JSON sfdisk для свободного места в начале или конце GPT")
    args = parser.parse_args()
    try:
        report = json.loads(args.report.read_text(encoding="utf-8-sig"))
        if args.mode == "list":
            if any(v is not None for v in (args.target, args.keep, args.space_gib, args.swap_gib, args.layout, args.journal)):
                parser.error("list принимает только путь отчёта")
            rows, chains = checked_inventory(report)
            for ref, row in rows.items():
                if row["type"] == "disk":
                    print(ref, row.get("model") or "?", row["size_bytes"], "bytes",
                          "children:", ", ".join(k for k in rows if k != ref and ref in chains[k]) or "—")
            return
        layout = json.loads(args.layout.read_text(encoding="utf-8-sig")) if args.layout else None
        preview = plan(report, args.mode, args.target, args.keep, args.space_gib, layout, args.swap_gib)
        if args.journal:
            preview_journal(args.journal, report, preview)
        print(json.dumps(preview, ensure_ascii=False, indent=2))
    except (OSError, ValueError, TypeError, KeyError) as err:
        parser.exit(1, f"Невозможно построить план: {err}\n")


if __name__ == "__main__":
    main()
