# Сессия 107 · Реальное исполнение установщика в UEFI-VM (M03-T04/T05)

Дата: 2027-01-01 · Среда: QEMU 11.2.0 (собран пользовательски из пакетов Arch, KVM), CachyOS live ISO 261123 (SHA-256 сверен), гость 8 vCPU / 8 ГБ, диск vda 24 ГБ (qcow2).

## Результат

Полная последовательность установщика исполнена на одноразовом диске:
1. linux_audit.py → hardware-report.json (vda=block-5).
2. install_plan.py clean → план: EFI 4G vfat + LUKS2 Btrfs 20G, Limine, два ядра.
3. install_execute sequence() + run_staged() + Journal: sgdisk (zap/clear/EFI/root) → cryptsetup luksFormat/open (пароль через stdin) → mkfs.vfat/mkfs.btrfs → 10 подтомов → монтажи → fstab → pacstrap → …
4. pacstrap -K: 753 пакета (base/base-devel, linux-cachyos + linux-cachyos-lts, linux-firmware, amd-ucode, nvidia-open, §7/§8 утилиты, limine, snapper…) — продолжается проверка ключей на момент записи черновика.

## Найденные и исправленные дефекты (реальный прогон)

- Journal.create(str) → AttributeError ('str' has no 'parent'): путь не приводился к Path. Исправлено (Path в __init__) + регрессионный тест. Коммит c4dfd10.
- Плейсхолдер <LUKS_UUID> в cmdline: UUID LUKS неизвестен до разметки. Добавлены substitute_placeholder() и probe_luks_uuid() в limine_snapper_sync (автоподстановка при --write по /proc/mounts+lsblk+blkid) + 4 теста. Коммит 4dac6c4.
- live-ISO pacman: DisableDownloadTimeout активен (зависания зеркал навсегда), XferCommand без -s заливает serial-консоль прогрессом на каждый файл, -C - (resume) несовместим с простым HTTP-сервером без Range. Для установленной системы проект уже убирает DisableDownloadTimeout (сессия 59); для live-среды зафиксирована команда настройки.

## Метод доставки пакетов (воспроизводимо)

- Гость медленно ходит в интернет через slirp. На хосте собрано локальное зеркало: точный список (753 файла) снят с pacman гостя ('--print-format %r %n-%v-%a.pkg.tar.zst'), файлы взяты из кэша хоста + докачаны с mirror.init7.net/cdn77.cachyos.org, сложены в pkgs/<repo>/ + добавлены .sig и <repo>.db. Раздача через python http.server (хост), в госте Server = http://10.0.2.2:8765/pkgs/$repo первым в списке. Итог: 1280 МБ скачаны за 9 с (147 МБ/с).

## Ограничения

- Проверка ключей в гостевой VM медленная (~4–11 пак/мин) — ограничение CPU гостя (модель CPU по умолчанию); для повторов рекомендуется -cpu host.
- Реальное исполнение — только clean-режим на одном диске; second/dual остаются dry-run.

## Следующая проверка

- Завершение pacstrap, chroot-стадии (locale/services/snapper/initramfs/bootloader), перезагрузка гостя с OVMF, вход по LUKS, doctor: limine_linux-cachyos=true, меню снимков.