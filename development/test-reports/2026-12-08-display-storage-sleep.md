# M02-T01 · Дисплеи Linux, накопители и сон Windows

8 декабря 2026, Windows, Python 3.14.5, PowerShell. Три проверки §2.2 ТЗ.

| Требование | Метод | Результат |
|---|---|---|
| R2-2-016 | Тестовые DRM и JSON wlr-randr | Повторные разрешения объединены. При предпочтительных 165 Гц и активных 59,94 Гц экспортировано 59,94 Гц. Для отключённого выхода частота неизвестна. Без сеанса Wayland доступно перечисление DRM. |
| R2-2-010 | PowerShell, два тестовых физических диска | Отказ счётчиков одного диска не мешает чтению другого. Нулевой износ и ненулевые ошибки сохранены, серийный номер исключён. При запуске без подмены провайдера на этом хосте раздел получил unavailable. |
| R2-2-013 | Тест группировки и фактический запуск Windows-экспортёра | На данной машине powercfg сообщил о доступности S0 с сетью и гибернации. S1–S3, гибридный сон и быстрый запуск попали в группу недоступных. Физический переход в сон не выполнялся. |

`python -m unittest discover -s tests -v`: 24 прошли, один нативный Linux-тест пропущен. `./tests/test_windows_audit.ps1`: успешно. Для воспроизведения реального Windows-отчёта выполнить `./migration/windows/Export-FronHardware.ps1`. На GA63H остаётся сверить состояние дисков с данными драйвера и активный режим панели с настройками COSMIC.

Документация: [powercfg](https://learn.microsoft.com/en-us/windows-hardware/design/device-experiences/powercfg-command-line-options), [Storage Reliability Counter](https://learn.microsoft.com/en-us/powershell/module/storage/get-storagereliabilitycounter), [wlr-randr](https://man.archlinux.org/man/wlr-randr.1.en).
