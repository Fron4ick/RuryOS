"""Generate and optionally execute the ordered storage commands for section 4.4."""

import argparse
import json
import shlex
import subprocess

from install_plan import storage_layout


LUKS_NAME = "cryptroot"
EFI_PART_TYPE = "ef00"
SWAP_PART_TYPE = "8200"
ROOT_PART_TYPE = "8309"


def partition_path(device, number):
    """Return the partition device path, handling NVMe pN naming."""
    if device and device[-1].isdigit():
        return device + "p" + str(number)
    return device + str(number)


def install_mountpoint(mountpoint):
    """Map a final mountpoint to its install-time path under /mnt."""
    if mountpoint == "/":
        return "/mnt"
    return "/mnt" + mountpoint


def _step(command, purpose, stage, irreversible=False):
    return {"command": command, "purpose": purpose, "stage": stage,
            "irreversible": irreversible}


def sequence(layout, device, mode="clean", extent=None, start_number=1):
    """Return ordered dry-run steps that materialize layout on device."""
    if not device.startswith("/dev/"):
        raise ValueError("device must be an absolute path under /dev")
    if mode not in ("clean", "second", "dual"):
        raise ValueError("only clean, second and dual modes are implemented")
    if mode == "dual":
        if (extent is None or type(extent.get("first_sector")) is not int
                or type(extent.get("sector_count")) is not int):
            raise ValueError("dual mode requires the free extent")
        if start_number < 1:
            raise ValueError("start_number must be a positive partition number")
    elif extent is not None or start_number != 1:
        raise ValueError("extent and start_number apply only to dual mode")
    partitions = layout["partitions"]
    boot_idx = swap_idx = root_idx = None
    for idx, part in enumerate(partitions):
        if part["type"] == "boot":
            boot_idx = idx
        elif part["type"] == "swap":
            swap_idx = idx
        elif part["type"] == "root":
            root_idx = idx
    if boot_idx is None or root_idx is None:
        raise ValueError("layout must contain boot and root partitions")
    boot = start_number + boot_idx
    swap = start_number + swap_idx if swap_idx is not None else None
    root = start_number + root_idx

    steps = []
    efi = partition_path(device, boot)
    if mode in ("clean", "second"):
        steps.append(_step("sgdisk --zap-all " + device, "Стереть таблицу разделов", "partition", True))
        steps.append(_step("sgdisk --clear " + device, "Создать GPT", "partition", True))
        steps.append(_step(
            "sgdisk -n {}:0:+{}G -t {}:{} -c {}:EFI {}".format(
                boot, partitions[boot_idx]["size_gib"], boot, EFI_PART_TYPE, boot, device),
            "EFI-раздел", "partition", True))
        if swap is not None:
            steps.append(_step(
                "sgdisk -n {}:0:+{}G -t {}:{} -c {}:swap {}".format(
                    swap, partitions[swap_idx]["size_gib"], swap, SWAP_PART_TYPE, swap, device),
                "Раздел подкачки", "partition", True))
        steps.append(_step(
            "sgdisk -n {}:0:0 -t {}:{} -c {}:cryptroot {}".format(
                root, root, ROOT_PART_TYPE, root, device),
            "Корневой раздел LUKS", "partition", True))
    else:
        first = extent["first_sector"]
        esp = partitions[boot_idx]["size_gib"] * 2097152
        steps.append(_step(
            "sgdisk -n {}:{}:+{} -t {}:{} -c {}:EFI {}".format(
                boot, first, esp, boot, EFI_PART_TYPE, boot, device),
            "EFI-раздел в свободном интервале", "partition", True))
        if swap is not None:
            sw = partitions[swap_idx]["size_gib"] * 2097152
            steps.append(_step(
                "sgdisk -n {}:0:+{} -t {}:{} -c {}:swap {}".format(
                    swap, sw, swap, SWAP_PART_TYPE, swap, device),
                "Раздел подкачки", "partition", True))
        steps.append(_step(
            "sgdisk -n {}:0:0 -t {}:{} -c {}:cryptroot {}".format(
                root, root, ROOT_PART_TYPE, root, device),
            "Корневой раздел LUKS", "partition", True))

    crypt = partition_path(device, root)
    mapper = "/dev/mapper/" + LUKS_NAME
    steps.append(_step("cryptsetup luksFormat --type luks2 " + crypt, "Зашифровать корень", "encrypt", True))
    steps.append(_step("cryptsetup open " + crypt + " " + LUKS_NAME, "Открыть том", "encrypt"))
    steps.append(_step("mkfs.vfat -F 32 " + efi, "EFI (FAT32)", "filesystem", True))
    if swap is not None:
        steps.append(_step("mkswap " + partition_path(device, swap), "Подкачка", "filesystem", True))
    steps.append(_step("mkfs.btrfs -L ruryos " + mapper, "Btrfs", "filesystem", True))

    mount_opts = layout.get("mount_opts", "compress=zstd:3,noatime")
    steps.append(_step("mount " + mapper + " /mnt", "Смонтировать Btrfs", "subvolumes"))
    for sub in layout["subvolumes"]:
        steps.append(_step("btrfs subvolume create /mnt" + sub["subvolume"],
                           "Подтом " + sub["subvolume"], "subvolumes"))
    steps.append(_step("umount /mnt", "Отмонтировать перед финальным монтажом", "subvolumes"))
    for sub in layout["subvolumes"]:
        target = install_mountpoint(sub["mountpoint"])
        if target != "/mnt":
            steps.append(_step("mkdir -p " + target, "Каталог " + target, "mount"))
        steps.append(_step(
            "mount -o subvol=" + sub["subvolume"] + "," + mount_opts + " " + mapper + " " + target,
            "Смонтировать " + sub["mountpoint"], "mount"))
    steps.append(_step("mkdir -p /mnt/boot", "Каталог /mnt/boot", "mount"))
    steps.append(_step("mount " + efi + " /mnt/boot", "EFI в /mnt/boot", "mount"))
    if swap is not None:
        steps.append(_step("swapon " + partition_path(device, swap), "Включить подкачку", "mount"))
    return steps


def fstab_lines(layout, device, mapper=None):
    """Return /etc/fstab lines for layout on device (dry-run, never writes)."""
    mapper = mapper or "/dev/mapper/" + LUKS_NAME
    mount_opts = layout.get("mount_opts", "compress=zstd:3,noatime")
    lines = []
    for sub in layout["subvolumes"]:
        opts = "subvol=" + sub["subvolume"] + "," + mount_opts
        lines.append("{}\t{}\tbtrfs\t{}\t0 0".format(mapper, sub["mountpoint"], opts))
    number = 0
    for part in layout["partitions"]:
        number += 1
        if part["type"] == "boot":
            lines.append("{}\t/boot\tvfat\tdefaults\t0 2".format(partition_path(device, number)))
        elif part["type"] == "swap":
            lines.append("{}\tnone\tswap\tdefaults\t0 0".format(partition_path(device, number)))
    return lines


def fstab_text(layout, device, mapper=None):
    """Return the complete fstab as text for layout on device."""
    return "\n".join(fstab_lines(layout, device, mapper))


def journal_stages():
    """Return the stage DAG for Journal.create."""
    return {
        "partition": {"description": "Разметка диска"},
        "encrypt": {"description": "Шифрование LUKS2", "depends": ["partition"]},
        "filesystem": {"description": "Файловые системы", "depends": ["encrypt"]},
        "subvolumes": {"description": "Подтома Btrfs", "depends": ["filesystem"]},
        "mount": {"description": "Монтирование", "depends": ["subvolumes"]},
    }


def group_steps(steps):
    """Group consecutive steps by stage into ordered (stage, [steps]) pairs."""
    groups = []
    for step in steps:
        name = step["stage"]
        if not groups or groups[-1][0] != name:
            groups.append((name, []))
        groups[-1][1].append(step)
    return groups


def stage_summary(steps):
    """Return {stage: count} totals across the step list."""
    totals = {}
    for step in steps:
        totals[step["stage"]] = totals.get(step["stage"], 0) + 1
    return totals


def irreversible(steps):
    """Return the steps that need explicit user confirmation."""
    return [step for step in steps if step["irreversible"]]


def render(steps):
    """Return the steps as a readable dry-run script."""
    lines = []
    for step in steps:
        marker = " [confirm]" if step["irreversible"] else ""
        lines.append(step["command"] + marker + "  # " + step["purpose"])
    return "\n".join(lines)


def execute(steps, run=None, confirm=None):
    """Run safe steps; ask confirm(step) before each irreversible step."""
    runner = run or (lambda argv: subprocess.run(argv, check=True))
    results = []
    for step in steps:
        if step["irreversible"] and (confirm is None or not confirm(step)):
            results.append({"command": step["command"], "ran": False,
                            "skipped_reason": "requires confirmation"})
            continue
        argv = shlex.split(step["command"])
        runner(argv)
        results.append({"command": step["command"], "ran": True, "skipped_reason": ""})
    return results


def run_staged(steps, journal, run=None, confirm=None):
    """Execute steps grouped by stage, recording progress in journal."""
    runner = run or (lambda argv: subprocess.run(argv, check=True))
    results = []
    for name, group in group_steps(steps):
        stage = journal.data["stages"][name]
        if stage["status"] == "DONE":
            for step in group:
                results.append({"command": step["command"], "ran": False,
                                "skipped_reason": "already done"})
            continue
        journal.set(name, "RUNNING")
        ok = True
        reason = ""
        for step in group:
            if step["irreversible"] and (confirm is None or not confirm(step)):
                results.append({"command": step["command"], "ran": False,
                                "skipped_reason": "requires confirmation"})
                ok = False
                reason = "requires confirmation"
                break
            try:
                runner(shlex.split(step["command"]))
                results.append({"command": step["command"], "ran": True,
                                "skipped_reason": ""})
            except subprocess.SubprocessError as exc:
                results.append({"command": step["command"], "ran": False,
                                "skipped_reason": type(exc).__name__})
                ok = False
                reason = type(exc).__name__
                break
        journal.set(name, "DONE" if ok else "FAILED", {} if ok else {"reason": reason})
        if not ok:
            break
    return results


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("device", help="Whole-disk device, e.g. /dev/sda or /dev/nvme0n1")
    parser.add_argument("--json", help="Path to a plan JSON produced by install_plan")
    parser.add_argument("--mode", default="clean", help="Install mode (only clean and second)")
    args = parser.parse_args(argv)
    if args.json:
        with open(args.json, "r", encoding="utf-8") as stream:
            data = json.load(stream)
        layout = data.get("storage_layout", data)
    else:
        layout = storage_layout(500 * 2**30)
    print(render(sequence(layout, args.device, args.mode)))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())