# 26 декабря 2026 · 23:01 ЕКТ · 52 · M07-T01…T04

## Результат

Профили поддержки накопителей и форматов. Статус M07-T01…T04 переведён из
BACKLOG в IN_PROGRESS.

M07-T01…T03: installer/storage/storage.toml и storage.py описывают файловые
утилиты §7.1 (exfatprogs, ntfs-3g, dosfstools, e2fsprogs, btrfs-progs, xfsprogs,
f2fs-tools, udftools, cryptsetup, lvm2, mdadm, udisks2, gparted, cdrtools) и
внешние устройства §7.2 (gvfs-mtp, libimobiledevice, gvfs-smb, nfs-utils, gvfs).

M07-T04: installer/formats/formats.toml и formats.py описывают приложения §8
(FFmpeg, GStreamer и плагины, libarchive, 7-Zip, unrar, ImageMagick, libheif,
libjxl, Poppler, DjVuLibre, Pandoc, ExifTool).

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6.

~~~sh
python -m unittest tests.test_storage_formats -q
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

325 тестов, 2 пропущено, ошибок нет; fron-dev validate актуален.

## Ограничения

Проверка smoke и фактическое монтирование файловых систем требуют Linux и
физических носителей. Имена пакетов сверены по памяти и подлежат проверке на
стенде. Поддержка BitLocker/VeraCrypt/APFS/HFS+ и запись в NTFS при гибернации
проверяются отдельно. MIME-ассоциации и миниатюры настраиваются в COSMIC Files.

## Следующая проверка

В CachyOS выполнить

~~~sh
python3 installer/storage/storage.py packages|check|smoke
python3 installer/formats/formats.py packages|check|smoke
~~~

Сверить имена пакетов с репозиториями, проверить монтирование внешнего носителя
через COSMIC Files и открытие представительных файлов каждой категории §8.
Физическая проверка носителей остаётся HARDWARE_PENDING.