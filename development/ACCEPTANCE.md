# Критерии приёмки · M18-T01

Критерии из §24 ТЗ. Статус `HARDWARE_PENDING` означает, что требуется целевой
ноутбук GIGABYTE GAMING A16 GA63H; проверка в VirtualBox его не заменяет.

| ID | Критерий | Статус | Доказательство |
|---|---|---|---|
| R24-001 | Общее условие готовности проекта | IN_PROGRESS | проект не готов к финальной приёмке до аппаратных проверок |
| R24-002 | Установка воспроизводима на чистой системе | VERIFIED | `installer/preflight/INSTALL-PLAN.md`, сессии 34, 35, 53 |
| R24-003 | Первоначальная настройка автоматизирована | VERIFIED | `cli/`, `installer/workstation/`, `profiles/` |
| R24-004 | Безопасный выбор накопителя | VERIFIED | `installer/preflight/install_plan.py`, тесты |
| R24-005 | Приложения установлены или отражены как недоступные | VERIFIED | `installer/workstation/`, `development/test-reports/2026-12-13-workstation.md`, сессия 53 |
| R24-006 | Основное и резервное ядра | HARDWARE_PENDING | сессия 34 в VM; загрузка LTS на ноутбуке не проверена |
| R24-007 | Графическая система и аппаратное ускорение | HARDWARE_PENDING | `installer/hardware/` план; GPU ноутбука не проверен |
| R24-008 | Файловые системы | VERIFIED | `installer/storage/`, `installer/formats/`, сессия 55 |
| R24-009 | Файловые ассоциации | IN_PROGRESS | MIME-настройки COSMIC Files требуют проверки в сеансе COSMIC |
| R24-010 | mpv с миниатюрами, шейдерами и профилями | VERIFIED | `installer/mpv/`, `mpv smoke`, сессия 55 |
| R24-011 | Среды разработки | VERIFIED | `installer/devtools/`, `templates/`, сессии 48–55 |
| R24-012 | Fron Hub работает без интернета | VERIFIED | `hub/README.md`, офлайн `extension=alert` не используется, сессия 54 |
| R24-013 | AI-помощник необязателен | VERIFIED | режим `disabled` по умолчанию, `tests/test_assistant.py` |
| R24-014 | API-ключи хранятся безопасно | VERIFIED | `hub/assistant/secrets.py` (Secret Service), `tests/test_assistant.py` |
| R24-015 | Обновления сопровождаются снимками | HARDWARE_PENDING | `hub/fron-upgrade`, `installer/recovery/`, проверено в Review46, не на ноутбуке |
| R24-016 | Восстановление системы | HARDWARE_PENDING | сессии 36, 37, 38 в VM; ноутбук не проверен |
| R24-017 | Восстановление пользовательских данных | VERIFIED | `migration/windows/migration_backup.py`, сессия 38 |
| R24-018 | Нет необъяснимых постоянно работающих служб | HARDWARE_PENDING | проверка на целевом ноутбуке не выполнена |
| R24-019 | Подготовлена документация | IN_PROGRESS | README, реестры, дневник и Wiki-источники; офлайн-сборка Wiki впереди |
| R24-020 | Отчёт о тестировании и ограничениях | IN_PROGRESS | `development/sessions/`, `development/test-reports/`; финальный отчёт после hardware |

Финальная приёмка проекта невозможна без закрытия строк `HARDWARE_PENDING`.
