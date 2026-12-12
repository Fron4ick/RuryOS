"""Build a credential-free fragment for the isolated two-VDI EFI test rig.

Never invoke an installer or resolve arbitrary report IDs to real device paths.
The caller must independently verify VirtualBox attachments and live SATA paths.
"""
from install_plan import checked_inventory, plan


def vm_profile(report):
    rows, _ = checked_inventory(report)
    disks = [r for r in rows.values() if r["type"] == "disk"]
    if len(disks) != 2 or any((r.get("model") or "").strip() != "VBOX HARDDISK"
                              or r["size_bytes"] != 64 * 2**30 for r in disks):
        raise ValueError("Expected two 64 GiB VirtualBox disks")
    keep = [r for r in disks if r.get("rotational") is True and r.get("read_only") is True]
    targets = [r for r in disks if r.get("rotational") is False]
    if len(keep) != 1 or len(targets) != 1:
        raise ValueError("Expected protected HDD and separate SSD")
    preview = plan(report, "second", targets[0]["ref"], keep[0]["ref"])
    layout = preview["storage_layout"]
    esp, root = layout["partitions"]
    if root.get("encryption") != "LUKS2":
        raise ValueError("Expected encrypted root")
    return {
        "install_type": "simple", "device": "/dev/sdb",
        "bootloader": layout["bootloader"], "fs_name": layout["fs_name"],
        "partitions": [
            {"name": "/dev/sdb1", "mountpoint": "/boot", "size": f"{esp['size_gib']}G",
             "fs_name": "vfat", "type": "boot"},
            {"name": "/dev/sdb2", "mountpoint": "/", "size": "100%", "type": "root"},
        ],
        "subvolumes": [{k: sub[k] for k in ("subvolume", "mountpoint")}
                       for sub in layout["subvolumes"]],
        "kernel": "linux-cachyos linux-cachyos-lts", "desktop": "cosmic",
        "timezone": "Asia/Yekaterinburg", "hostname": "rury-vm", "user_name": "fron",
        "os_prober": False, "carry_network": False,
    }


def check_ports(sysfs, paths):
    """Bind the preselected device to this rig's ports, independently of block IDs."""
    if (sysfs / "class/dmi/id/product_name").read_text().strip() != "VirtualBox":
        raise ValueError("Not VirtualBox")
    if not (sysfs / "firmware/efi").is_dir():
        raise ValueError("Expected EFI")
    for port, name, flag in [(1, "sda", "1"), (2, "sdb", "0")]:
        link = paths / f"pci-0000:00:0d.0-ata-{port}"
        if link.resolve(strict=True) != paths.parent.parent / name:
            raise ValueError("Unexpected SATA mapping")
        disk = sysfs / "block" / name
        for key in ("ro", "queue/rotational"):
            if (disk / key).read_text().strip() != flag:
                raise ValueError(f"Unexpected {name} {key}")


def live_fragment():
    from pathlib import Path
    import linux_audit
    check_ports(Path("/sys"), Path("/dev/disk/by-path"))
    return vm_profile(linux_audit.collect())


if __name__ == "__main__":
    import json
    import sys
    try:
        print(json.dumps(live_fragment(), indent=2))
    except (OSError, ValueError, KeyError, TypeError) as exc:
        sys.exit(f"VM profile refused: {exc}")
