# 28 декабря 2026 · 15:52 ЕКТ · 58 · M04-T01…T03 / M06-T01

## Проверено в VirtualBox

28 декабря · RuryOS-Workstation53 (CachyOS, ядро 7.3.9-1-cachyos): прошли 7 тестов `tests.test_hardware_power`; `hardware graphics check` честно перечислил отсутствующие GPU/CUDA/32-бит пакеты и 8 ручных требований, `hardware laptop report` вывел 24 требования, `power check` прочитал текущие интерфейсы (platform_profile/epp отсутствуют, powerprofilesctl доступен).

## Результат

Добавлены профили §5: `installer/hardware/hardware.py`, `graphics.toml` (R5-1-001…018), `laptop.toml` (R5-2-001…024), `firmware.toml` (R5-3-001…003), README и 7 тестов `tests/test_hardware_power.py`. Профили проверяют только наличие пакетов и перечисляют ручные/аппаратные требования; запись в EC, сторонние модули ядра и имитация отсутствующих функций запрещены.

Добавлен профиль §6 `installer/power/power.py`, `power.toml`, `README.md`: три декларативных профиля Eco/Balanced/Performance (platform_profile, EPP, AMDGPU, NVIDIA), системные настройки ZRAM/journald/paccache/fstrim и политика запрета конфликтующих менеджеров питания и отключения защитных механизмов. `check` только читает доступные sysfs-интерфейсы; значения `null` при отсутствии файлов не заменяются вымышленными данными.

Задачи M04 переведены из BACKLOG в HARDWARE_PENDING с блокером GA63H; M06-T01 переведена в IN_PROGRESS с blocker на проверку целевого оборудования.

## Команды и среда

Windows, Python 3.13.14, Git worktree `dsh-853d4a38-95e6`; RuryOS-Workstation53 (CachyOS 7.3.9-1-cachyos, Python 3.14.10).

~~~sh
python3 -m unittest tests.test_hardware_power -q
python3 -m installer.hardware.hardware graphics check
python3 -m installer.hardware.hardware laptop report
python3 -m installer.power.power check
~~~

Результат VM: `tests.test_hardware_power` — 7 OK. `graphics check`: complete=false, missing — cuda, egl-wayland, lib32-mesa, lib32-nvidia-utils, lib32-vulkan-icd-loader, lib32-vulkan-radeon, libva-mesa-driver, libva-utils, nvidia-open-dkms, nvidia-utils, vulkan-radeon; manual_requirements — 8. `power check`: `platform_profile=null`, `platform_profile_choices=null`, `governor=null`, `epp=null`, `powerprofilesctl=true`. На Windows целевые тесты также проходят.

## Ограничения

Реальная графическая подсистема, PRIME/CUDA/NVENC/NVDEC, яркость, 165 Гц, Fn, тачпад, RGB, Wi-Fi/Bluetooth, сон и охлаждение требуют GIGABYTE GAMING A16 GA63H и не имитируются. Профили питания не применялись к системе: `power.py` пока формирует план и читает состояние; применение с проверкой AMD P-State, sched_ext и температур — отдельный шаг на целевом ноутбуке. В Workstation53 отсутствуют GPU/32-бит пакеты. 3 ошибки `test_migration_backup` в VM на Git 2.98.0 остаются ограничением окружения.

## Следующая проверка

На GA63H выполнить `python3 -m installer.hardware.hardware graphics check`, `laptop report` и проверить наличие/работу интерфейсов; после установки пакетов CHWD/NVIDIA проверить оба ядра и PRIME. Профили Eco/Balanced/Performance проверить на ноутбуке по powerprofilesctl, AMD P-State и замерам энергопотребления; применить системные настройки после снимка.

## Git

Изменения сессии зафиксированы отдельным коммитом с ID M04-T01…T03 / M06-T01 после записи протокола.
