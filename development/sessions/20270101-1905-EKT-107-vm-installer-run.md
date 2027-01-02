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

## Загрузка установленной системы (OVMF) и doctor

Гость перезагружен с прошивкой OVMF (edk2) без ISO: Limine 12.12.0 (UEFI) нашёл конфиг, автозагрузка по default_entry, ядро 7.3.9-1-cachyos стартовало с консоли ttyS0, sd-encrypt запросил пароль (rd.luks.name с фактическим UUID), корень — /dev/mapper/cryptroot[/@] (btrfs, compress=zstd:3). Вход root выполнен. Проверки на установленной системе:

- uname -r: 7.3.9-1-cachyos; hostname ruryos; machine-id 3b2a721a… (стабильный).
- /boot: приватный каталог 3b2a721a…/ с vmlinuz/initramfs обоих ядер, amd-ucode.img, EFI/.
- rury-limine-sync.service: отработала при загрузке (exit 0/SUCCESS) — меню перегенерировано на живой системе.
- snapper: базовый снимок №1 (baseline) присутствует.
- doctor (update_check.audit) на установленной системе: limine_linux-cachyos=true, limine_linux-cachyos-lts=true, esp_mounted=true, pacman_consistent=true, no_reboot_needed=true, graphical.target=true.

## Дефекты, найденные только реальным прогоном (исправлены, с тестами)

1. Journal.create не приводил путь-строку к Path (AttributeError) — c4dfd10.
2. Плейсхолдер <LUKS_UUID> оставался в cmdline: добавлены substitute_placeholder() и probe_luks_uuid() (lsblk + sysfs-фолбэк по /sys/block/dm-*/slaves) — 4dac6c4, 52023ef.
3. Хэши в путях мешали доктору и загрузчику одновременно: хэши перенесены в директивы comment: (валидны в Limine), пути чистые; парсер doctor читает оба формата — 6b366f3.
4. default_entry=1 указывал на каталог /CachyOS → автозагрузка отключалась: добавлен default_entry: CachyOS/linux-cachyos — 07b9be9.
5. При неопределённом boot-устройстве Limine ищет конфиг в /EFI/BOOT/limine.conf: sync теперь пишет fallback-копию — 07b9be9.
6. Для отладки в меню добавлены serial: yes/verbose: yes вручную (не входят в генератор).

## Ограничения

- Проверка ключей/целостности в гостевой VM медленная (~4–11 пак/мин) — ограничение однопоточного gpg в госте; для повторов рекомендуется -cpu host (применено) и cache=unsafe.
- Реальное исполнение — clean-режим на одном диске; second/dual остаются dry-run.
- Установщик не задаёт пароль root и не создаёт пользователя (в тесте пароль задан вручную: chroot chpasswd). Зазор задокументирован в HANDOFF.
- В live-ISO pacman включён DisableDownloadTimeout и прогресс XferCommand без -s: для повторов в live применять правки из протокола.

## Следующая проверка

- Прогон second/dual на втором диске; автономный комплект (offline_kit) в VM без сети; снимок Snapper в меню Limine и загрузка из снимка.