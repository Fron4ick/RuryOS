# Итоговые материалы · M18-T02

Чек-лист §25 ТЗ. Пути указаны относительно корня репозитория. Аппаратные
артефакты проверены на GA63H (сессии 103–108); статус `HARDWARE_PENDING`
снят для R25-017.

| ID | Материал | Статус | Путь / доказательство |
|---|---|---|---|
| R25-001 | Полный репозиторий исходного кода | VERIFIED | корень репозитория, ветка разработки |
| R25-002 | Загрузочный ISO или комплект подготовки ISO | VERIFIED | `installer/preflight/offline_kit.py`, `installer/virtualbox/README.md` |
| R25-003 | Установщик и манифесты конфигурации | VERIFIED | `installer/preflight/install_plan.py`, `profiles/` |
| R25-004 | Windows-утилита предварительной диагностики | VERIFIED | `migration/windows/Export-FronHardware.ps1` |
| R25-005 | Linux-утилита диагностики | VERIFIED | `installer/preflight/linux_audit.py` |
| R25-006 | Fron Hub устанавливаемым пакетом | VERIFIED | `hub/PKGBUILD`, `hub/integration.py` |
| R25-007 | Fron CLI | VERIFIED | `cli/fronctl`, `cli/README.md` |
| R25-008 | Комплект dotfiles | VERIFIED | `installer/terminal/`, `installer/mpv/`, `configs/` |
| R25-009 | Конфигурация mpv | VERIFIED | `installer/mpv/` |
| R25-010 | Шаблоны проектов | VERIFIED | `templates/` |
| R25-011 | Офлайн-документация | IN_PROGRESS | `installer/wiki/sources.toml`, `development/research/`; сборка Wiki впереди |
| R25-012 | Руководство по миграции | VERIFIED | `migration/windows/PROFILE-MIGRATION.md`, `KEY-TRANSFER.md` |
| R25-013 | Руководство по восстановлению | VERIFIED | `installer/virtualbox/RECOVERY.md`, `installer/recovery/` |
| R25-014 | Перечень пакетов с версиями и источниками | VERIFIED | профили пакетов и `installer/devtools/`; установка на GA63VH — [сессия 108](development/sessions/20270102-1151-EKT-108-live-apply.md) |
| R25-015 | Отчёт о лицензиях и сторонних зависимостях | IN_PROGRESS | `scripts/release/release_check.py` проверяет наличие сведений; полный отчёт впереди |
| R25-016 | Результаты бенчмарков | VERIFIED | `benchmarks/bench.py`; замеры на GA63VH — [сессия 106](development/sessions/20270101-1755-EKT-106-bench-neural.md) |
| R25-017 | Отчёт об аппаратной совместимости | VERIFIED | [сессия 103](development/sessions/20270101-1735-EKT-103-hardware-evidence.md) и [сессия 104](development/sessions/20270101-1745-EKT-104-visual-verification.md) |
| R25-018 | Release с контрольными суммами | IN_PROGRESS | `scripts/release/release_check.py`; финальный release после hardware |
| R25-019 | Инструкция по полной переустановке | VERIFIED | `README.md`, `installer/preflight/INSTALL-PLAN.md` |
| R25-020 | Сопровождение и повторная установка | VERIFIED | `CONTRIBUTING.md`, `development/ACCEPTANCE.md` |
