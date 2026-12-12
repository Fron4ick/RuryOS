#!/usr/bin/bash
set -euo pipefail
args=()
for arg in "$@"; do
    if [[ "$arg" == btrfs-assistant-git ]]; then
        arg=btrfs-assistant
        echo "VM: btrfs-assistant-git -> btrfs-assistant" >&2
        [[ $(findmnt -no FSTYPE /mnt) == btrfs ]]
        [[ $(findmnt -no SOURCE /mnt) == /dev/mapper/cryptroot* ]]
        mount -o remount,compress=zstd:3 /mnt
    fi
    args+=("$arg")
done
exec /run/rury34/pacstrap.real "${args[@]}"
