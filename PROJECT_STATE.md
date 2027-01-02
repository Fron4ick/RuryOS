# Состояние RuryOS · 2 января 2027

Сессия 108 · [Профили применены на GA63VH, живое меню Limine, fron-hub 0.2.0](development/sessions/20270102-1151-EKT-108-live-apply.md). Пакеты §5–§8/§12/§7.3 установлены на целевой машине (sudo владельца): NVIDIA 620.85.02 собрана под оба ядра (после перезагрузки), RADV + CUDA 13.5 проверены, zram 15 ГиБ zstd и power-profiles-daemon активны. Меню Limine живой системы перегенерировано (doctor: limine_linux-cachyos=true, limine_linux-cachyos-lts=true). fron-hub 0.2.0-1 установлен. Все 6 smoke-профилей зелёные, 564 теста. ACCEPTED: M04-T01/T03, M06-T01, M07-T01/T02/T04, M09-T02/T03/T06, M10-T01.

Сессия 107 · [Реальное исполнение установщика в UEFI-VM](development/sessions/20270101-1905-EKT-107-vm-installer-run.md). Все 22 шага установки исполнены на одноразовом диске: разметка, LUKS2, Btrfs, pacstrap 753 пакета, locale/services/snapper/mkinitcpio/Limine. Исправлены Journal (str→Path) и автоподстановка LUKS-UUID (sysfs-фолбэк). 561 тест.

Сессия 106 · [Бенчмарки и нейросети на целевом GA63VH](development/sessions/20270101-1755-EKT-106-bench-neural.md). Все цели §14.6 измерены и выполнены (старт 364.8 мс, PSS 85.3 МБ, поиск 17.6–25.8 мс); локальный AI сквозной (llama-server + RAG). Smoke: профили §7/§8 и менеджеры §12 не применены полностью — нужен sudo. 555 тестов.

Сессия 105 · [Установщик: pacstrap и Limine](development/sessions/20270101-1750-EKT-105-installer-boot.md). Стадии fstab→pacstrap→locale→services→snapper→initramfs→bootloader; `limine_snapper_sync.py` (меню в конвенции doctor, pacman-хук); 63 новых теста. Реальное исполнение — в одноразовой UEFI-VM.

Сессия 104 · [Визуальная проверка Fron Hub в COSMIC на GA63VH](development/sessions/20270101-1745-EKT-104-visual-verification.md). 18 разделов проверены через AT-SPI и попиксельный анализ: темы и подсветка совпадают с CSS. Исправлен баг переключателя языка (`Panel.relabel()`).

Сессия 103 · [Аппаратные свидетельства M04/M06](development/sessions/20270101-1735-EKT-103-hardware-evidence.md). Целевой GA63VH: amdgpu/mesa OK; RADV, NVIDIA (только легаси), amd-ucode, fwupd, power-profiles-daemon отсутствуют; 165 Гц не перечислен DRM. Установка пакетов требует sudo владельца.

Сессия 102 · [VM-проверка подсветки и горячих клавиш](development/sessions/20261231-0145-EKT-102-vm-verify.md). CachyOS: 512 тестов OK. §14.3 реализован по коду полностью.

Сессия 101 · [Горячие клавиши Fron Hub](development/sessions/20261231-0142-EKT-101-shortcuts.md). Ctrl+F/Q/B/L/T + каталог. 512 тестов OK. §14.3 реализован по коду полностью.

Сессия 100 · [Подсветка блоков кода](development/sessions/20261231-0138-EKT-100-highlight.md). `hub/highlight.py` + `code_label`. 512 тестов OK. §14.3 закрыт по коду (осталась визуальная проверка).

Сессия 99 · [Характеризация блокировки визуальной проверки](development/sessions/20261231-0133-EKT-99-visual-blocker.md). Дисплей VM готов; нужна модель с изображениями или владелец.

Сессия 98 · [VM-подтверждение локализации](development/sessions/20261231-0131-EKT-98-i18n-vm.md). CachyOS: 506 тестов OK; 17 разделов без утечек кириллицы.

Сессия 97 · [Завершение локализации кнопок/статуса](development/sessions/20261231-0129-EKT-97-ui-i18n.md). 57 вхождений + ~50 переводов; 506 тестов OK. §14.3 «Локализация» завершена (остались только динамические f-строки и имена приложений).

Сессия 96 · [Smoke профилей разработки в VM](development/sessions/20261231-0123-EKT-96-m09-smoke.md). M09 чистые (внешние пакеты и GPU ожидаемо отсутствуют); 506 тестов OK в VM.

Сессия 95 · [Локализация заголовков страниц](development/sessions/20261231-0120-EKT-95-headers-i18n.md). 25 строк + 19 переводов. 506 тестов OK. §14.3 локализация завершена (кроме мелких подписей кнопок).

Сессия 94 · [Полная локализация навигации](development/sessions/20261231-0117-EKT-94-nav-i18n.md). Исправлен баг подписи кнопок, `nav.SECTIONS`, 4 теста i18n. 506 тестов OK. §14.3 локализация навигации завершена.

Сессия 93 · [Быстрые действия в «Управлении»](development/sessions/20261231-0112-EKT-93-management-quick.md). Кнопки переходов; §14.5 «Предусмотреть кнопки» покрыто. 502 теста OK.

Сессия 92 · [Внешние пакеты в разделе «Разработка»](development/sessions/20261231-0108-EKT-92-dev-ext-pkgs.md). Каталог дополнен csharp-ls, Android SDK, MongoDB. 502 теста OK.

Сессия 91 · [Polkit-помощник профиля питания](development/sessions/20261231-0103-EKT-91-power-polkit.md). `fron-power` + политика + кнопки; ADR-0011. 502 теста OK. M12-T05: снимки/обновление/питание через помощники; остальные действия — справочник/непривилегированные.

Сессия 90 · [VM-замеры поиска по документации](development/sessions/20261231-0054-EKT-90-hub-perf-vm.md). CachyOS: поиск 38–59 мс, 498 тестов OK. R14-6-004 подтверждён на целевой платформе.

Сессия 89 · [Замеры производительности Fron Hub](development/sessions/20261231-0050-EKT-89-hub-perf.md). `hub/perf.py` + 4 теста; поиск по документации 49–68 мс (цель ≤100 мс). 498 тестов OK. M12-T06: R14-6-004 подтверждён, остальные цели ждут GA63H.

Сессия 88 · [Документация разделов и интерфейса](development/sessions/20261231-0044-EKT-88-hub-readme.md). `hub/README.md` дополнен (17 разделов, темы/язык/акцент/навигация). Код не менялся; тесты 494 OK (см. сессию 86).

Сессия 87 · [VM-верификация модулей Fron Hub](development/sessions/20261231-0040-EKT-87-hub-vm-verify2.md). В CachyOS 494 теста OK и пакет пересобран.

Сессия 86 · [Раздел «Управление системой»](development/sessions/20261231-0033-EKT-86-management.md). §14.5 каталог действий + навигация. 494 теста OK. M12-T05 остаётся IN_PROGRESS (Polkit-помощники для резервного копирования/питания не реализованы).

Сессия 85 · [Наследование акцентного цвета COSMIC](development/sessions/20261231-0028-EKT-85-accent.md). `hub/accent.py` + `theme.apply_accent`. 492 теста OK. §14.3 реализован полностью (за исключением визуальной проверки).

Сессия 84 · [Переключатель языка и локализация навигации](development/sessions/20261231-0022-EKT-84-lang-switch.md). Кнопка «Язык» + `self.lang`. 486 тестов OK. §14.3 локализация завершена; остаётся акцентный цвет COSMIC.

Сессия 83 · [Английская локализация assistant view](development/sessions/20261231-0019-EKT-83-i18n-view.md). `hub/assistant/view.py` + `lang`. 486 тестов OK. M12-T03 остаётся IN_PROGRESS.

Сессия 82 · [Английская локализация приветствия](development/sessions/20261231-0017-EKT-82-i18n-welcome.md). `hub/welcome.py` + `lang`. 482 теста OK. M12-T03 остаётся IN_PROGRESS.

Сессия 81 · [Английская локализация справки](development/sessions/20261231-0014-EKT-81-i18n-help.md). `hub/help.py` + `lang`. 480 тестов OK. M12-T03 остаётся IN_PROGRESS.

Сессия 80 · [Английская локализация каталога](development/sessions/20261231-0011-EKT-80-i18n.md). `hub/i18n.py` + `lang` в каталоге. 478 тестов OK. M12-T03 остаётся IN_PROGRESS.

Сессия 79 · [Светлая и тёмная темы Fron Hub](development/sessions/20261231-0007-EKT-79-theme.md). `hub/theme.py` + кнопка «Тема». 474 теста OK. M12-T03 остаётся IN_PROGRESS.

Сессия 78 · [UI избранных инструкций Fron Hub](development/sessions/20261230-0211-EKT-78-favorites-ui.md). Звёздочки избранного в «Командах». 470 тестов OK. M12-T03 остаётся IN_PROGRESS.

Сессия 77 · [История разделов и избранное Fron Hub](development/sessions/20261230-0208-EKT-77-nav-favorites.md). `hub/nav.py` (History/Favorites). 470 тестов OK. M12-T03 остаётся IN_PROGRESS.

Сессия 76 · [VM-верификация разделов Fron Hub](development/sessions/20261230-0156-EKT-76-hub-vm-verify.md). Пакет пересобран со всеми 12 разделами §14.4; 463 теста OK в CachyOS.

Сессия 75 · [Разделы «Горячие клавиши» и «Производительность»](development/sessions/20261230-0149-EKT-75-hotkeys-performance.md). Реализованы 12 из 13 разделов §14.4; «Мой ноутбук» — GA63H. 463 теста OK.

Сессия 74 · [Разделы «Разработка» и «Диски» Fron Hub](development/sessions/20261230-0145-EKT-74-dev-disks.md). 459 тестов OK. M12-T04 остаётся IN_PROGRESS (Горячие клавиши и Производительность ещё не реализованы; Мой ноутбук — GA63H).

Сессия 73 · [Раздел «Мультимедиа» Fron Hub](development/sessions/20261230-0141-EKT-73-multimedia.md). `catalog.format_multimedia`. 455 тестов OK. M12-T04 остаётся IN_PROGRESS (4 раздела §14.4 ещё не реализованы).

Сессия 72 · [Раздел «Wiki» Fron Hub](development/sessions/20261230-0136-EKT-72-wiki.md). `catalog.wiki_topics/format_wiki`. 451 тест OK. M12-T04 остаётся IN_PROGRESS (5 разделов §14.4 ещё не реализованы).

Сессия 71 · [Раздел «Экспериментальные технологии» Fron Hub](development/sessions/20261230-0132-EKT-71-experimental-catalog.md). `hub/catalog.py` + пункт навигации. 447 тестов OK. M12-T04 остаётся IN_PROGRESS (7 разделов §14.4 ещё не реализованы).

Сессия 70 · [VM-верификация установщика](development/sessions/20261230-0124-EKT-70-installer-vm-verify.md). В CachyOS 441 тест OK и тесты установщика 60 OK — кросс-платформенно.

Сессия 69 · [Генератор fstab установщика](development/sessions/20261230-0121-EKT-69-fstab.md). `install_execute.fstab_lines/text`, согласованный с валидатором check_target. 441 тест OK. M03-T04 остаётся IN_PROGRESS.

Сессия 68 · [Режим dual установщика](development/sessions/20261230-0117-EKT-68-dual-mode.md). `install_execute` поддерживает все три режима (clean/second/dual). 437 тестов OK. M03-T04 остаётся IN_PROGRESS.

Сессия 67 · [Журнал прогресса установщика](development/sessions/20261230-0113-EKT-67-install-journal.md). `install_execute` с этапами и `run_staged` (прогресс/возобновление через install_journal). 434 теста OK. M03-T05 остаётся IN_PROGRESS.

Сессия 66 · [Безопасное исполнение разметки](development/sessions/20261230-0107-EKT-66-install-execute-safe.md). `install_execute.execute()` с подтверждением необратимых шагов и режим `second`. 428 тестов OK. M03-T05 остаётся IN_PROGRESS.

Сессия 65 · [Dry-run исполнитель разметки установщика](development/sessions/20261230-0102-EKT-65-install-execute.md). `installer/preflight/install_execute.py` формирует команды разметки §4.4 (dry-run, пометка деструктивных шагов). 423 теста OK. M03-T04/T05 остаются IN_PROGRESS.

Сессия 64 · [python smoke и GUI-запуск Fron Hub](development/sessions/20261230-0053-EKT-64-python-gui.md). python smoke 7/8 (только torch/CUDA); новый Fron Hub запускается в COSMIC Wayland без падений. Свидетельства M09-T02, M12-T07.

Сессия 63 · [Исправление Kotlin и smoke профилей](development/sessions/20261230-0043-EKT-63-java-kotlin-smoke.md). Исправлен java.py (`kotlinc -version`); smoke java/dotnet/databases/network падают только на внешние пакеты. 410 тестов OK. Свидетельство M09-T07.

Сессия 62 · [VM-проверка: LUKS/greeter и smoke Rust/JavaScript](development/sessions/20261230-0037-EKT-62-vm-verify.md). Холодный запуск подтвердил LUKS-вход и cosmic-greeter; в VM 410 тестов OK, пакет fron-hub собирается с новыми модулями. Исправлен rust.py (RUSTUP_HOME + тест в крейте); rust и javascript smoke — 9/9. python smoke требует сети. Свидетельства M09-T03, M09-T06.

Сессия 61 · [Глобальная горячая клавиша и ADR по Applet](development/sessions/20261230-0011-EKT-61-shortcut.md). Реализован R16-008 (hub/shortcut.py: доступность cosmic-config + RON-запись Spawn), ADR-0013 фиксирует отсутствие портала GlobalShortcuts в COSMIC и откладывает R16-010 (Applet) до libcosmic. 410 тестов, 2 пропущено, ошибок нет. M12-T07 остаётся IN_PROGRESS до VM-проверки.

Сессия 60 · [Справка и приветственное окно Fron Hub](development/sessions/20261229-2348-EKT-60-help-welcome.md). Реализованы контекстная справка (hub/help.py) и приветственное окно первого входа (hub/welcome.py) для §16; PKGBUILD и интеграция дополнены, добавлены tests/test_hub_help_welcome.py. 404 теста, 2 пропущено, ошибок нет. M12-T07 остаётся IN_PROGRESS: горячая клавиша (R16-008) и COSMIC Applet (R16-010), а также визуальная проверка в VM.

Сессия 59 · [COSMIC и установка профилей в VM](development/sessions/20261229-0056-EKT-59-vm-cosmic.md). В RuryOS-Workstation53 установлены COSMIC 1.12.0 и `cosmic-greeter`, выполнен вход в Wayland-сеанс и из ярлыка `gtk-launch` запущен Fron Hub; полностью установлены профили `workstation` (31 пакет) и `developer` (29 пакетов), всего 1853 пакета, Fron Hub показывает профиль 96/96. Исправлены `hub/PKGBUILD` (`cd "$startdir"`, runtime-манифесты профилей и `update_check.py` в `/opt/fron/installer`) и `strict_config` pacman (удаление `DisableDownloadTimeout`, чтобы зависшее зеркало не блокировало установку). В VM пройдены 396 тестов (после удаления устаревшего gitfile копии), на Windows — 396 тестов, 2 пропущено. M12-T07 и M11-T01 остаются IN_PROGRESS; перезагрузка VM и оставшиеся пункты §16 требуют проверки.

Сессия 58 · [Профили драйверов и питания](development/sessions/20261228-1552-EKT-58-hardware-power.md). Добавлены профили §5 (graphics/laptop/firmware) и §6 (Eco/Balanced/Performance) с проверками без изменения системы; M04 переведены в HARDWARE_PENDING из-за отсутствия GA63H, M06-T01 в IN_PROGRESS. В RuryOS-Workstation53 прошли 7 тестов, graphics check показал отсутствующие GPU/32-бит пакеты, power check прочитал реальные интерфейсы. Далее нужны проверки на GA63H.

Сессия 57 · [CI, бенчмарки и релизная документация](development/sessions/20261228-1548-EKT-57-ci-benchmark-release.md). Добавлены `development/ACCEPTANCE.md` (§24), `development/RELEASE-MATERIALS.md` (§25), ADR-0013 (§28), CI-workflow, `benchmarks/bench.py` с реальными пробами и `scripts/release/release_check.py`; `hub/integration.py` проверяет полноту файлов PKGBUILD и `assistant/*.py`. В RuryOS-Workstation53 проверены 23 теста, release_check, benchmark harness, staging-упаковка Fron Hub (18 файлов), `wiki check` и `reserve check`. M14-T01 и M18-T03 приняты, M15-T01 и M07-T06 проверены; M17/M18-T01/T02 остаются в работе до аппаратных замеров и релиза. 388 тестов на Windows, 2 пропущено.

Сессия 56 · [Smoke-проверки профилей в VM](development/sessions/20261228-1535-EKT-56-vm-smoke.md). В RuryOS-Workstation53 прошли smoke mpv (4/4), formats, languages, containers и storage после исправления: gvfsd ищется в `/usr/lib/gvfsd`, а `mkfs.exfat --version` проверяется по выводу, поскольку exfatprogs возвращает код 1. `toolkit.invoke/run` получили параметр `check`; storage smoke теперь 6/6. На Windows 382 теста, 2 пропущено. Остались сети/внешние пакеты, Secret Service, реальная модель и физическое оборудование.

Сессия 55 · [Вкладка «Помощник» Fron Hub](development/sessions/20261228-1309-EKT-55-assistant-ui.md). В `hub/fron.py` добавлена вкладка «Помощник»: режимы disabled/local/cloud, провайдеры и модель, согласия для удалённых API, ответы с источниками и карточками команд; настройки хранятся в `~/.config/ruryos/assistant.toml`. В CachyOS RuryOS-Workstation53 проверены GTK-вкладка через Broadway, loopback-запрос к Ollama-совместимому серверу и блокировка mkfs.ext4. 381 тест на Windows, 8 новых проверок вкладки. Далее проверить реальный Secret Service, Ollama/llama.cpp и вкладку в COSMIC.

Сессия 53 · [Профили пакетов и AI-помощник](development/sessions/20261228-0900-EKT-53-profiles-assistant.md). Backend AI-помощника Fron Hub §15 (M13-T02…T05): режимы disabled/local/cloud, 7 провайдеров, секреты через secret-tool, офлайн-RAG (1525 чанков из 103 документов), анализ безопасности команд, согласия для удалённого API. Исправлены профили §7, §8, §12, §13 и 5 багов `COMMANDS`/f-строк; в CachyOS проверены check профилей и smoke ассистента. 373 теста, 2 пропущено, ошибок нет. UI помощника и реальные провайдеры не проверены.

Сессия 52 · [Накопители и форматы](development/sessions/20261226-2301-EKT-52-storage-formats.md). Профили §7 (storage.py) и §8 (formats.py). 325 тестов, 2 пропущено, ошибок нет.

Сессия 51 · [Интеграция и архитектура Fron Hub](development/sessions/20261226-2257-EKT-51-fron-integration.md). PKGBUILD, AppStream, ADR-0011 (§14.1, §14.2, §16). 316 тестов, 2 пропущено, ошибок нет.

Сессия 50 · [Нейросети, резервные инструменты, документация](development/sessions/20261226-2253-EKT-50-profiles.md). Профиль нейросетей §13, 23 карточки §17, 18 источников §27. 310 тестов, 2 пропущено, ошибок нет. Далее проверить smoke в CachyOS.

Сессия 49 · [Конфигурация mpv](development/sessions/20261226-2243-EKT-49-mpv.md). Готовая сборка в installer/mpv/ (пакеты, mpv.conf, input.conf, семь профилей, script-opts, README). 292 теста, 2 пропущено, ошибок нет. Далее проверить smoke в CachyOS и принять задачи.

Сессия 48 · [Среды программирования](development/sessions/20261226-2225-EKT-48-languages.md). Профили §12 для M09-T02…T11 (python, rust, javascript, dotnet, java, languages, databases, containers, network) и шаблоны templates/python, templates/rust, templates/javascript. 283 теста, 2 пропущено, ошибок нет. Далее проверить packages/check/smoke в CachyOS.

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

Сессия 37 · [Восстановление двух версий из Restic](development/sessions/20261213-2158-EKT-37-restic.md). В копии VM и WSL прошла проверка синтетических данных после удаления источника. Обнаружены неверный пароль и повреждение архива. Предпросмотр очистки сохранил обе версии. M05-T01 остаётся IN_PROGRESS. Внешний диск D: недоступен.

Сессия 36 · [Восстановление системы в копии VM](development/sessions/20261213-2137-EKT-36-recovery.md). M05-T01 остаётся IN_PROGRESS. После отказа тестовой службы загрузили снимок через Limine и восстановили обычную загрузку. Файл в /home сохранился, прежний корень доступен как снимок №4. В копии проверен таймер Snapper. В основной VM изменение политики снимков не применялось.

Сессия 35 · [Комплект приложений и проверка после перезагрузки](development/sessions/20261213-2122-EKT-35-workstation.md). M07-T05 принят по §9. Установлены 42 пакета профиля, все 32 строки покрыты, 5 практических тестов пройдены. Повторный запуск не изменил версии и число снимков. Дашборд разделяет результаты VM и приёмку всего проекта (8/245).

Сессия 34 · [Установка в VirtualBox](development/sessions/20261212-2236-EKT-34-virtualbox.md). На second.vdi без ISO загружены оба ядра. Основное ядро 7.3.7-2, COSMIC Wayland, Ghostty и Fish проверены. Zed использует программную графику. Два снимка Snapper, восстановление не проверено. Установщик требует дополнительных шагов для пакетов, прав и Snapper. Физическая приёмка HARDWARE_PENDING.

Сессия 33 · M02-T01 / M02-T02. [Сверка ТЗ и порядок запуска](development/sessions/20261212-2144-EKT-33-readiness.md). На Windows доступны 14/16 разделов аудита. BitLocker и Secure Boot неизвестны. Четыре тестовых ZIP проверены, чтение TAR на Seagate задерживается. Единственную копию на D: не хранить. Исправлена изоляция тестов Wayland, 103 теста прошли, два пропущены. Приёмка без изменений.

Сессия 32. Первый нативный аудит на живом CachyOS 261123 в UEFI-VM (VirtualBox 7.2.22). ISO верифицирован, манифест пакетов установщика сверен, исправлен парсер release_check (пустые строки). linux_audit.py отработал в Live: диски VM (sda/sdb 64G, оба свободны), CPU Ryzen 7 260, DRM, Secure Boot=False, сон s2idle. Протокол: development/sessions/20261211-0330-EKT-32-live-vm-audit.md.

Сессия 31. Приняты M00-T19 (матрица трассируемости) и M00-T23 (визуализация процесса): §37.1 и §40 подтверждены. Добавлены углублённые тесты установщика (16 plan / 10 journal / 3 offline_kit). Протокол: development/sessions/20261210-2130-EKT-31-installer-deep-tests.md.

Сессия 30. Проверены WSL и ключи на внешнем диске exFAT: экспорт Ubuntu 3.4 ГБ, verify, импорт в тестовый дистрибутив и запуск — работает; CMS seal на exFAT работает, restore защитно останавливается (нет ACL), restore на NTFS совпадает. Ограничение документировано в KEY-TRANSFER.md. Протокол: development/sessions/20261210-2100-EKT-30-wsl-keys-external.md.

Сессия 29. Проверен перенос на внешний диск exFAT: документы, Git-репозиторий с исполняемым файлом, семейство связанных worktree — цепочка backup/verify/restore/compare прошла. Утилита миграции передаёт Git safe.directory, ручная настройка для резервного копирования на exFAT не нужна. Протокол: development/sessions/20261210-1710-EKT-29-external-exfat.md.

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

M03-T05: добавлен журнал этапов установщика с сохранением и возобновлением прогресса, повторным запуском, откатом, отчётом и защитой секретов; исполнителя операций пока нет. Протокол — development/test-reports/2026-12-08-install-journal.md.

M03-T04: планировщик установки формирует предварительную разметку накопителя по разделу 4.4 — Limine, EFI 4 GiB, зашифрованный Btrfs, независимые подтома и необязательный дисковый swap для гибернации. Решение оформлено в ADR-0004. Протокол — development/test-reports/2026-12-08-storage-layout.md.

M00-T19: матрица трассируемости дополнена столбцами раздела ТЗ, компонента реализации, автоматических тестов, ручной проверки и известных ограничений из существующих полей задач. Протокол — development/test-reports/2026-12-08-traceability-matrix.md.

M00-T23: панель состояния дополнена разделами известных ошибок и истории версий. Оба раздела строятся из существующих статусов, блокировок и CHANGELOG.md, отдельная ручная система прогресса не создавалась. Протокол — development/test-reports/2026-12-08-dashboard-issues-versions.md.

M02-T02: после импорта можно сверить восстановленный HTML с деревом закрытого профиля Chromium или Firefox. M00-T20 и M00-T23: CLI и панель показывают число принятых задач и их вес по каждому модулю. Протокол — development/test-reports/2026-12-08-bookmarks-progress.md.

M01-T01 и M02-T02. Для ISO CachyOS Desktop 261123 зафиксированы версии трёх пакетов и реализована сверка ISO, манифеста и Live-среды. Восстановление WSL 2 получило команду restore. 54 из 56 Python-тестов прошли, два пропущены. Загрузка ISO и реальный импорт остаются открытыми.

M03-T03: появился первый дисковый предпросмотр для трёх режимов. Читает инвентаризацию, показывает сохраняемые диски и затрагиваемые разделы. Исполнителя операций с диском пока нет. M02-T02: перенос через OpenSSL CMS испытан на одноразовом SSH-ключе. Нативный GPG и публикация расшифрованного файла под Windows с подходящим ACL требуют отдельного прогона.

M02-T02: реализован выборочный экспорт профилей браузеров и редакторов с проверкой ZIP и сравнением после восстановления. Добавлена обёртка экспорта остановленного дистрибутива WSL и чтения TAR. Экспортёры испытаны на временных данных. Фактический вызов службы WSL на хосте завершился ошибкой. Инструкции OneDrive, BitLocker и Windows Recovery Drive доступны в migration/windows/PROFILE-MIGRATION.md.

M02-T02: реализованы backup, verify, restore и compare для обычных папок и автономных Git-проектов. На Windows выполнено восстановление тестового репозитория и сравнение HEAD, индекса, рабочего дерева и неотслеживаемого файла. Перенос связанных worktree, секретов и полная проверка в CachyOS остаются открытыми.

Windows-аудит дополнен девятью признаками CPU и батареей. Реализован предварительный план миграции выбранных пользовательских папок с объёмами, Git-проектами и исключениями. Пройдены 29 Python-тестов и PowerShell-сценарий. Нативный Linux-тест пропущен.

ТЗ 1.1. Рабочая ветка main. Текущая итерация M02-T01, аппаратная диагностика. Текст вложения совпал с локальным SPECIFICATION.md после нормализации переводов строк. Исходный документ сохранён.

Доступны реестры 19 этапов, задачи по разделам ТЗ, проверка согласованности, отчёт с поиском и два аппаратных экспортёра. Linux-экспортёр формирует JSON/HTML по DMI, CPU, PCI, USB, разметке дисков, Secure Boot, TPM и сну. Семь тестов Linux-экспортёра на фикстурах прошли. Нативный прогон и проверка GA63H открыты. Источники и протокол находятся в development/test-reports/2026-12-08-linux-audit.md.

Дорожная карта и CLI прошли техническую проверку согласно development/test-reports/2026-12-08-bootstrap.md. Состояние M02 — частичная реализация. Статус M16 — HARDWARE_PENDING. Установка CachyOS, восстановление, пакет Fron Hub, ISO, бенчмарки и релиз остаются в очереди. Решение о готовности к миграции требует проверок на VM и ноутбуке.
