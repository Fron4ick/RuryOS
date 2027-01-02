#!/usr/bin/env python3
"""RuryOS Limine menu synchronizer (M03-T04/T05, sections 4.4 and 4.5).

Generates /boot/limine.conf in the private-directory convention that
installer/recovery/update_check.py validates with entries()/bootable():

    //linux-cachyos
        protocol: linux
        path: boot():/<dir>/linux-cachyos/vmlinuz#<blake2b hex 128>
        module_path: boot():/<dir>/linux-cachyos/initramfs#<blake2b hex 128>
        cmdline: ...

Snapshots are nested one level deeper: //Snapshots -> ///<N> -> ////<kernel>.

Dry-run by default: prints the generated menu and writes nothing. With
--write the kernel and initramfs images are copied under the boot directory
and limine.conf is replaced atomically.

CLI: python3 -I installer/recovery/limine_snapper_sync.py --write --root /mnt --boot /mnt/boot
"""

import argparse
import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path


KERNELS = ("linux-cachyos", "linux-cachyos-lts")
FALLBACK_BOOT_DIR = "private-ID"


def blake2b_hex(path):
    """Return the lowercase BLAKE2b hexdigest of the file contents."""
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "blake2b").hexdigest()


def boot_dir(root, machine_id=None):
    """Return the private boot directory name; fall back when machine-id is absent."""
    candidate = machine_id
    if candidate is None:
        try:
            candidate = (root / "etc/machine-id").read_text(encoding="utf-8").strip()
        except OSError:
            candidate = ""
    if not candidate or not re.fullmatch(r"[a-zA-Z0-9_-]+", candidate):
        return FALLBACK_BOOT_DIR
    return candidate


def kernel_versions(root):
    """Map installed kernels to release dirs under usr/lib/modules."""
    versions = {}
    modules = root / "usr/lib/modules"
    for base in sorted(modules.glob("*/pkgbase")):
        try:
            name = base.read_text(encoding="utf-8").strip()
        except OSError:
            continue
        if name not in KERNELS or not (base.parent / "modules.dep").is_file() or not (base.parent / "vmlinuz").is_file():
            continue
        if name in versions:
            raise ValueError("Несколько версий ядра " + name)
        versions[name] = base.parent.name
    return versions


def default_cmdline(root, fallback=""):
    """Read KERNEL_CMDLINE[default] from /etc/default/limine (assign or append form)."""
    path = root / "etc/default/limine"
    try:
        lines = path.read_text(encoding="utf-8").splitlines()
    except OSError:
        return fallback
    values = []
    for line in lines:
        match = re.match(r"\s*KERNEL_CMDLINE\[default\](\+)?=\s*(.*?)\s*$", line)
        if not match:
            continue
        value = match.group(2).strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if match.group(1):
            if value:
                values.append(value)
        else:
            values = [value]
    return " ".join(value for value in values if value) or fallback


def substitute_placeholder(cmdline, luks_uuid):
    """Подставить фактический UUID вместо плейсхолдера <LUKS_UUID> в cmdline."""
    if luks_uuid and "<LUKS_UUID>" in cmdline:
        return cmdline.replace("<LUKS_UUID>", luks_uuid)
    return cmdline


def probe_luks_uuid(root, mounts_path="/proc/mounts", sys_path="/sys/block", run=None):
    """UUID LUKS-раздела, на котором смонтирован корень, или None."""
    def tool(argv):
        if run is not None:
            return run(argv)
        try:
            result = subprocess.run(argv, capture_output=True, text=True, timeout=15)
            return result.stdout.strip() if result.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            return None

    target = str(Path(root).resolve())
    device = None
    try:
        lines = Path(mounts_path).read_text(encoding="utf-8").splitlines()
    except OSError:
        return None
    for line in lines:
        parts = line.split()
        if (len(parts) >= 2 and parts[1] == target
                and parts[0].startswith("/dev/mapper/")):
            device = parts[0]
            break
    if device is None:
        return None
    backing = tool(["lsblk", "-no", "PKNAME", device])
    if not backing:
        # lsblk не всегда отдаёт PKNAME для dm-устройств; смотрим slaves в sysfs.
        dm_name = device.rsplit("/", 1)[-1]
        for dm in sorted(Path(sys_path).glob("dm-*")):
            try:
                name = (dm / "dm" / "name").read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if name != dm_name:
                continue
            slaves = sorted((dm / "slaves").glob("*"))
            if slaves:
                backing = slaves[0].name
                break
    if not backing:
        return None
    return tool(["blkid", "-s", "UUID", "-o", "value", "/dev/" + backing]) or None


def snapshot_cmdline(cmdline, number):
    """Rewrite rootflags so the kernel boots the snapshot subvolume."""
    subvolume = "rootflags=subvol=/@snapshots/" + str(number) + "/snapshot"
    if re.search(r"rootflags=subvol=\S+", cmdline):
        return re.sub(r"rootflags=subvol=\S+", subvolume, cmdline)
    return (cmdline + " " + subvolume).strip()


def entry_text(kernel, boot_dir_name, vmlinuz_hash, initramfs_hash, cmdline, indent="  "):
    """Return one level-2 kernel entry, bootable by Limine and doctor-verifiable.

    Limine не понимает фрагменты #hash в путях, поэтому пути чистые, а хэши
    вынесены в строки-комментарии (# vmlinuz-hash: / # initramfs-hash:),
    которые читает update_check.entries()/bootable().
    """
    return "\n".join([
        indent + "//" + kernel,
        indent + "  comment: vmlinuz-hash=" + vmlinuz_hash,
        indent + "  comment: initramfs-hash=" + initramfs_hash,
        indent + "  protocol: linux",
        indent + "  path: boot():/" + boot_dir_name + "/" + kernel + "/vmlinuz",
        indent + "  module_path: boot():/" + boot_dir_name + "/" + kernel + "/initramfs",
        indent + "  cmdline: " + cmdline,
    ])


def snapshot_entry_text(number, kernel, boot_dir_name, vmlinuz_hash, initramfs_hash,
                        cmdline, indent="  "):
    """Return one ///<number> + ////<kernel> block for a bootable snapshot."""
    return "\n".join([
        indent + "///" + str(number),
        indent * 2 + "////" + kernel,
        indent * 2 + "  comment: vmlinuz-hash=" + vmlinuz_hash,
        indent * 2 + "  comment: initramfs-hash=" + initramfs_hash,
        indent * 2 + "  protocol: linux",
        indent * 2 + "  path: boot():/" + boot_dir_name + "/snapshots/" + str(number) + "/" + kernel + "/vmlinuz",
        indent * 2 + "  module_path: boot():/" + boot_dir_name + "/snapshots/" + str(number) + "/" + kernel + "/initramfs",
        indent * 2 + "  cmdline: " + cmdline,
    ])


def menu_text(kernel_blocks=(), snapshot_blocks=(), *, timeout=10,
              remember_last_entry=False, os_title="CachyOS", boot_dir_name="private-ID"):
    """Assemble the complete limine.conf in the RuryOS convention."""
    lines = ["# Limine boot loader configuration (RuryOS)", "timeout: " + str(timeout),
             "default_entry: " + os_title + "/" + KERNELS[0]]
    if remember_last_entry:
        lines.append("remember_last_entry: yes")
    lines.append("")
    lines.append("/" + os_title)
    lines.append("  comment: machine-id=" + boot_dir_name)
    for block in kernel_blocks:
        lines.append(block)
        lines.append("")
    if snapshot_blocks:
        lines.append("  //Snapshots")
        lines.append("")
        for block in snapshot_blocks:
            lines.append(block)
            lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def snapshot_kernels(root):
    """Map snapshot number -> {kernel: release} from /.snapshots/*/snapshot."""
    result = {}
    base = root / ".snapshots"
    if not base.is_dir():
        return result
    for entry in sorted(base.iterdir()):
        if not entry.is_dir() or not re.fullmatch(r"[0-9]+", entry.name):
            continue
        snapshot = entry / "snapshot"
        if not (snapshot / "info.xml").is_file():
            continue
        found = {}
        modules = snapshot / "usr/lib/modules"
        for base_file in sorted(modules.glob("*/pkgbase")):
            try:
                name = base_file.read_text(encoding="utf-8").strip()
            except OSError:
                continue
            if name not in KERNELS or not (base_file.parent / "modules.dep").is_file() or not (base_file.parent / "vmlinuz").is_file():
                continue
            if name in found:
                raise ValueError("Снимок " + entry.name + ": несколько версий ядра " + name)
            found[name] = base_file.parent.name
        if found:
            result[int(entry.name)] = found
    return result


def sync(root, boot, *, cmdline=None, machine_id=None, write=False, luks_uuid=None):
    """Discover kernels and snapshots, hash images and (re)generate the menu."""
    root = Path(root)
    boot = Path(boot)
    name = boot_dir(root, machine_id)
    base_cmdline = cmdline if cmdline is not None else default_cmdline(root)
    if luks_uuid is None and "<LUKS_UUID>" in base_cmdline:
        luks_uuid = probe_luks_uuid(root)
    base_cmdline = substitute_placeholder(base_cmdline, luks_uuid)
    kernel_blocks = []
    snapshot_blocks = []
    copies = []
    entries = []
    snapshots = []
    for kernel in KERNELS:
        release = kernel_versions(root).get(kernel)
        if release is None:
            continue
        vmlinuz = root / "usr/lib/modules" / release / "vmlinuz"
        initramfs = boot / ("initramfs-" + kernel + ".img")
        if not initramfs.is_file():
            continue
        vmlinuz_hash = blake2b_hex(vmlinuz)
        initramfs_hash = blake2b_hex(initramfs)
        kernel_blocks.append(entry_text(kernel, name, vmlinuz_hash, initramfs_hash,
                                        base_cmdline))
        entries.append({"kernel": kernel, "release": release,
                        "vmlinuz_hash": vmlinuz_hash, "initramfs_hash": initramfs_hash})
        copies.append((vmlinuz, boot / name / kernel / "vmlinuz"))
        copies.append((initramfs, boot / name / kernel / "initramfs"))
    for number, found in sorted(snapshot_kernels(root).items()):
        for kernel in KERNELS:
            release = found.get(kernel)
            if release is None:
                continue
            vmlinuz = root / ".snapshots" / str(number) / "snapshot" / "usr/lib/modules" / release / "vmlinuz"
            initramfs = boot / ("initramfs-" + kernel + ".img")
            if not initramfs.is_file():
                continue
            vmlinuz_hash = blake2b_hex(vmlinuz)
            initramfs_hash = blake2b_hex(initramfs)
            snapshot_blocks.append(snapshot_entry_text(
                number, kernel, name, vmlinuz_hash, initramfs_hash,
                snapshot_cmdline(base_cmdline, number)))
            snapshots.append({"number": number, "kernel": kernel, "release": release,
                              "vmlinuz_hash": vmlinuz_hash,
                              "initramfs_hash": initramfs_hash})
            copies.append((vmlinuz, boot / name / "snapshots" / str(number) / kernel / "vmlinuz"))
            copies.append((initramfs, boot / name / "snapshots" / str(number) / kernel / "initramfs"))
    text = menu_text(kernel_blocks, snapshot_blocks, boot_dir_name=name)
    written = []
    if write:
        for source, destination in copies:
            destination.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source, destination)
            written.append(str(destination))
        config = boot / "limine.conf"
        with tempfile.NamedTemporaryFile(dir=config.parent, prefix=".limine.",
                                         delete=False) as handle:
            temporary = Path(handle.name)
        try:
            temporary.write_text(text, encoding="utf-8")
            os.replace(temporary, config)
        finally:
            temporary.unlink(missing_ok=True)
        written.append(str(config))
        # Копия по fallback-пути UEFI: Limine ищет /EFI/BOOT/limine.conf,
        # когда не может определить своё загрузочное устройство.
        fallback = boot / "EFI" / "BOOT" / "limine.conf"
        fallback.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(config, fallback)
        written.append(str(fallback))
    return {"menu": text, "boot_dir": name, "entries": entries,
            "snapshots": snapshots, "written": written}


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Синхронизация меню Limine с ядрами и снимками Snapper (сухой прогон по умолчанию)",
        epilog="Пример: python3 -I installer/recovery/limine_snapper_sync.py --write --root /mnt --boot /mnt/boot")
    parser.add_argument("--root", default="/",
                        help="Корень системы (в установщике /mnt)")
    parser.add_argument("--boot", default="/boot",
                        help="Каталог ESP с limine.conf (по умолчанию /boot)")
    parser.add_argument("--machine-id",
                        help="Имя закрытого каталога вместо /etc/machine-id")
    parser.add_argument("--write", action="store_true",
                        help="Скопировать образы и атомарно заменить limine.conf")
    args = parser.parse_args(argv)
    try:
        report = sync(Path(args.root), Path(args.boot),
                      machine_id=args.machine_id, write=args.write)
    except (OSError, ValueError) as exc:
        parser.exit(2, "Невозможно синхронизировать меню: " + str(exc) + "\n")
    if args.write:
        print("Записано файлов: " + str(len(report["written"])))
        for path in report["written"]:
            print(path)
    else:
        print(report["menu"], end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
