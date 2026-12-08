# M02-T01 · Проверка Linux-экспортёра

Дата 8 декабря 2026 г. Среда исполнения тестов — Windows, Python 3.14.5. Для тестов созданы временные sysfs/procfs и подставлен ответ команды lsblk. Реальные файлы JSON и HTML записывались в отдельный временный каталог.

| Проверка | Результат |
|---|---|
| `python -m unittest discover -s tests -p test_linux_audit.py -v` | 7 тестов прошли, 1 тест нативной точки входа пропущен на Windows. |
| Данные и конфиденциальность | Две PCI-видеокарты, NVMe-контроллер, USB-модель, CPU, Secure Boot со значением false, TPM и режим сна обработаны. LUKS и BitLocker различены по сигнатуре. Контрольные серийные номера, UUID, имя mapper-устройства и метка тома отсутствуют в обоих файлах. Текст модели с угловыми скобками экранирован в HTML. |
| Сбой источника | Для ошибки запуска, тайм-аута и ненулевого кода lsblk группа дисков получила unavailable. Пустой доступный каталог TPM вернул ok с пустым списком. Повреждённые данные диска и EFI не мешали получить CPU. |
| Разметка | Учтены вложенные устройства и один RAID-узел с двумя родителями. В JSON переданы локальные номера устройств и связи между ними. |
| Публикация | Проверены совпадение HTML с моделью сохранённого JSON, повторный запуск с тем же путём, ошибка второго файла и чужой пустой каталог, появившийся перед публикацией. На этом хосте проверена ветвь Windows rename. |
| `.\tests\test_windows_audit.ps1` | Тест существующего Windows-экспортёра прошёл. |
| `python -m unittest discover -s tests -v` | Полный набор Python: 18 прошли, один нативный Linux-тест пропущен. |
| `python scripts/development/fron-dev validate` и `report` | Проверка прошла, панель development/dashboard.html пересобрана. |
| Нативный Linux | `wsl.exe --list --verbose` вернул Wsl/E_ACCESSDENIED. QEMU и Docker отсутствовали в PATH. Загрузка CachyOS и чтение настоящих Linux-интерфейсов в этой сессии не выполнены. |

## Следующая воспроизводимая проверка

Запуск из корня проекта в CachyOS Live:

```sh
python3 -m unittest discover -s tests -p test_linux_audit.py -v
python3 installer/preflight/linux_audit.py
```

Записать версию ISO, ядра, Python и util-linux. Убедиться, что тест нативной точки входа выполнен, считаны обе GPU при наличии и наблюдаемые разделы, повторный запуск с тем же путём отклонён. Сопоставить результаты с `lspci -nn` и `lsblk -o NAME,TYPE,SIZE,FSTYPE` на самой машине. В журнал занести наблюдаемые свойства и причины недоступности полей. Не публиковать сырые данные устройства.

## Проверенные интерфейсы

- [PCI sysfs Linux](https://docs.kernel.org/PCI/sysfs-pci.html)
- [Формат вывода lsblk и повторы узлов графа](https://man7.org/linux/man-pages/man8/lsblk.8.html)
- [Состояния сна ядра](https://docs.kernel.org/admin-guide/pm/sleep-states.html)
- [Атрибуты и данные переменных efivarfs](https://docs.kernel.org/filesystems/efivarfs.html)
- [Атомарная публикация с RENAME_NOREPLACE](https://man7.org/linux/man-pages/man2/renameat2.2.html)
