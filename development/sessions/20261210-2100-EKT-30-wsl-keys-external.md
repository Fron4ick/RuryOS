# 10 декабря 2026 · 21:00 ЕКТ · сессия 30 · M02-T02 · WSL и ключи на внешнем диске

Продолжение проверки переноса M02-T02 на реальном внешнем диске Seagate Portable 250 ГБ (exFAT, D:), подключённом владельцем. Среда — Windows, Python 3.14, WSL 2 с дистрибутивом Ubuntu 26.04.1 LTS, openssl из Git для Windows. Все операции — на тестовых данных; пользовательские данные не изменялись. Ubuntu для эксперимента экспортировалась в архив, сам дистрибутив не модифицировался.

## Экспорт и восстановление WSL

Экспорт остановленного дистрибутива Ubuntu на внешний диск: `python migration/windows/wsl_backup.py export Ubuntu D:\fron-external-probe\ubuntu-wsl.tar` — 135 251 запись, 3 359 257 816 байт. Verify повторно прочитал TAR без ошибок. SHA-256: `38BB6D019775F0CD8A3719C3928FE7AB7A0B92027EB96AC554D407F3D7C0A413`.

Импорт тестовой копии: `python migration/windows/wsl_backup.py restore RuryOS-Restore-Test "$env:LOCALAPPDATA\RuryOS-Restore-Test" ubuntu-wsl.tar` — дистрибутив зарегистрирован в WSL 2, первая команда внутри (`cat /etc/os-release`, `whoami`) вернула Ubuntu 26.04.1 LTS и имя пользователя f_roz. После проверки тестовый дистрибутив удалён (`wsl --unregister RuryOS-Restore-Test`), исходный Ubuntu остался. Найдена особенность среды: WSL-команды выводили служебное сообщение «Операция выполнена успешно» в UTF-16, что не влияет на работу утилиты (она восстанавливает кодировку).

## Перенос ключей CMS на внешнем диске

Сгенерированы тестовые RSA-2048 ключи: recipient (получатель), sender-secret (переносимый материал), самозаверенный сертификат получателя.

- `seal` на exFAT — работает: создан sealed.bin.
- `restore` на exFAT — останавливается с «Private Windows ACL could not be verified» и **не записывает ключ**. Причина: exFAT не поддерживает ACL Windows, утилита не может назначить и проверить отдельный ACL владельца. Это защитное поведение, а не потеря данных.
- `restore` на NTFS (каталог в C:\Users\...\Temp) — работает: восстановленный ключ совпал с исходным по SHA-256.

Вывод: внешний диск exFAT пригоден для архивов (ZIP, TAR, CMS-контейнеры), но расшифровку приватных ключей следует выполнять в каталоге NTFS или на Linux (tmpfs). Ограничение документировано в migration/windows/KEY-TRANSFER.md.

## Изменения

- `migration/windows/KEY-TRANSFER.md` — добавлено предупреждение об exFAT/FAT32 и подтверждённое поведение seal/restore.
- Отчётность сессии: CHANGELOG, PROJECT_STATE, HANDOFF, tasks.toml (evidence M02-T02).

## Воспроизведение

```text
python migration/windows/wsl_backup.py list
python migration/windows/wsl_backup.py verify ubuntu-wsl.tar
python -m unittest discover -s tests -v
python scripts/development/fron-dev validate
python scripts/development/fron-dev report
```

## Ограничения

- Импорт WSL проверен на этой Windows-машине; повторная проверка на CachyOS остаётся открытой.
- WSL-архив 3.4 ГБ оставлен на D:\fron-external-probe\ubuntu-wsl.tar для повторной проверки в Linux.
- Полный тестовый прогон Python — см. раздел «Воспроизведение»; локально 98 тестов (96 ok, 2 Linux-only).

## Следующий шаг

Повторить импорт WSL и восстановление ZIP на CachyOS (Live/установленная) после перехода. Затем M03-T03 (UEFI-VM) либо дальнейшая локальная орг-работа.