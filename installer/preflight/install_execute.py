"""Generate and optionally execute the ordered storage commands for section 4.4."""

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from install_plan import storage_layout

try:
    from installer.recovery import limine_snapper_sync as menu
except ImportError:  # direct script run from preflight/ without the repo root on sys.path
    sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
    from installer.recovery import limine_snapper_sync as menu


LUKS_NAME = "cryptroot"
EFI_PART_TYPE = "ef00"
SWAP_PART_TYPE = "8200"
ROOT_PART_TYPE = "8309"

MKINITCPIO_HOOKS = ("HOOKS=(base systemd keyboard autodetect microcode modconf "
                    "block sd-vconsole sd-encrypt filesystems)")

LIMINE_HOOK_TEXT = """\
[Trigger]
Operation = Install
Operation = Upgrade
Operation = Remove
Type = Path
Target = usr/lib/modules/*/vmlinuz
Target = usr/lib/initcpio/*

[Action]
Description = Синхронизация меню Limine RuryOS
When = PostTransaction
Exec = /usr/bin/python3 -I /usr/local/libexec/limine_snapper_sync.py --write
"""

LIMINE_SERVICE_TEXT = """\
[Unit]
Description=Синхронизация меню Limine RuryOS со снимками Snapper
After=local-fs.target
Wants=local-fs.target

[Service]
Type=oneshot
ExecStart=/usr/bin/python3 -I /usr/local/libexec/limine_snapper_sync.py --write

[Install]
WantedBy=multi-user.target
"""


def partition_path(device, number):
    """Return the partition device path, handling NVMe pN naming."""
    if device and device[-1].isdigit():
        return device + "p" + str(number)
    return device + str(number)


def install_mountpoint(mountpoint, root="/mnt"):
    """Map a final mountpoint to its install-time path under the install root."""
    if mountpoint == "/":
        return root
    return root + mountpoint


def _step(command, purpose, stage, irreversible=False):
    return {"command": command, "purpose": purpose, "stage": stage,
            "irreversible": irreversible}


def _write_step(path, text, purpose, stage, irreversible=False):
    return {"write": path, "text": text, "purpose": purpose, "stage": stage,
            "irreversible": irreversible}


def _copy_step(source, destination, purpose, stage, irreversible=False):
    return {"copy": [source, destination], "purpose": purpose, "stage": stage,
            "irreversible": irreversible}


def _apply(step, runner):
    """Perform one command, write or copy step and return its result entry."""
    if "write" in step:
        target = Path(step["write"])
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(step["text"], encoding="utf-8")
        return {"command": "write " + step["write"], "ran": True, "skipped_reason": ""}
    if "copy" in step:
        source, destination = (Path(item) for item in step["copy"])
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        return {"command": "copy " + str(source) + " -> " + step["copy"][1],
                "ran": True, "skipped_reason": ""}
    runner(shlex.split(step["command"]))
    return {"command": step["command"], "ran": True, "skipped_reason": ""}


def base_packages(profile="workstation", gpu="nvidia-open"):
    """Return the deterministic pacstrap package list (§3, §4.4, §7, §8).

    The GPU driver is a profile parameter: RTX 50xx (Blackwell) needs
    nvidia-open; nvidia remains available for older NVIDIA hardware.
    """
    if profile not in ("workstation", "developer"):
        raise ValueError("only workstation and developer profiles are implemented")
    if gpu not in ("nvidia-open", "nvidia"):
        raise ValueError("gpu must be nvidia-open or nvidia")
    names = {
        "base", "base-devel",
        "linux-cachyos", "linux-cachyos-lts",
        "linux-firmware", "amd-ucode",
        gpu,
        "btrfs-progs", "cryptsetup", "networkmanager", "efibootmgr",
        "limine", "snapper", "snap-pac", "cachyos-snapper-support",
        "sudo", "fish", "vim", "git",
    }
    from installer.storage import storage
    from installer.formats import formats
    names.update(storage.COMMANDS)
    names.update(formats.COMMANDS)
    return sorted(names)


def default_limine_text(layout, luks_uuid=None, swap_uuid=None, mapper=None):
    """Return /etc/default/limine with the verified CachyOS kernel command line.

    The command line follows installer 0.13.1 (session 34): with LUKS the
    root is addressed as /dev/mapper/cryptroot and the volume is unlocked by
    rd.luks.name=<luks uuid>=cryptroot (systemd sd-encrypt hook).
    """
    mapper = mapper or "/dev/mapper/" + LUKS_NAME
    root_sub = next(sub["subvolume"] for sub in layout["subvolumes"]
                    if sub["mountpoint"] == "/")
    parts = ["quiet", "zswap.enabled=0", "nowatchdog", "rw",
             "rootflags=subvol=" + root_sub]
    parts.append("rd.luks.name=" + (luks_uuid or "<LUKS_UUID>") + "=" + LUKS_NAME)
    parts.append("root=" + mapper)
    if any(part["type"] == "swap" for part in layout["partitions"]):
        parts.append("resume=UUID=" + (swap_uuid or "<SWAP_UUID>"))
    cmdline = " ".join(parts)
    return ('ESP_PATH="/boot"\n'
            'KERNEL_CMDLINE[default]="' + cmdline + '"\n'
            'BOOT_ORDER="*, *lts, *fallback, Snapshots"\n')


def sequence(layout, device, mode="clean", extent=None, start_number=1, *,
             luks_uuid=None, swap_uuid=None, hostname="ruryos", packages=None,
             install_root="/mnt"):
    """Return ordered dry-run steps that materialize layout and boot the system."""
    if not device.startswith("/dev/"):
        raise ValueError("device must be an absolute path under /dev")
    if not isinstance(install_root, str) or not install_root.startswith("/"):
        raise ValueError("install_root must be an absolute path")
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
    packages = packages if packages is not None else base_packages()
    if (not isinstance(packages, list) or not packages
            or any(not isinstance(pkg, str) or not pkg for pkg in packages)):
        raise ValueError("packages must be a non-empty list of names")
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
    steps.append(_step("mount " + mapper + " " + install_root, "Смонтировать Btrfs", "subvolumes"))
    for sub in layout["subvolumes"]:
        steps.append(_step("btrfs subvolume create " + install_root + sub["subvolume"],
                           "Подтом " + sub["subvolume"], "subvolumes"))
    steps.append(_step("umount " + install_root, "Отмонтировать перед финальным монтажом", "subvolumes"))
    for sub in layout["subvolumes"]:
        target = install_mountpoint(sub["mountpoint"], install_root)
        if target != install_root:
            steps.append(_step("mkdir -p " + target, "Каталог " + target, "mount"))
        steps.append(_step(
            "mount -o subvol=" + sub["subvolume"] + "," + mount_opts + " " + mapper + " " + target,
            "Смонтировать " + sub["mountpoint"], "mount"))
    steps.append(_step("mkdir -p " + install_root + "/boot", "Каталог " + install_root + "/boot", "mount"))
    steps.append(_step("mount " + efi + " " + install_root + "/boot", "EFI в " + install_root + "/boot", "mount"))
    if swap is not None:
        steps.append(_step("swapon " + partition_path(device, swap), "Включить подкачку", "mount"))

    steps.append(_write_step(install_root + "/etc/fstab",
                             fstab_text(layout, device, mapper) + "\n",
                             "Записать fstab", "fstab"))
    steps.append(_step("pacstrap -K " + install_root + " " + " ".join(packages),
                       "Установка базовой системы", "pacstrap"))
    steps.append(_write_step(install_root + "/etc/locale.gen",
                             "en_US.UTF-8 UTF-8\nru_RU.UTF-8 UTF-8\n",
                             "Локали en_US.UTF-8 и ru_RU.UTF-8", "locale"))
    steps.append(_step("arch-chroot " + install_root + " locale-gen", "Сгенерировать локали", "locale"))
    steps.append(_write_step(install_root + "/etc/locale.conf", "LANG=en_US.UTF-8\n",
                             "Основная локаль", "locale"))
    steps.append(_write_step(install_root + "/etc/hostname", hostname + "\n",
                             "Имя хоста " + hostname, "locale"))
    steps.append(_step("arch-chroot " + install_root + " systemctl enable NetworkManager",
                       "Сеть NetworkManager", "services"))
    steps.append(_step("arch-chroot " + install_root + " systemctl enable fstrim.timer",
                       "Еженедельный TRIM", "services"))
    steps.append(_write_step(install_root + "/etc/conf.d/snapper", 'SNAPPER_CONFIGS="root"\n',
                             "Конфигурация Snapper root", "snapper"))
    steps.append(_step("install -Dm644 " + install_root + "/etc/snapper/config-templates/cachyos-root "
                       + install_root + "/etc/snapper/configs/root",
                       "Шаблон cachyos-root", "snapper"))
    steps.append(_step("arch-chroot " + install_root + " systemctl enable snapper-cleanup.timer "
                       "snapper-timeline.timer",
                       "Таймеры Snapper", "snapper"))
    steps.append(_step("arch-chroot " + install_root + " snapper --no-dbus -c root create --description baseline",
                       "Базовый снимок", "snapper"))
    steps.append(_step("sed -i 's/^HOOKS=.*/" + MKINITCPIO_HOOKS + "/' "
                       + install_root + "/etc/mkinitcpio.conf",
                       "Хуки systemd с LUKS2 и Btrfs", "initramfs"))
    steps.append(_step("arch-chroot " + install_root + " mkinitcpio -P",
                       "Собрать initramfs обоих ядер", "initramfs"))
    steps.append(_step("mkdir -p " + install_root + "/boot/EFI/BOOT", "Каталог EFI/BOOT", "bootloader"))
    steps.append(_step("cp " + install_root + "/usr/share/limine/BOOTX64.EFI "
                       + install_root + "/boot/EFI/BOOT/BOOTX64.EFI",
                       "EFI-загрузчик Limine (fallback-путь)", "bootloader"))
    steps.append(_write_step(install_root + "/etc/default/limine",
                             default_limine_text(layout, luks_uuid, swap_uuid, mapper),
                             "Параметры ядра для Limine", "bootloader"))
    steps.append(_write_step(install_root + "/boot/limine.conf",
                             menu.menu_text((), (), boot_dir_name="private-ID"),
                             "Базовое меню Limine", "bootloader"))
    steps.append(_copy_step(str(Path(__file__).resolve().parents[1] / "recovery"
                                / "limine_snapper_sync.py"),
                            install_root + "/usr/local/libexec/limine_snapper_sync.py",
                            "Синхронизатор меню в целевую систему", "bootloader"))
    steps.append(_write_step(install_root + "/etc/pacman.d/hooks/99-rury-limine-sync.hook",
                             LIMINE_HOOK_TEXT,
                             "Хук перегенерации меню после ядер", "bootloader"))
    steps.append(_write_step(install_root + "/etc/systemd/system/rury-limine-sync.service",
                             LIMINE_SERVICE_TEXT,
                             "Служба синхронизации меню при загрузке", "bootloader"))
    steps.append(_step("arch-chroot " + install_root + " systemctl enable rury-limine-sync.service",
                       "Включить синхронизацию меню", "bootloader"))
    steps.append(_step("python3 -I " + install_root + "/usr/local/libexec/limine_snapper_sync.py --write "
                       "--root " + install_root + " --boot " + install_root + "/boot",
                       "Сгенерировать меню с хэшами и снимками", "bootloader"))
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
        "fstab": {"description": "Запись fstab", "depends": ["mount"]},
        "pacstrap": {"description": "Установка базовой системы", "depends": ["fstab"]},
        "locale": {"description": "Локали и имя хоста", "depends": ["pacstrap"]},
        "services": {"description": "Службы NetworkManager и fstrim", "depends": ["pacstrap"]},
        "snapper": {"description": "Snapper и базовый снимок", "depends": ["pacstrap"]},
        "initramfs": {"description": "initramfs с LUKS2 и Btrfs", "depends": ["pacstrap"]},
        "bootloader": {"description": "Limine, меню и снимки",
                       "depends": ["initramfs", "snapper"]},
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
        if "write" in step:
            command = "write " + step["write"]
        elif "copy" in step:
            command = "copy " + step["copy"][0] + " -> " + step["copy"][1]
        else:
            command = step["command"]
        lines.append(command + marker + "  # " + step["purpose"])
    return "\n".join(lines)


def execute(steps, run=None, confirm=None):
    """Run safe steps; ask confirm(step) before each irreversible step."""
    runner = run or (lambda argv: subprocess.run(argv, check=True))
    results = []
    for step in steps:
        if step["irreversible"] and (confirm is None or not confirm(step)):
            results.append({"command": step.get("command", ""), "ran": False,
                            "skipped_reason": "requires confirmation"})
            continue
        results.append(_apply(step, runner))
    return results


def run_staged(steps, journal, run=None, confirm=None):
    """Execute steps grouped by stage, recording progress in journal."""
    runner = run or (lambda argv: subprocess.run(argv, check=True))
    results = []
    for name, group in group_steps(steps):
        stage = journal.data["stages"][name]
        if stage["status"] == "DONE":
            for step in group:
                results.append({"command": step.get("command", ""), "ran": False,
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
                results.append(_apply(step, runner))
            except (OSError, subprocess.SubprocessError) as exc:
                results.append({"command": step.get("command", ""), "ran": False,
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
