# RuryOS · Установка и переход с Windows

RuryOS — слой персонализации поверх CachyOS и COSMIC для ноутбука GA63H. «Образ» состоит из двух частей: ISO базовой системы CachyOS (скачивается) и этого релизного архива (слой RuryOS). В репозитории нет собственного сборщика ISO — установка базовой системы делегирована CachyOS Installer.

## 0. Что подготовить

1. ISO CachyOS Desktop: `cachyos-desktop-linux-261123.iso` и его файл контрольной суммы.
2. Этот архив `ruryos-release-*.zip` (распаковать в отдельный каталог).

## 1. Проверить ISO

```sh
python3 installer/preflight/release_check.py image cachyos-desktop-linux-261123.iso <файл-sha256>
```

## 2. Записать на USB

Rufus (Windows), `dd` (Linux) или Ventoy. Загрузка в режиме UEFI.

## 3. Загрузиться в Live и снять аудит

```sh
python3 installer/preflight/linux_audit.py --output audit-live
python3 installer/preflight/install_plan.py audit-live/hardware-report.json list
```

## 4. Спланировать разметку

Чистая установка, второй диск или dual-boot (номера `block-*` взять из своего отчёта):

```sh
python3 installer/preflight/install_plan.py audit-live/hardware-report.json clean  --target block-X
python3 installer/preflight/install_plan.py audit-live/hardware-report.json second --target block-X --keep block-Y
python3 installer/preflight/install_plan.py audit-live/hardware-report.json dual   --target block-X --space-gib 100
```

Результат задаёт разметку для §4.4 ТЗ: Limine, Btrfs со сжатием, подтома (root/home/снимки/журналы/кэш/контейнеры/VM), EFI 4 ГиБ, LUKS2. JSON — предпросмотр, не исполняет форматирование.

## 5. Установить через CachyOS Installer

Передать в CachyOS CLI/GUI Installer профиль по образцу `installer/preflight/vm_profile.py`: `desktop=cosmic`, `kernel=linux-cachyos`, разметку/подтома из шага 4, загрузчик Limine, шифрование LUKS2. Ссылка на документацию формата конфигурации есть в `installer/preflight/INSTALL-PLAN.md`.

## 6. После перезагрузки — применить слой RuryOS

```sh
# 6.1. Fron Hub (панель)
sudo pacman -U packages/fron-hub-0.1.0-1-any.pkg.tar.zst

# 6.2. fronctl (CLI) — см. cli/README.md
sudo install -Dm755 cli/fronctl /usr/local/bin/fronctl

# 6.3. Профили пакетов
fronctl apply --profile developer

# 6.4. Терминал (fish + starship) — см. installer/terminal/README.md
```

## 7. Перенести данные и ключи

Скрипты в `migration/`: перенос SSH/OpenPGP ключей (CMS-контейнер), закладок, профилей, резервные копии WSL. Инструкции — `migration/*.md`.

## 8. Проверка

```sh
fronctl doctor
fronctl benchmark
cd <корень-репозитория> && python3 -m unittest discover -s tests -q
```

Целостность архива: `sha256sum -c SHA256SUMS`.