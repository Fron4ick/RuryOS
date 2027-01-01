# 1 января 2027 · 17:50 ЕКТ · 105 · M03-T04 / M03-T05 (pacstrap и загрузчик Limine)

## Результат

Сессия 105. Планировщик installer/preflight/install_execute.py дополнен фазами после разметки и монтирования, а меню Limine вынесено в переиспользуемый синхронизатор installer/recovery/limine_snapper_sync.py:

- Новые стадии sequence() (в порядке исполнения): fstab (запись fstab_text()), pacstrap (pacstrap -K /mnt <packages>), locale (en_US.UTF-8, ru_RU.UTF-8, hostname ruryos), services (NetworkManager, fstrim.timer), snapper (шаблон cachyos-root, таймеры, базовый снимок), initramfs (хуки systemd+sd-encrypt, mkinitcpio -P), bootloader (BOOTX64.EFI, /etc/default/limine, /boot/limine.conf, синхронизатор, pacman-хук, systemd-служба). Порядок зафиксирован в journal_stages() (12 стадий) и одинаков для clean/second/dual.
- Шаги write/copy выполняются встроенно, без shell: fstab, конфигурационные файлы и копия модуля синхронизатора в /usr/local/libexec. Параметр install_root (по умолчанию /mnt) позволяет тестировать запись без изменения реальной системы.
- base_packages(profile, gpu) — детерминированный список: base, base-devel, оба ядра CachyOS, linux-firmware, amd-ucode, nvidia-open (Blackwell), btrfs-progs, cryptsetup, networkmanager, efibootmgr, limine, snapper, snap-pac, cachyos-snapper-support, sudo, fish, vim, git и файловые утилиты §7/§8 (списки пакетов installer/storage.py и installer/formats.py).
- limine_snapper_sync.py генерирует /boot/limine.conf в конвенции, которую проверяет doctor (installer/recovery/update_check.py): записи //linux-cachyos и //linux-cachyos-lts, path: boot():/<каталог>/<ядро>/vmlinuz#<blake2b 128 hex>, module_path: .../initramfs#..., cmdline из /etc/default/limine; снимки уровнем глубже: //Snapshots → ///N → ////<ядро> с rootflags=subvol=/@snapshots/N/snapshot. Dry-run по умолчанию; --write копирует образы в <ESP>/<machine-id>/ и атомарно заменяет limine.conf.
- Перегенерация после ядер: pacman-хук 99-rury-limine-sync.hook и oneshot-служба rury-limine-sync.service вызывают python3 -I /usr/local/libexec/limine_snapper_sync.py --write.
- Команды Limine (сверены с пакетом limine 12.12.0 из зеркала CachyOS, Arch Wiki и документацией limine-bootloader.org): UEFI — mkdir -p /mnt/boot/EFI/BOOT и cp /mnt/usr/share/limine/BOOTX64.EFI /mnt/boot/EFI/BOOT/BOOTX64.EFI (fallback-путь прошивки, без записи NVRAM). limine bios-install <диск> — только BIOS; для RuryOS не используется (§4.4: GPT и UEFI).
- cmdline соответствует потоку, проверенному в сессии 34 установщиком CachyOS 0.13.1: quiet zswap.enabled=0 nowatchdog rw rootflags=subvol=/@ rd.luks.name=<LUKS_UUID>=cryptroot root=/dev/mapper/cryptroot; хуки mkinitcpio: base systemd keyboard autodetect microcode modconf block sd-vconsole sd-encrypt filesystems (sd-encrypt вместо encrypt, см. ограничения).

Тесты: tests/test_install_execute.py расширен до 48 проверок (порядок стадий во всех режимах, состав пакетов, fstab-запись, limine.conf, исполнение write/copy); новый tests/test_limine_snapper_sync.py — 15 проверок (конвенция doctor с хэшами, снимки, dry-run, --write, совместимость с update_check.entries/bootable).

## Команды и среда

Linux-песочница DSH, Python 3.14.10, HEAD f8e08dd. Изменены только installer/preflight/install_execute.py, installer/recovery/limine_snapper_sync.py, тесты и настоящий протокол.

~~~sh
python3 -m unittest tests.test_install_execute -q        # 48 OK
python3 -m unittest tests.test_limine_snapper_sync -q    # 15 OK
python3 -m unittest tests.test_update_check -q           # 10 OK: формат меню совместим с doctor
python3 -m unittest discover -s tests -q                 # 555 всего
python3 scripts/development/fron-dev validate
~~~

555 тестов: 526 проходят; 29 ошибок — только tests.test_fron_dev.RegistryTests, вызваны незавершённой отчётностью лида (сессия 106 появилась в дневнике раньше 105, а заголовок CHANGELOG.md ссылается на сессию 104). После добавления настоящего протокола нумерация дневника сходится; оставшаяся ошибка валидации относится к CHANGELOG.md, который обновляет лид.

## Ограничения

Проверены только dry-run и юнит-логика; реальные команды на диске не выполнялись. Пакеты сверены с зеркалом CachyOS (limine 12.12.0, cachyos-snapper-support 1.0.2), исходниками cachyos-installer 0.13.1 и limine-entry-tool/limine-snapper-sync 1.41.2/1.33.3. Пакет CachyOS limine-snapper-sync в pacstrap намеренно не включён — меню ведёт собственный синхронизатор, иначе два писателя конфликтуют в /boot/limine.conf; имя остаётся в CRITICAL-наборе update_check.py. Устаревшие каталоги образов на ESP не удаляются. Хук sd-encrypt вместо encrypt: cmdline rd.luks.name подтверждён в сессии 34, encrypt-хук его не поддерживает. Слот 17:50 выбран, чтобы нумерация дневника осталась монотонной между сессиями 104 (17:45) и 106 (17:55).

## Следующая проверка

На одноразовой UEFI-VM (Live CachyOS, second.vdi) выполнить последовательность реально: разметка → fstab → pacstrap → locale → services → snapper → initramfs → bootloader; затем проверить загрузку обоих ядер, doctor (limine_linux-cachyos=true), пункт Snapshots и загрузку из снимка. Воспроизводимая команда: python3 -I installer/recovery/limine_snapper_sync.py --write --root /mnt --boot /mnt/boot.
