# M02-T01 · Три проверки Linux-аудита

Среда — Windows и Python 3.14.5. Временное дерево sysfs и JSON-ответы программ воспроизводят условия теста. Физических измерений в этой сессии нет.

| Пункт ТЗ | Что проверено |
|---|---|
| R2-2-010, SMART | Пройдены сценарии исправного и деградировавшего NVMe, отсутствия smartctl, отказа доступа, тайм-аута и повреждённого JSON. Проверены сохранение разметки при ошибке и отсутствие серийного номера в JSON и HTML. |
| R2-2-014, ACPI/WMI | Из тестового дерева извлечён ACPI HID и один GUID для двух экземпляров одного WMI-интерфейса. Экспортёр не вызывает методы прошивки. |
| R2-2-015, батарея и охлаждение | Получены заряд, порог окончания зарядки, обороты вентилятора и режим PWM. Отсутствующий порог представлен null, внешний источник питания исключён из списка батарей. |

`python -m unittest discover -s tests -v` — 22 прошли, один нативный тест пропущен. `./tests/test_windows_audit.ps1` — успешно. Общий статус M02-T01 остаётся IN_PROGRESS. При следующем запуске в CachyOS Live сверить значения с локальными smartctl и sysfs, записать фактические доступные поля, права процесса и версию пакета smartmontools.

Источники: [smartctl](https://man.archlinux.org/man/smartctl.8.en), [hwmon](https://docs.kernel.org/hwmon/sysfs-interface.html), [power supply](https://docs.kernel.org/power/power_supply_class.html), [WMI](https://docs.kernel.org/wmi/driver-development-guide.html).
