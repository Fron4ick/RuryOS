# Передача контекста · 2027-01-01

Сессия 107 · [Реальное исполнение установщика в UEFI-VM](development/sessions/20270101-1905-EKT-107-vm-installer-run.md). Полная установка исполнена на одноразовом диске; осталась перезагрузка установленной системы с OVMF и doctor. Далее: применение профилей §5–§8 владельцем (команды ниже), push коммитов.

Сессия 106 · [Бенчмарки и нейросети](development/sessions/20270101-1755-EKT-106-bench-neural.md). Цели §14.6 выполнены на целевом железе; локальный AI сквозной. Далее: релиз 0.2.0 (собран, ждёт установки с sudo), UEFI-VM-прогон установщика, применение профилей §5–§8 владельцем.

## Действия владельца (нужен sudo и/или доступ к GitHub)

Публикация изменений (3 коммита локально, push не выполнен — нет токена):

```text
cd ~/RuryOS && git push origin main && git tag v0.2.0 && git push origin v0.2.0
```

Применение недостающих пакетов на этой машине (GA63VH, hostname ruryos):

```text
sudo pacman -S --needed vulkan-radeon lib32-vulkan-radeon nvidia-open-dkms nvidia-utils lib32-nvidia-utils cuda nvidia-prime switcheroo-control power-profiles-daemon amd-ucode fwupd yt-dlp chromium \
  uv rustup rust-analyzer cargo-nextest cargo-watch cargo-audit cargo-deny sccache mold pnpm bun typescript biome eslint prettier \
  exfatprogs ntfs-3g dosfstools mtools xfsprogs f2fs-tools udftools lvm2 cdrtools gvfs-mtp ifuse gvfs-smb nfs-utils \
  gst-plugins-good gst-plugins-bad gst-plugins-ugly unrar imagemagick pandoc-cli perl-image-exiftool zram-generator
sudo systemctl enable --now power-profiles-daemon fstrim.timer paccache.timer systemd-zram-setup@zram0
sudo python3 -I /home/user/RuryOS/installer/recovery/limine_snapper_sync.py --write   # меню Limine в конвенции doctor
```

Установка собранного пакета Fron Hub 0.2.0: `sudo pacman -U /home/user/RuryOS/hub/fron-hub-0.2.0-1-any.pkg.tar.zst`.

Пользовательские менеджеры уже установлены без root этой сессией: uv (~/.local/bin), rustup+cargo-инструменты (~/.cargo/bin), pnpm/bun/typescript/biome/eslint/prettier/vite/playwright (~/.local/bin, ~/.local/share/pnpm/bin) — работают, но smoke профилей по дизайну проверяет системный PATH, поэтому для приёмки M09 нужен pacman-вариант из команды выше.

Сессия 105 · [Установщик: pacstrap и Limine](development/sessions/20270101-1750-EKT-105-installer-boot.md). Код установщика завершён; остался реальный прогон в одноразовой UEFI-VM (pacstrap/Limine/doctor/Snapshots-меню).

Сессия 104 · [Визуальная проверка в COSMIC на GA63VH](development/sessions/20270101-1745-EKT-104-visual-verification.md). Целевой ноутбук теперь — рабочая машина (hostname ruryos): проверены 18 разделов, темы, подсветка, переключатель языка (баг исправлен: `relabel()`).

Сессия 103 · [Аппаратные свидетельства](development/sessions/20270101-1735-EKT-103-hardware-evidence.md). На GA63VH не установлены: RADV, драйвер NVIDIA, amd-ucode, fwupd, power-profiles-daemon (нужен sudo владельца — команды в протоколе); 165 Гц не перечислен DRM-драйвером; limine.conf ручной (без хэшей, doctor это ловит).

Сессия 102 · [VM-проверка подсветки и горячих клавиш](development/sessions/20261231-0145-EKT-102-vm-verify.md). CachyOS: 512 тестов OK. Доступная кодовая работа исчерпана. Далее требуется: GA63H (визуальная проверка, масштабирование), GPU/neural, модель с изображениями, ручная установка внешних пакетов.

Сессия 101 · [Горячие клавиши Fron Hub](development/sessions/20261231-0142-EKT-101-shortcuts.md). Ctrl+F/Q/B/L/T. §14.3 по коду закрыт. Далее: GA63H (визуальная проверка, масштабирование, GPU/neural, внешние пакеты).

Сессия 100 · [Подсветка блоков кода](development/sessions/20261231-0138-EKT-100-highlight.md). `hub/highlight.py` + `code_label`. §14.3 по коду закрыт. Далее: GA63H (визуальная проверка, масштабирование, GPU/neural, внешние пакеты).

Сессия 99 · [Характеризация блокировки визуальной проверки](development/sessions/20261231-0133-EKT-99-visual-blocker.md). Скриншот VM готов (`.agents/vmshot.png`, greeter); нужна модель с изображениями или просмотр владельцем. Далее: GA63H, GPU/neural, внешние пакеты.

Сессия 98 · [VM-подтверждение локализации](development/sessions/20261231-0131-EKT-98-i18n-vm.md). CachyOS: 506 тестов OK. Далее: GA63H (визуальная проверка COSMIC, GPU/neural, внешние пакеты).

Сессия 97 · [Завершение локализации кнопок/статуса](development/sessions/20261231-0129-EKT-97-ui-i18n.md). §14.3 «Локализация» завершена. Далее: GA63H (визуальная проверка COSMIC, GPU/neural, внешние пакеты).

Сессия 96 · [Smoke профилей разработки в VM](development/sessions/20261231-0123-EKT-96-m09-smoke.md). M09 чистые; SSH к VM восстановлен. Далее: GA63H (визуальная проверка COSMIC, GPU/neural, внешние пакеты).

Сессия 95 · [Локализация заголовков страниц](development/sessions/20261231-0120-EKT-95-headers-i18n.md). §14.3 локализация завершена. Осталось: мелкие подписи кнопок (по желанию), GA63H (визуальная проверка COSMIC), torch/GPU, внешние пакеты; при следующем запуске VM повторить smoke M09.

Сессия 94 · [Полная локализация навигации](development/sessions/20261231-0117-EKT-94-nav-i18n.md). Исправлен баг, `nav.SECTIONS`, 4 теста i18n. Далее: GA63H (визуальная проверка COSMIC, смена профиля), torch/GPU, внешние пакеты; при следующем запуске VM повторить smoke M09 (SSH временно отклонял аутентификацию).

Сессия 93 · [Быстрые действия в «Управлении»](development/sessions/20261231-0112-EKT-93-management-quick.md). Кнопки переходов §14.5. Примечание: SSH к VM временно отклоняет аутентификацию (sshd-штраф); при следующем запуске VM повторить smoke M09. Далее: GA63H, torch/GPU, визуальная проверка COSMIC.

Сессия 92 · [Внешние пакеты в разделе «Разработка»](development/sessions/20261231-0108-EKT-92-dev-ext-pkgs.md). Каталог дополнен. Далее: на GA63H визуальная проверка COSMIC и смена профиля питания, torch/GPU, внешние пакеты (ручная установка).

Сессия 91 · [Polkit-помощник профиля питания](development/sessions/20261231-0103-EKT-91-power-polkit.md). `fron-power` + политика + кнопки; ADR-0011. Далее: на GA63H проверить смену профиля через GUI, визуальная проверка COSMIC, torch/GPU, внешние пакеты.

Сессия 90 · [VM-замеры поиска по документации](development/sessions/20261231-0054-EKT-90-hub-perf-vm.md). CachyOS: поиск 38–59 мс, 498 тестов OK. Далее: на GA63H измерить холодный/тёплый запуск, RAM PSS, CPU в покое; визуальная проверка COSMIC; torch/GPU; внешние пакеты.

Сессия 89 · [Замеры производительности Fron Hub](development/sessions/20261231-0050-EKT-89-hub-perf.md). `hub/perf.py` + 4 теста. Далее: на GA63H измерить холодный/тёплый запуск, RAM PSS, CPU в покое; визуальная проверка в COSMIC; pacstrap/Limine, torch/GPU, внешние пакеты.

Сессия 88 · [Документация разделов и интерфейса](development/sessions/20261231-0044-EKT-88-hub-readme.md). `hub/README.md` дополнен. Далее: визуальная проверка в COSMIC, pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 87 · [VM-верификация модулей Fron Hub](development/sessions/20261231-0040-EKT-87-hub-vm-verify2.md). В CachyOS 494 теста OK, пакет пересобран. Далее: визуальная проверка в COSMIC, pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 86 · [Раздел «Управление системой»](development/sessions/20261231-0033-EKT-86-management.md). §14.5 каталог действий. Далее: Polkit-помощники для резервного копирования/питания (§14.5), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 85 · [Наследование акцентного цвета COSMIC](development/sessions/20261231-0028-EKT-85-accent.md). `hub/accent.py` + `theme.apply_accent`. §14.3 готов (кроме визуальной проверки). Далее: pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 84 · [Переключатель языка и локализация навигации](development/sessions/20261231-0022-EKT-84-lang-switch.md). Кнопка «Язык» + `self.lang`. Далее: наследование акцентного цвета COSMIC (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 83 · [Английская локализация assistant view](development/sessions/20261231-0019-EKT-83-i18n-view.md). `hub/assistant/view.py` + `lang`. Далее: навигация/заголовки + переключатель языка, наследование акцентного цвета (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 82 · [Английская локализация приветствия](development/sessions/20261231-0017-EKT-82-i18n-welcome.md). `hub/welcome.py` + `lang`. Далее: локализовать навигацию/заголовки + assistant view + переключатель языка, наследование акцентного цвета (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 81 · [Английская локализация справки](development/sessions/20261231-0014-EKT-81-i18n-help.md). `hub/help.py` + `lang`. Далее: локализовать навигацию/заголовки + переключатель языка, наследование акцентного цвета (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 80 · [Английская локализация каталога](development/sessions/20261231-0011-EKT-80-i18n.md). `hub/i18n.py` + `lang`. Далее: расширить словарь и переключатель языка, наследование акцентного цвета (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 79 · [Светлая и тёмная темы](development/sessions/20261231-0007-EKT-79-theme.md). `hub/theme.py` + кнопка «Тема». Далее: наследование акцентного цвета, английская локализация (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 78 · [UI избранных инструкций](development/sessions/20261230-0211-EKT-78-favorites-ui.md). Звёздочки избранного в «Командах». Далее: светлая/тёмная тема, английская локализация (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 77 · [История разделов и избранное](development/sessions/20261230-0208-EKT-77-nav-favorites.md). `hub/nav.py` (History + Favorites, кнопка «Назад»). Далее: звездочка избранного в «Командах», светлая/тёмная тема, английская локализация (§14.3), pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 76 · [VM-верификация разделов Fron Hub](development/sessions/20261230-0156-EKT-76-hub-vm-verify.md). Пакет пересобран со всеми 12 разделами §14.4; 463 теста OK в CachyOS. Далее: визуальная проверка в COSMIC, pacstrap/Limine, torch/GPU, внешние пакеты, GA63H.

Сессия 75 · [Разделы «Горячие клавиши» и «Производительность»](development/sessions/20261230-0149-EKT-75-hotkeys-performance.md). §14.4 реализован на 12/13 (Мой ноутбук — GA63H). Далее: пересборка makepkg + визуальная проверка в VM, torch/GPU, внешние пакеты, GA63H.

Сессия 74 · [Разделы «Разработка» и «Диски»](development/sessions/20261230-0145-EKT-74-dev-disks.md). Далее: разделы Горячие клавиши и Производительность, пересборка makepkg в VM, torch/GPU, внешние пакеты, GA63H.

Сессия 73 · [Раздел «Мультимедиа»](development/sessions/20261230-0141-EKT-73-multimedia.md). `catalog.format_multimedia`. Далее: пересборка makepkg в VM, оставшиеся разделы §14.4 (Горячие клавиши, Производительность, Разработка, Диски; Мой ноутбук — GA63H), torch/GPU, внешние пакеты, GA63H.

Сессия 72 · [Раздел «Wiki»](development/sessions/20261230-0136-EKT-72-wiki.md). `catalog.wiki_topics/format_wiki`; PKGBUILD включает installer/wiki. Далее: пересборка makepkg в VM, оставшиеся разделы §14.4 (Горячие клавиши, Производительность, Разработка, Мультимедиа, Диски; Мой ноутбук — GA63H), torch/GPU, внешние пакеты, GA63H.

Сессия 71 · [Раздел «Экспериментальные технологии»](development/sessions/20261230-0132-EKT-71-experimental-catalog.md). `hub/catalog.py` + навигация; PKGBUILD включает reserve. Далее: пересборка makepkg в VM, оставшиеся разделы §14.4 (Wiki, Горячие клавиши, Производительность, Разработка, Мультимедиа, Диски; Мой ноутбук — GA63H), torch/GPU, внешние пакеты, GA63H.

Сессия 70 · [VM-верификация установщика](development/sessions/20261230-0124-EKT-70-installer-vm-verify.md). В CachyOS 441 тест OK (и 60 по установщику). Далее: реальное исполнение на UEFI-VM, pacstrap/Limine; torch/GPU, внешние пакеты, скриншоты, GA63H.

Сессия 69 · [Генератор fstab установщика](development/sessions/20261230-0121-EKT-69-fstab.md). `install_execute.fstab_lines/text`. Далее: запись fstab в /mnt, pacstrap, Limine; реальное исполнение на UEFI-VM; torch/GPU, внешние пакеты, скриншоты, GA63H.

Сессия 68 · [Режим dual установщика](development/sessions/20261230-0117-EKT-68-dual-mode.md). `install_execute` поддерживает clean/second/dual. Далее: реальное исполнение на одноразовом диске UEFI-VM, torch/GPU, внешние пакеты, скриншоты, GA63H.

Сессия 67 · [Журнал прогресса установщика](development/sessions/20261230-0113-EKT-67-install-journal.md). `install_execute.run_staged` (этапы, возобновление, `journal.rerun`). Далее: проверка на одноразовом диске UEFI-VM, режим `dual`, torch/GPU, внешние пакеты, скриншоты, GA63H.

Сессия 66 · [Безопасное исполнение разметки](development/sessions/20261230-0107-EKT-66-install-execute-safe.md). `install_execute.execute()` (подтверждение необратимых, аргументы без shell) и режим `second`. Далее: интеграция с install_journal, режим `dual`, проверка на одноразовом диске UEFI-VM; плюс torch/GPU, внешние пакеты, скриншоты, GA63H.

Сессия 65 · [Dry-run исполнитель разметки установщика](development/sessions/20261230-0102-EKT-65-install-execute.md). `install_execute.py` генерирует команды разметки (sgdisk/cryptsetup/mkfs/подтомы/монтаж) dry-run с пометкой `[confirm]`. Далее: реальный исполнитель с подтверждением + install_journal, проверка на одноразовом диске UEFI-VM, режимы dual/second. Также остаются torch/GPU, внешние пакеты, визуальные скриншоты, GA63H.

Сессия 64 · [python smoke и GUI-запуск Fron Hub](development/sessions/20261230-0053-EKT-64-python-gui.md). python smoke 7/8 (torch/CUDA — ограничение GPU); новый Fron Hub запущен в COSMIC Wayland без падений (окно приветствия). Далее: torch CPU/GPU-машина, визуальное подтверждение окон и маркера, внешние пакеты (Android SDK, csharp-ls, mongodb, bruno), физический стенд GA63H.

Сессия 63 · [Исправление Kotlin и smoke профилей](development/sessions/20261230-0043-EKT-63-java-kotlin-smoke.md). java.py: `kotlinc -version`; smoke java/dotnet/databases/network — только внешние пакеты. Далее: python smoke при сети, внешние пакеты (Android SDK, csharp-ls, mongodb, bruno), визуальная проверка приветствия/справки в COSMIC.

Сессия 62 · [VM-проверка: LUKS/greeter и smoke Rust/JavaScript](development/sessions/20261230-0037-EKT-62-vm-verify.md). VM поднята холодным запуском (не saved-состояние): LUKS разблокирован инъекцией клавиатуры, cosmic-greeter active. В VM 410 тестов OK; rust и javascript smoke 9/9 после исправления rust.py (RUSTUP_HOME → реальный `~/.rustup`, `#[test]` в крейте) и `rustup default stable`; python smoke требует PyPI/uv. Далее: визуально проверить приветствие/справку в COSMIC, прогнать python smoke при сети, проверить горячую клавишу через cosmic-config.

Сессия 61 · [Глобальная горячая клавиша и ADR по Applet](development/sessions/20261230-0011-EKT-61-shortcut.md). R16-008: hub/shortcut.py (доступность cosmic-config + RON Spawn), статус в «Справке»; ADR-0013 — портал GlobalShortcuts в COSMIC отсутствует, регистрация вручную, R16-010 (Applet) отложен до libcosmic. 410 тестов, 2 пропущено, ошибок нет. Далее в VM: проверить shortcut.availability, применить RON-запись и убедиться, что Super+F открывает Fron Hub, а также проверить приветствие и справку из сессии 59.

Сессия 60 · [Справка и приветственное окно](development/sessions/20261229-2348-EKT-60-help-welcome.md). Добавлены контекстная справка (hub/help.py, кнопка «Справка») и приветственное окно первого входа (hub/welcome.py, маркер ~/.config/ruryos/fron-welcome-shown); PKGBUILD и integration.py дополнены, тесты tests/test_hub_help_welcome.py. 404 теста, 2 пропущено, ошибок нет. Далее в VM: пересобрать пакет, проверить приветствие и справку в GTK-сеансе, затем R16-008 (горячая клавиша) и R16-010 (Applet).

Сессия 59 · [COSMIC и профили в RuryOS-Workstation53](development/sessions/20261229-0056-EKT-59-vm-cosmic.md). Установлены COSMIC 1.12.0, `cosmic-greeter` и `vulkan-swrast`; выполнен вход в Wayland-сеанс и запуск Fron Hub через `gtk-launch io.ruryos.Fron`. Исправлены PKGBUILD (`$startdir`, установка `installer/__init__.py`, `update_check.py` и трёх TOML-профилей) и `strict_config` (удаляется `DisableDownloadTimeout`); профили `workstation` и `developer` установлены полностью, 1853 пакета, Hub показывает 96/96. VM: 396 тестов OK после переноса устаревшего `.git`-файла копии в `/tmp/RuryOS.gitfile-session58`; Windows: 396 OK, 2 пропущено. Далее перезагрузить VM и проверить вход через LUKS и greeter, открыть Hub из меню COSMIC, затем реализовать/проверить §16 (горячая клавиша, справка, апплет, приветственное окно) и проверить `fronctl doctor` от root.

Сессия 58 · [Профили драйверов и питания](development/sessions/20261228-1552-EKT-58-hardware-power.md). Добавлены `installer/hardware/` (§5: graphics/laptop/firmware) и `installer/power/` (§6: Eco/Balanced/Performance) с тестами `tests/test_hardware_power.py` (7). В RuryOS-Workstation53: тесты 7 OK, `graphics check` — missing 11 GPU/32-бит пакетов и 8 ручных требований, `laptop report` — 24 требования, `power check` — platform_profile/epp null, powerprofilesctl=true. M04-T01…T03 переведены в HARDWARE_PENDING (нужен GA63H), M06-T01 в IN_PROGRESS с blocker на целевое оборудование. Далее: на GA63H проверить GPU/PRIME/CUDA и оба ядра, интерфейсы ноутбука, прошивки и применить/проверить профили питания.

Сессия 57 · [CI, бенчмарки и релизная документация](development/sessions/20261228-1548-EKT-57-ci-benchmark-release.md). Добавлены `.github/workflows/ci.yml`, `benchmarks/bench.py` + README, `scripts/release/release_check.py`, `development/ACCEPTANCE.md`, `development/RELEASE-MATERIALS.md`, ADR-0013, `hub/PACKAGE.md`; `hub/integration.py` проверяет установку всех файлов PKGBUILD и `assistant/*.py`; `tests/test_automation.py`. В RuryOS-Workstation53: 23 целевых теста OK, release_check `ok=true` (14 файлов SHA-256), benchmark harness собрал реальные пробы (thermal недоступна), staging `package()` создал 18 файлов, wiki check 18 источников, reserve check 23 карточки. Windows: 388 тестов, 2 пропущено. M14-T01, M18-T03 приняты; M15-T01, M07-T06 проверены; M17-T01, M18-T01/T02 в работе из-за отсутствия сравнения на GA63H и финального релиза. Далее: CI на GitHub, сравнительные бенчмарки и установка пакета на GA63H/в VM, остальные аппаратные критерии.

Сессия 56 · [Smoke-проверки профилей в VM](development/sessions/20261228-1535-EKT-56-vm-smoke.md). В RuryOS-Workstation53 проверены `mpv` (4/4), `formats` (1/1), `languages` (1/1), `containers` (10/10) и `storage` (после исправления 6/6): исправлены путь `/usr/lib/gvfsd` и проверка вывода `mkfs.exfat --version`, возвращающего код 1; в `toolkit.invoke/run` добавлен `check`. На Windows полный набор — 382 теста, 2 пропущено, ошибок нет. В VM `tests.test_storage_formats` — 10 OK. Ограничения: `python smoke` остановлен по тайм-ауту 90 с (PyPI/uv), terminal/devtools не установлены в Workstation53, Secret Service/реальная модель/физическое оборудование не проверены. Далее: установить профиль developer и повторить smoke с сетью/кэшем, проверить Secret Service и реальный Ollama/llama.cpp, разобрать 3 ошибки `test_migration_backup` на Git 2.98.0 в VM.

Сессия 55 · [Вкладка «Помощник» Fron Hub](development/sessions/20261228-1309-EKT-55-assistant-ui.md). Добавлены раздел «Помощник» в `hub/fron.py`, GTK-free `hub/assistant/view.py`, 8 проверок `tests/test_assistant_ui.py`, установка `assistant/*.py` и зависимость `libsecret` в `hub/PKGBUILD`, описание в `hub/README.md`. В RuryOS-Workstation53 пройдены 56 целевых тестов, `integration.py check`, `bash -n hub/PKGBUILD`, GTK-проверка вкладки через Broadway в режиме disabled и реальный loopback HTTP-запрос к тестовому Ollama-совместимому серверу (mkfs.ext4 заблокирована). На Windows полный набор: 381 тест, 2 пропущено. Ограничения: Secret Service не запущен, реальная модель не поднималась, полный набор в VM имеет 3 ошибки `test_migration_backup` из-за Git 2.98.0. Далее: Secret Service/secret-tool, реальный Ollama/llama.cpp, визуальная проверка вкладки в COSMIC и разбор ошибок Git в VM.

Сессия 53 · [Профили пакетов и AI-помощник](development/sessions/20261228-0900-EKT-53-profiles-assistant.md). Backend Fron Hub AI §15: hub/assistant/ (config, secrets, providers, rag, engine, safety) — 7 провайдеров, офлайн-RAG, блокировка необратимых команд, согласия перед удалённым API; M13-T02…T05 переведены в IN_PROGRESS. Исправлены профили §7, §8, §12, §13 (python-onnxruntime-cuda, pandoc-cli, COMMANDS-кортежи, f-строки, PATH). 373 теста, 2 пропущено, ошибок нет. В RuryOS-Workstation53 пройдены check профилей (кроме задокументированных внешних пакетов и GPU) и smoke ассистента в режиме disabled; Secret Service недоступен, UI и реальные провайдеры не проверены. Далее: вкладка «Помощник» в hub/fron.py (GTK), реальный ключ через secret-tool, запрос к Ollama/llama.cpp на loopback, внешние пакеты и GPU-профиль.

Сессия 52 · [Накопители и форматы](development/sessions/20261226-2301-EKT-52-storage-formats.md). storage.py (§7) и formats.py (§8). 325 тестов, 2 пропущено, ошибок нет. Далее в CachyOS: storage.py и formats.py packages|check|smoke, сверить пакеты и проверить монтирование.

Сессия 51 · [Интеграция и архитектура Fron Hub](development/sessions/20261226-2257-EKT-51-fron-integration.md). PKGBUILD, AppStream, Desktop Entry, hub/integration.py; ADR-0011 (назначение и стек). 316 тестов, 2 пропущено, ошибок нет. Далее в CachyOS: desktop-file-validate, appstreamcli validate, makepkg, запуск gtk-launch io.ruryos.Fron.

Сессия 50 · [Нейросети, резервные инструменты, документация](development/sessions/20261226-2253-EKT-50-profiles.md). neural.py (§13), reserve.toml (23 карточки §17), sources.toml (18 источников §27). 310 тестов, 2 пропущено, ошибок нет. Далее в CachyOS: neural.py packages|check|smoke, reserve.py check, wiki.py check, сверить пакеты CUDA/PyTorch/ROCm.

Сессия 49 · [Конфигурация mpv M10](development/sessions/20261226-2243-EKT-49-mpv.md). Готовая сборка в installer/mpv/ (mpv.toml, mpv.conf, input.conf, profiles/, script-opts/, scripts/ и shaders/ README). 292 теста, 2 пропущено, ошибок нет. Далее в CachyOS: python3 installer/mpv/mpv.py packages|check|smoke, зафиксировать версии uosc/thumbfast/Anime4K и принять M10-T01…T06.

Сессия 48 · [Среды программирования M09](development/sessions/20261226-2225-EKT-48-languages.md). Профили §12 в installer/devtools/ (python, rust, javascript, dotnet, java, languages, databases, containers, network) с toolkit.py и шаблоны templates/python, templates/rust, templates/javascript со smoke.py. 283 теста, 2 пропущено, ошибок нет. Далее в CachyOS выполнить `python3 installer/devtools/<name>.py packages|check|smoke` для каждого профиля, сверить имена пакетов с репозиториями и принять задачи M09-T02…T11.

Сессия 54 · Налажено ведение дашборда и дневника разработки. В CHANGELOG.md восстановлены заголовки сессий 39–47, добавлена проверка структуры дневника и последнего протокола, дашборд отображает разделы, ссылки и блоки кода протоколов. Обновлён реестр файлов задач. Далее проверить загрузку LTS и cosmic-files-applet на Review46. [Дневник](development/sessions/20261228-1228-EKT-54-dashboard-diary.md).

Сессия 47 · [Обновление системы](development/Fron-Upgrade.png) через Polkit на RuryOS-Review46. [341 пакет обновлён](development/Fron-History47.png), COSMIC загружен на 7.3.9-1-cachyos. Далее проверить LTS и перезапуск cosmic-files-applet. [Дневник](development/sessions/20261220-2117-EKT-47-upgrade.md).

Сессия 46 · На RuryOS-Review46 доступна [подготовка к обновлению](development/Fron-Review.png) со снимком №14. [Дневник](development/sessions/20261220-1745-EKT-46-review.md). Далее проверить синхронизацию Limine.

Сессия 45 · [Снимки Snapper](development/Fron-Snapshots.png) через Polkit. [Дневник](development/sessions/20261220-1723-EKT-45-snapshots.md). Далее проверить видимость снимка в загрузочном меню клона.

Сессия 44 · [Службы systemd](development/Fron-Services.png) и [управление пользовательской службой](development/Fron-Service.png). [Дневник](development/sessions/20261220-1636-EKT-44-services.md). Фильтр сбоев проверен. Далее сверить системный список с systemctl --system --failed.

Сессия 43 · [Проверка обновлений](development/Fron-Updates.png) и [завершение своего процесса](development/Fron-Process.png) в COSMIC. [Дневник](development/sessions/20261220-1621-EKT-43-actions.md). Далее проверить недоступность зеркал на клоне.

Сессия 42 · [Системный обзор Fron Hub](development/Fron-Desktop.png) в COSMIC, графики и фильтруемая таблица процессов. [Дневник](development/sessions/20261220-1615-EKT-42-desktop.md). Далее проверить 1024×768 и длительную нагрузку.

Сессия 41 · [Ресурсы](development/Fron-Resources.png) и [диагностика](development/Fron-Diagnostics.png) в COSMIC, экспорт JSON. [Дневник](development/sessions/20261220-1603-EKT-41-monitor.md). Далее измерить PSS на ноутбуке, проверить длительную работу и малые окна.

Сессия 40 · [Окно Fron Hub](development/Fron-Hub.png) · [Дневник](development/sessions/20261220-1558-EKT-40-hub.md). В RuryOS-Workstation39 установлен нативный прототип. Запуск через gtk-launch io.ruryos.Fron. Далее интегрировать диагностику и адаптивную компоновку.

Сессия 39 · [Fron Workstation](development/Fron.html) · [Дневник](development/sessions/20261220-1548-EKT-39-fron.md). Профиль разработчика с 96 пакетами в RuryOS-Workstation39. В браузере доступен автономный обзор версий, поиск и копирование команд.

Далее проверить обновление данных панели из установленной системы. Исходная VM выключена.

Сессия 38 · [Внешний Seagate и экспорт конфигурации](development/sessions/20261213-2240-EKT-38-external.md). В CachyOS восстановлены и сверены 132 записи из четырёх тестовых ZIP с D:. Чтение большого TAR снова задержалось, SHA-256 не подтверждён. В копии VM проверены экспорт настроек по списку разрешённых полей и восстановление JSON из Restic. M02-T02 и M05-T01 остаются IN_PROGRESS.

RuryOS-Test имеет состояние running, две попытки guestcontrol завершились ошибкой запуска сессии, в журнале отставание таймера. Не сбрасывали VM. Проверить VBoxManage showvminfo RuryOS-Test и доступность консоли. RuryOS-Recovery36 штатно выключена. Дальше проверить политику очистки Snapper на модели. Для D: сначала диагностика USB и SeaTools Short Generic без ремонта, затем digest из сессии 38. Не использовать как единственный носитель. Восстановление ZIP через guestcontrol не проверяет прямое подключение USB к Linux.

Сессия 37 · [Восстановление двух версий из Restic](development/sessions/20261213-2158-EKT-37-restic.md). В копии VM и WSL прошла проверка синтетических данных после удаления источника. Обнаружены неверный пароль и повреждение архива. Предпросмотр очистки сохранил обе версии. M05-T01 остаётся IN_PROGRESS. Внешний диск D: недоступен.

RuryOS-Recovery36 выключена. RuryOS-Test работает в Temp. Сохранять оба стенда. Для повтора нужен Restic в PATH обычного пользователя Linux. Временную копию программы удалили. Выполнить python3 installer/virtualbox/restic_drill.py. Далее проверить политику Snapper при малом свободном месте на модели, подготовить экспорт конфигурации без секретов по R18-008. До работы с физическим архивом повторить диагностику из сессии 33.

Сессия 36 · [Восстановление системы в копии VM](development/sessions/20261213-2137-EKT-36-recovery.md). M05-T01 остаётся IN_PROGRESS. После отказа тестовой службы загрузили снимок через Limine и восстановили обычную загрузку. Файл в /home сохранился, прежний корень доступен как снимок №4. В копии проверен таймер Snapper. В основной VM изменение политики снимков не применялось.

Копия RuryOS-Recovery36 без сети в LocalAppData/RuryOS-Lab создана из M03-34-COSMIC до установки приложений. В ней после запуска из обычного меню выполнить из копии репозитория sudo python3 installer/virtualbox/check_recovery.py 3 4 5 256. Дальше проверить политику хранения при дефиците места на тестовых данных и подготовить проверку Restic с восстановлением в пустой каталог. D: сейчас недоступен. RuryOS-Test в Temp сохранять, диски не размечать. Команда limine-snapper-sync --help обновляет меню.

Сессия 35 · [Комплект приложений и проверка после перезагрузки](development/sessions/20261213-2122-EKT-35-workstation.md). M07-T05 принят по §9. Установлены 42 пакета профиля, все 32 строки покрыты, 5 практических тестов пройдены. Повторный запуск не изменил версии и число снимков. Дашборд разделяет результаты VM и приёмку всего проекта (8/245). Далее проверить sudo snapper list и findmnt -no SOURCE,OPTIONS / в VM, подготовить отдельную копию для испытания отката M05-T01. Не откатывать исходное окружение. Скрипты в /opt/ruryos/workstation, каталог VM всё ещё находится в Temp.

Сессия 34 · [Установка в VirtualBox](development/sessions/20261212-2236-EKT-34-virtualbox.md). На second.vdi без ISO загружены оба ядра. Основное ядро 7.3.7-2, COSMIC Wayland, Ghostty и Fish проверены. Zed использует программную графику. Два снимка Snapper, восстановление не проверено. Установщик требует дополнительных шагов для пакетов, прав и Snapper. Физическая приёмка HARDWARE_PENDING. В RuryOS-Test уже установлена система. Не повторять разметку. Проверить sudo snapper list, затем подготовить проверку отката в копии VM и автоматизацию шагов из installer/virtualbox/README.md. VM в Temp, не очищать каталог стенда.

Сессия 33 · M02-T01 / M02-T02. [Сверка ТЗ и порядок запуска](development/sessions/20261212-2144-EKT-33-readiness.md). На Windows доступны 14/16 разделов аудита. BitLocker и Secure Boot неизвестны. Четыре тестовых ZIP проверены, чтение TAR на Seagate задерживается. Единственную копию на D: не хранить. Исправлена изоляция тестов Wayland, 103 теста прошли, два пропущены. Приёмка без изменений. Далее повторить linux_audit и install_plan list в Live VM по командам в конце протокола 33. Номера устройств из сессии 32 устарели. Не полагаться на прежнюю оценку сроков.

## Предыдущая передача · 11 декабря

**Перенос разработки в Live CachyOS.** Репозиторий переносится архивом в гостевую VM (private GitHub не клонируется; передача через HTTP 10.0.2.2:8000). В Live после распаковки продолжить с чтения AGENTS.md, PROJECT_STATE.md, HANDOFF.md и SPECIFICATION.md; далее проверить install_plan на реальном hardware-report.json (~/audit-live): `list`, `second --target block-5 --keep block-2`, `clean --target block-2`. Актуальные диски: block-2=sda 64G (свободен), block-5=sdb 64G (свободен, второй SSD). Окружение — CachyOS 261123, Python 3 (проверено: скрипты аудита выполняются).

Сессия 32. Первый нативный аудит на живом CachyOS 261123 в UEFI-VM (VirtualBox 7.2.22). ISO верифицирован, манифест пакетов установщика сверен, исправлен парсер release_check (пустые строки). linux_audit.py отработал в Live: диски VM (sda/sdb 64G, оба свободны), CPU Ryzen 7 260, DRM, Secure Boot=False, сон s2idle. Протокол: development/sessions/20261211-0330-EKT-32-live-vm-audit.md. Оценка до физического перехода сохранена (3–5 сессий).

Сессия 31. Приняты M00-T19 (матрица трассируемости) и M00-T23 (визуализация процесса): §37.1 и §40 подтверждены. Добавлены углублённые тесты установщика (16 plan / 10 journal / 3 offline_kit). Протокол: development/sessions/20261210-2130-EKT-31-installer-deep-tests.md.

Сессия 30. Проверены WSL и ключи на внешнем диске exFAT: экспорт Ubuntu 3.4 ГБ, verify, импорт в тестовый дистрибутив и запуск — работает; CMS seal на exFAT работает, restore защитно останавливается (нет ACL), restore на NTFS совпадает. WSL-архив и ZIP оставлены в D:\fron-external-probe\ для повторной проверки в CachyOS. Протокол: development/sessions/20261210-2100-EKT-30-wsl-keys-external.md.

Сессия 29. Проверен перенос на внешний диск exFAT: документы, Git-репозиторий с исполняемым файлом, семейство связанных worktree — цепочка backup/verify/restore/compare прошла. Утилита миграции передаёт Git safe.directory. Протокол: development/sessions/20261210-1710-EKT-29-external-exfat.md.

Сессия 28. Проверены и зафиксированы как VERIFIED организационные задачи M00-T01…T05, T07…T18, T21, T24…T26. В README добавлен раздел «Структура репозитория», .gitignore дополнен ключами и резервными копиями. Протокол: development/sessions/20261210-1600-EKT-28-organization-acceptance.md.

Сессия 27. Добавлены JSON матрицы, ссылки и фильтры. Проверена цепочка от тестового lsblk до плана Second Drive, исправлена обработка неизвестной занятости разделов. Следующий пакет — загрузка в одноразовой UEFI-VM и проверка восстановления. Оценка до перехода и ограничения — development/sessions/20261210-0955-EKT-27-migration-readiness.md.

M02-T01. Отчёт DRM показывает модель панели, размеры и предпочтительный режим по EDID. Проверены фикстуры и пять кэшированных блоков Windows. Следующая проверка — на живом eDP в CachyOS. Протокол: development/sessions/20261209-0440-EKT-26-display-edid.md.

M02-T02. Windows-архив сохраняет режим исполняемости из индекса Git. Проверены три рабочих дерева, создан ZIP для повторной проверки в CachyOS. Команда и контрольная сумма — в development/sessions/20261209-0435-EKT-25-transfer-probe.md. Код в 10524ea, запись отчётности в Git в текущей среде недоступна.

M02-T02. Проверено восстановление связанных рабочих деревьев Git из копии ZIP в новом каталоге Windows. Следующий рубеж — восстановление в CachyOS с внешнего носителя. Изменения в рабочем дереве, .git доступен только для чтения. Протокол: development/sessions/20261209-0430-EKT-24-worktree-migration.md.

Сессия 23. Приняты расчёт прогресса и CLI разработки. Обновлены доска задач и правила укрупнённых сессий. Следующий пакет M02-T02 — перенос и восстановление Git worktree на временных данных. Протокол: development/sessions/20261208-1956-EKT-23-development-tools.md.

M00-T06 принята по всем 21 пунктам §30.2. Сверены 19 этапов и проверено поведение очереди зависимых и независимых задач. Следующая проверка — CLI по §39. Протокол: development/sessions/20261208-1949-EKT-22-roadmap-acceptance.md.

M02-T01 · модель и версия BIOS доступны при отказе CIM. Проверено в Windows PowerShell 5.1 на фикстурах и на GA63VH (FB09). Следующая проверка — сверка с CIM и доступность счётчиков диска. Протокол: development/sessions/20261208-1939-EKT-21-windows-firmware.md.

M00-T23 · сессия 20. Дашборд отображает полные записи сессий. После обновления отчётности выполните `python scripts/development/fron-dev report`, затем `python scripts/development/fron-dev validate`. Протокол: development/sessions/20261208-1929-EKT-20-dashboard.md.

M02-T01: нативный Windows-аудит на доступном хосте GA63VH собрал признаки CPU, режимы сна и сведения TPM. Для проверки дисков на целевой конфигурации требуется доступ к провайдеру хранения. Протокол: development/sessions/20261208-1850-EKT-19-windows-host.md.

M02-T01: тест Windows-аудита прошёл в Windows PowerShell 5.1.28000.3711 на фикстурах. Следующая проверка — дисковые счётчики на GA63H. Протокол: development/sessions/20261208-1848-EKT-18-windows-ps51.md.

M03-T05: offline_kit.py собирает переносимый ZIP из пакетов и подписей, сверенных с журналом, и двух инструкций. Полноту зависимостей и драйверов ещё предстоит проверить в VM без сети.

M03-T05: verify-packages проверяет набор локальных пакетов через pacman-key и сохраняет SHA-256 каждого проверенного файла. Следующая проверка — на Live ISO с настоящей парой пакет/подпись, затем с изменённой копией пакета.

M03-T05: планировщик по флагу --journal создаёт журнал предпросмотра. Повторный запуск со старым снимком и теми же параметрами сохраняет отметки этапов. При изменении плана или инвентаризации дисков нужен новый журнал.

M03-T05: журнал этапов хранит прогресс, поддерживает возобновление, повторный запуск, откат и защиту секретов; проверить подписи в Live ISO, затем прогнать сценарий прерывания в UEFI-VM. Проверка закладок на тестовых профилях пройдена. Следующий шаг M02-T02 — импортировать восстановленный HTML через меню браузера в чистом профиле, закрыть браузер и выполнить check_bookmarks.py по инструкции migration/windows/PROFILE-MIGRATION.md. Взвешенную приёмку по этапам показывает python scripts/development/fron-dev progress --milestones.

ТЗ 1.1, до релиза. Ветка main, базовый HEAD 52761e9. Итерация 15 в рабочем дереве. В текущей сессии .git доступен для чтения.

**Следующая проверка M02-T01 — нативный запуск Linux-аудита из Live ISO.** Экспортёр installer/preflight/linux_audit.py и тесты tests/test_linux_audit.py реализованы. На Windows семь проверок на фикстурах прошли. Инструкция нативного прогона и критерии находятся в development/test-reports/2026-12-08-linux-audit.md. На этом хосте WSL вернула E_ACCESSDENIED. Отдельно требуется проверка на целевом ноутбуке (M16).

**Следующий пакет M03:** проверить пакет 0.13.1-1 в Live ISO 261123 и подтвердить возможности headless для этой сборки, сверить JSON реального lsblk и sfdisk с новым планировщиком, проверить три режима на виртуальных дисках в UEFI-VM. До применения требуется сверка живой цели и отдельное подтверждение операций. По M02 остаются нативный GPG, ACL обычной Windows, импорт WSL и закладок, перенос на внешний носитель, связанные worktree и восстановление под Linux. Протокол — development/test-reports/2026-12-08-plan-keys.md.

Открыты проверка доступности дисковых счётчиков на GA63H и сверка режимов дисплея в COSMIC на целевой конфигурации.

Параллельная по зависимостям задача M01-T01 — сопоставить исходники headless-режима с пакетом конкретного ISO. Проверить сценарий в одноразовой UEFI-VM, записать версию, параметры LUKS2 и результат загрузки. Утилита fron-dev относится к разработке. Пользовательский fronctl и установщик остаются будущими компонентами.

Команды сверки ISO, пакетов и следующего запуска в Live приведены в development/test-reports/2026-12-08-release-wsl.md. VirtualBox 7.2.22 установлен, но COM-служба в этой среде возвращает E_ACCESSDENIED.

Воспроизведение из корня:

```text
python -m unittest discover -s tests -v
python scripts/development/fron-dev validate
python scripts/development/fron-dev report
```

В PowerShell запустить `.\tests\test_windows_audit.ps1`. История проверок и ограничения отражены в development/test-reports/2026-12-08-bootstrap.md. Для этой итерации Python запускается без сборки; Rust-компоненты пока отсутствуют.
