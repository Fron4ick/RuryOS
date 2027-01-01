# 1 января 2027 · 17:35 ЕКТ · 104 · M04-T01…T03 / M06-T01

## Проверено на GIGABYTE GAMING A16 3VH (физический ноутбук, GA63H)

1 января · ruryos (GIGABYTE GAMING A16 3VH, BIOS FB09 AMI 2026-05-25, `-CF`), Arch Linux, ядро 7.3.9-1-cachyos, AMD Ryzen 7 260 (16 потоков) + Radeon 780M (HawkPoint1) + NVIDIA GeForce RTX 5060 Max-Q (GB206M, PCI 0x10de:0x2d19). Все проверки только чтение, без sudo, без изменений настроек, без сна/перезагрузки. Выполнены профили проекта `hardware graphics|laptop|firmware check|report|packages` и `power check|profiles|packages|plan`, а также прямые свидетельства sysfs/PCI/ACPI/PipeWire/Limine. Выводы сохранены в `development/evidence/` (6 файлов, список в конце).

## Результат

- M04-T01 (Графика): AMDGPU полностью работает (iGPU, eDP 1920×1200, ATPX Hybrid Graphics, TMZ, VCN/DMUB). NVIDIA отсутствует полностью: нет `nvidia-open-dkms`/`nvidia-utils`, модуль не загружен, `/dev/nvidia*` и DRM card0 нет; установлен только легаси `nvidia-390xx-utils` (несовместимая серия для GB206M). RADV не установлен (`vulkan-radeon` отсутствует), единственный Vulkan ICD — `nvidia_icd.json` от 390xx, поэтому `vulkaninfo` падает с `ERROR_INITIALIZATION_FAILED` — Vulkan нерабочий. Нет CUDA/OptiX/NVENC/NVDEC/32-битных библиотек. `prime-run` отсутствует.
- M04-T02 (Ноутбук): яркость работает (amdgpu_bl1 0..65535), тачпад ELAN 04F3:3337 (i2c) активен, клавиатура GIGABYTE USB-HID 0414:8104, звук ALC256 + SOF acp63 (PipeWire sink Speaker, source Mic1, mute управляем), Ethernet r8169, Wi-Fi RTL8852CE (rtw89) и Bluetooth hci0, веб-камера /dev/video0-3, USB4-контроллер (thunderbolt domain0), батарея COSMX40 GAD-640 (142 цикла, 93.4%). НЕ найдены: 165 Гц в режимах eDP (максимум 1920×1200), RGB-подсветка клавиатуры (нет kbd_backlight), ограничение заряда (`charge_control_end_threshold` отсутствует), GiMate WMI (драйвера gigabyte_wmi нет; загружен посторонний asus_wmi).
- M04-T03 (Прошивки): linux-firmware 20261224-3 + linux-firmware-amdgpu на месте (743 файла amdgpu, gc_11_0_3/psp_13_0_0, ядро загрузило VCN/DMUB); НЕ установлены `amd-ucode` (ранний microcode не грузится, hook в mkinitcpio есть) и `fwupd` (fwupdmgr отсутствует). UEFI x64 подтверждён, Secure Boot выключен (efivar `SecureBoot` = 0x00, bootctl), TPM2 есть, ESRT имеет entry0 (содержимое без root не читается).
- M06-T01 (Питание): AMD P-State подтверждён — драйвер `amd-pstate-epp` в статусе active на всех 16 политиках, EPP=balance_performance, prefcore enabled, boost on (416.5 МГц–5.103 ГГц). ACPI platform_profile=balanced, выбор low-power/balanced/performance. sched_ext в ядре (`CONFIG_SCHED_CLASS_EXT=y`), состояние disabled, scx-пакеты не установлены; `CONFIG_CACHY=y` есть. НЕ настроены: профили (power-profiles-daemon отсутствует), ZRAM/swap (zramctl пуст), fstrim.timer и paccache.timer (disabled), journald-лимит (16M занято). Ключевое: dGPU активна без драйвера — `runtime_status=active`, `power/control=on` (нарушение будущего R6-019/R6-002).
- Неожиданности: (1) только `nvidia-390xx-utils` вместо современного стека NVIDIA; (2) RADV отсутствует — Vulkan мёртв даже на iGPU; (3) dGPU «active» без драйвера; (4) VA-драйвер теперь внутри пакета mesa 26.3.2-3 (`radeonsi_drv_video.so`), а профиль `graphics.toml` всё ещё требует отдельный `libva-mesa-driver`; (5) default_entry Limine = 1 (LTS), хотя запущено 7.3.9; (6) asus_wmi загружен на GIGABYTE; (7) журнал показывает «microcode: Current revision: 0x0a70520a» без ранней загрузки (нет amd-ucode).

## Команды и среда

ruryos, Arch Linux, ядро 7.3.9-1-cachyos, Python 3.14.10, каталог репозитория /home/user/RuryOS, оболочка без sudo. Воспроизводимые проверки:

~~~sh
cd /home/user/RuryOS
python3 installer/hardware/hardware.py graphics check   # complete=false, missing: 10 пакетов
python3 installer/hardware/hardware.py graphics report
python3 installer/hardware/hardware.py laptop check      # complete=false, missing: power-profiles-daemon
python3 installer/hardware/hardware.py laptop report
python3 installer/hardware/hardware.py firmware check    # complete=false, missing: amd-ucode, fwupd
python3 installer/hardware/hardware.py firmware report
python3 installer/power/power.py check      # platform_profile=balanced, governor=powersave, epp=balance_performance, powerprofilesctl=false
python3 installer/power/power.py profiles plan packages
# прямые свидетельства (всё чтение): lspci -k; lsmod; pacman -Q; /sys/class/drm; /sys/class/backlight;
# /sys/class/power_supply; /sys/devices/system/cpu/cpufreq; /sys/firmware/acpi/platform_profile;
# /sys/kernel/sched_ext; /proc/bus/input/devices; /proc/asound/cards; pactl; rfkill; bootctl;
# /sys/firmware/efi/efivars/SecureBoot-*; journalctl -k -b 0; /boot/limine.conf
~~~

Полные выводы: `development/evidence/sys-overview.txt`, `m04-graphics.txt`, `m04-laptop.txt`, `m04-firmware.txt`, `m06-power.txt`, `boot-kernels.txt`.

## Таблица: требование спецификации → факт → статус

Статусы: ✅ подтверждено, 🟡 частично, ❌ не подтверждено, ⏸ не проверялось (запрещено заданием или требует GUI/root).

### M04-T01 (5.1 Графика)

| Требование | Факт на GA63H | Статус |
|---|---|---|
| R5-1-001 общая политика | Профиль graphics перечисляет пункты; проверка честная | ✅ |
| R5-1-002 AMDGPU | amdgpu загружен (51 ссылка), DRM card1, eDP подключён, ATPX Hybrid Graphics, TMZ, VCN 1.24/DEC 9 | ✅ |
| R5-1-003 Mesa и RADV | mesa 26.3.2-3 + radeonsi_dri.so есть; RADV (`vulkan-radeon`) НЕ установлен | 🟡 |
| R5-1-004 Vulkan Loader | vulkan-icd-loader 1.4.370 установлен, но ICD только `nvidia_icd.json` (390xx); vulkaninfo: «Failed to detect any valid GPUs» | 🟡 |
| R5-1-005 NVIDIA Open Kernel Modules | nvidia-open-dkms отсутствует, модуль не загружен, /dev/nvidia* нет | ❌ |
| R5-1-006 NVIDIA userspace | только nvidia-390xx-utils (серия 390.157 несовместима с GB206M); nvidia-utils/lib32-nvidia-utils нет | ❌ |
| R5-1-007 PRIME Render Offload | prime-run отсутствует; аппаратная основа есть (ATPX) | ❌ |
| R5-1-008 32-битные библиотеки | lib32-mesa/lib32-vulkan-* отсутствуют, /usr/lib32 без драйверов | ❌ |
| R5-1-009 Vulkan/OpenGL/EGL | libglvnd 1.7.1 + egl-wayland 1.1.24 + EGL-вендоры (10_nvidia.json, 50_mesa.json) есть; Vulkan фактически нерабочий; glxinfo не установлен | 🟡 |
| R5-1-010 CUDA | пакет cuda отсутствует | ❌ |
| R5-1-011 OptiX | поверх CUDA — отсутствует | ❌ |
| R5-1-012 NVENC/NVDEC | ffmpeg 9.1 есть, nvidia-utils нет | ❌ |
| R5-1-013 VA-API | libva 2.24.1 есть; va-драйвер `radeonsi_drv_video.so` входит в mesa 26.3.2-3; vainfo/libva-utils не установлены | 🟡 |
| R5-1-014 аппаратное декодирование | не проверялось (нет vainfo) | ⏸ |
| R5-1-015 CHWD/официальные репозитории | политика; установка ещё не выполнялась | ✅ |
| R5-1-016 NVIDIA на обоих ядрах | оба ядра установлены (7.3.9-1, 6.18.68-1), NVIDIA нет ни на одном | ❌ |
| R5-1-017 Radeon по умолчанию | рабочий стол на amdgpu (только его DRM-узел); но dGPU не отключена (active) | 🟡 |
| R5-1-018 явный запуск prime-run | команда отсутствует | ❌ |

### M04-T02 (5.2 Ноутбук)

| Требование | Факт на GA63H | Статус |
|---|---|---|
| R5-2-001 общая политика | только чтение, ничего не настраивалось | ✅ |
| R5-2-002 яркость | /sys/class/backlight/amdgpu_bl1: max 65535, actual 24110 | ✅ |
| R5-2-003 165 Гц | в /sys/class/drm/card1-eDP-1/modes максимум 1920×1200 (два вхождения ≈60 Гц); 165 Гц отсутствует | ❌ |
| R5-2-004 масштабирование | нужна GUI-сессия COSMIC | ⏸ |
| R5-2-005 клавиши Fn | есть 2×Video Bus и Consumer Control (GIGABYTE USB-HID); evtest отсутствует, нажатия не проверялись | 🟡 |
| R5-2-006 громкость | PipeWire sink «HiFi Speaker» (ALC256), amixer, клавиши Consumer Control | ✅ |
| R5-2-007 микрофон mute | source Mic1, `pactl get-source-mute` = Mute: no (управление есть) | ✅ |
| R5-2-008 тачпад и жесты | ELAN 04F3:3337 Touchpad (i2c AMDI0010:03, event13) активен; жесты не проверялись | 🟡 |
| R5-2-009 RGB-подсветка | в /sys/class/leds нет kbd_backlight; GiMate WMI не найден | ❌ |
| R5-2-010 внешние дисплеи | 8×DP + eDP на amdgpu; все DP disconnected; подключение не тестировалось | 🟡 |
| R5-2-011 USB4/USB-C DP | thunderbolt domain0 и 0-0 присутствуют (USB4-хост есть); физическая проверка не проводилась | 🟡 |
| R5-2-012 Ethernet | RTL8111/8168, драйвер r8169 in use | ✅ |
| R5-2-013 Wi-Fi/Bluetooth | RTL8852CE (rtw89_8852ce) in use; hci0, rfkill unblocked; bluetoothctl не установлен | ✅ |
| R5-2-014 веб-камера | /dev/video0…3 есть; v4l2-ctl отсутствует, захват не проверялся | 🟡 |
| R5-2-015 динамики | sink Speaker ALC256 + SOF acp63 («GIGABYTE-GIGABYTEGAMINGA163VH-_CF»); воспроизведение не выполнялось (пользователь спит) | 🟡 |
| R5-2-016 наушники | ALSA jack-детекция (Headphone SW=4); не тестировалось | 🟡 |
| R5-2-017 закрытие крышки | Lid Switch есть, state=open; поведение logind не проверялось | 🟡 |
| R5-2-018 сон и пробуждение | запрещено заданием (пользователь спит) | ⏸ |
| R5-2-019 профили питания (power-profiles-daemon) | пакет отсутствует | ❌ |
| R5-2-020 ограничение заряда | `charge_control_end_threshold` отсутствует в sysfs | ❌ |
| R5-2-021 охлаждение | acpitz 48°C, amdgpu 41°C, k10temp 45.9°C, DDR5 spd5118 51.3/46.5°C; 16 Processor cooling devices | 🟡 |
| R5-2-022 GiMate WMI | только стандартные WMI-GUID; gigabyte_wmi в ядре нет; загружен посторонний asus_wmi | ❌ |
| R5-2-023 не писать в EC | записей не производилось | ✅ |
| R5-2-024 не имитировать поддержку | отсутствующие интерфейсы зафиксированы как отсутствующие | ✅ |

### M04-T03 (5.3 Прошивки)

| Требование | Факт на GA63H | Статус |
|---|---|---|
| R5-3-001 linux-firmware + AMD microcode | linux-firmware 1:20261224-3 + linux-firmware-amdgpu (743 файла, gc_11_0_3/psp_13_0_0/dcn_3_1_4…; ядро загрузило DMUB/VCN); amd-ucode НЕ установлен (hook microcode в mkinitcpio есть, ранней загрузки нет — журнал: Current revision 0x0a70520a) | 🟡 |
| R5-3-002 fwupd | fwupd не установлен, fwupdmgr отсутствует; ESRT entry0 есть, но содержимое без root не читается | ❌ |
| R5-3-003 не обновлять BIOS автоматически | BIOS FB09 (AMI, 2026-05-25) не трогался; политика соблюдена | ✅ |

### M06-T01 (6 Производительность и энергопотребление)

| Требование | Факт на GA63H | Статус |
|---|---|---|
| R6-001 три системных профиля | не настроены; power.py plan готов, ACPI platform_profile поддерживает low-power/balanced/performance | ❌ |
| R6-002 Eco (таблица) | профиль не применён | ❌ |
| R6-003 Balanced (таблица) | не применён; текущий platform_profile=balanced (по умолчанию) | ❌ |
| R6-004 Performance (таблица) | не применён | ❌ |
| R6-005 Eco минимизирует dGPU | NVIDIA 01:00.0: runtime_status=active, power/control=on без драйвера | ❌ |
| R6-006 Balanced отзывчивость | профиль не настроен | ❌ |
| R6-007 Performance потенциал | профиль не настроен | ❌ |
| R6-008 «Дополнительно:» (заголовок) | n/a | ✅ |
| R6-009 AMD P-State | драйвер amd-pstate-epp, status=active на всех 16 политиках; EPP=balance_performance; prefcore enabled; boost on; 416.5 МГц–5.103 ГГц | ✅ |
| R6-010 штатный планировщик CachyOS | CONFIG_CACHY=y в конфиге ядра; символы BORE/EEVDF не найдены, текущий планировщик по конфигу не идентифицирован | 🟡 |
| R6-011 управление sched_ext | CONFIG_SCHED_CLASS_EXT=y, /sys/kernel/sched_ext/state=disabled; scx-пакеты не установлены | 🟡 |
| R6-012 BORE/LAVD/BPFLand/Rusty | не установлены (нет scx-пакетов), sched_ext disabled | ❌ |
| R6-013 ZRAM | zramctl пуст, swapon пуст — ZRAM/swap отсутствуют | ❌ |
| R6-014 TRIM и LUKS | LUKS+Btrfs подтверждены (cmdline: cryptdevice, subvol=@); fstrim.timer disabled | 🟡 |
| R6-015 рост логов | journald занято 16M; journald.conf без ограничений (план 200M не применён) | 🟡 |
| R6-016 пакетный кэш | paccache.timer disabled | ❌ |
| R6-017 необязательные службы | ревизия не проводилась | ⏸ |
| R6-018 аппаратное ускорение | не проверялось; риск: Vulkan нерабочий, vainfo нет | ⏸ |
| R6-019 отсутствие активной NVIDIA | NVIDIA active при нулевой нагрузке (без драйвера) | ❌ |
| R6-020 защитные механизмы | ничего не отключалось; политика соблюдена | ✅ |
| R6-021 конфликтующие менеджеры питания | ни одного менеджера не установлено: power-profiles-daemon/tuned/auto-cpufreq inactive | ✅ |

## Ограничения

- Нет root: не читаются /sys/kernel/debug/vgaswitcheroo/switch, ESRT-атрибуты, dmesg (пустой; journalctl доступен). Сон/пробуждение, питание, применение профилей не выполнялись (запрещено; пользователь спит).
- Не проверялись: 165 Гц в реальном композиторе (в modes отсутствует — нужна проверка xrandr/wlr-randr в GUI), жесты, Fn-нажатия (нет evtest), веб-камера (нет v4l2-ctl), Bluetooth-соединения (нет bluetoothctl), внешние дисплеи, зарядо-ограничение через EC (нет интерфейса), GiMate (нет WMI).
- NVIDIA-тесты (PRIME/CUDA/OptiX/NVENC/NVDEC, оба ядра) невозможны до установки nvidia-open-dkms + nvidia-utils и пересборки initramfs — за пределами read-only сессии.
- Реестры, tasks.toml/requirements.toml, PROJECT_STATE.md, HANDOFF.md, CHANGELOG.md, dashboard.html, installer/** и tests/** не изменялись по указанию лида; Git-коммит не выполнялся.

## Следующая проверка

После установки пакетов (nvidia-open-dkms, nvidia-utils, lib32-*, vulkan-radeon, cuda, amd-ucode, fwupd, power-profiles-daemon, zram-generator) и перезагрузки повторить: `python3 installer/hardware/hardware.py graphics check` (ожидание complete=true), `vulkaninfo --summary`, `nvidia-smi`, `glxinfo -B`, `vainfo`, `prime-run`; проверить NVIDIA на linux-cachyos и linux-cachyos-lts; применить профили power и сравнить `power.py check` с планом; проверить 165 Гц в композиторе; в GUI проверить Fn/жесты/камеру/RGB и GiMate.

## Git

Сессия выполнялась только на чтение; коммит и обновление реестров выполнит лид (разрешённые записи: development/evidence/* и этот протокол).

## Созданные файлы

- development/evidence/sys-overview.txt — ядра, пакеты, lspci, модули
- development/evidence/m04-graphics.txt — graphics check/report/packages, DRM, modes, backlight, vulkaninfo, nvidia-smi, DRI/EGL
- development/evidence/m04-laptop.txt — laptop check/report, input/тачпад, звук, батарея, термозоны, WMI, LEDs, USB4, rfkill, камера
- development/evidence/m04-firmware.txt — firmware check/report, fwupd, EFI, Secure Boot, ESRT, TPM, SMBIOS, журнал ядра
- development/evidence/m06-power.txt — power check/profiles/plan, cpufreq/amd-pstate, platform_profile, sched_ext, zram, таймеры, journald, upower, hwmon
- development/evidence/boot-kernels.txt — ядра, Limine (bootctl, limine.conf), cmdline, mkinitcpio
