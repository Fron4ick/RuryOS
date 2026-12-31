# 30 декабря 2026 · 01:02 ЕКТ · 65 · M03-T04 / M03-T05 (dry-run исполнитель разметки)

## Результат

Добавлен первый шаг исполнителя операций установщика — модуль `installer/preflight/install_execute.py`, который по плану разметки §4.4 формирует упорядоченную последовательность команд в режиме dry-run (ничего не выполняет):

- `partition_path(device, number)` — имя раздела с учётом NVMe (`pN`) и SATA (`N`).
- `install_mountpoint(mountpoint)` — преобразует финальную точку монтирования в установочный путь под `/mnt`.
- `sequence(layout, device, mode="clean")` — шаги: `sgdisk --zap-all/--clear`, создание EFI (`ef00`), необязательного swap (`8200`) и корневого LUKS-раздела (`8309`); `cryptsetup luksFormat --type luks2` и `open`; `mkfs.vfat`/`mkswap`/`mkfs.btrfs`; создание подтомов `/mnt/@`, `/mnt/@home`, `/mnt/@snapshots` и др.; финальный монтаж с опциями `compress=zstd:3,noatime` под `/mnt`.
- `irreversible(steps)` — отбирает деструктивные шаги, требующие явного подтверждения (`sgdisk`, `cryptsetup luksFormat`, `mkfs.*`); безопасные шаги (`cryptsetup open`, `mount`, `btrfs subvolume create`, `swapon`) не помечаются. `render(steps)` выводит dry-run-скрипт с пометкой `[confirm]`.

Каждый шаг — словарь `{command, purpose, irreversible}`, поэтому последующий реальный исполнитель сможет остановиться перед деструктивной операцией и спросить подтверждение (требование §4.5 «выполнять все безопасные операции самостоятельно»). Поддержаны пока только режим `clean`; `dual`/`second` требуют геометрии свободного интервала.

Покрыто `tests/test_install_execute.py` (13 проверок): именование разделов, NVMe, точки монтирования, наличие деструктивных операций, создание подтомов, swap, разметка необратимых шагов, вывод render, отказ от `dual` и относительного пути.

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6.

~~~sh
python -m unittest tests.test_install_execute -q
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

423 теста, 2 пропущено, ошибок нет; fron-dev validate актуален.

## Ограничения

Модуль только генерирует команды (dry-run) и не исполняет их; реальное применение требует отдельного исполнителя с подтверждением, журналом (install_journal) и стендом на одноразовом диске. Режимы `dual` и `second` не реализованы. Команды не проверялись на реальном диске — сверены по документации sgdisk/cryptsetup/btrfs и соглашению CachyOS. Этап pacstrap и установка Limine выходят за рамки разметки накопителя.

## Следующая проверка

На одноразовом виртуальном диске UEFI-VM прогнать сгенерированную последовательность вручную (или через будущий исполнитель) и сверить с фактической загрузкой; затем реализовать исполнитель с подтверждением и интеграцию с install_journal для возобновления.