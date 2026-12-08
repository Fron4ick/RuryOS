# M01-T01, M02-T02 · образ для испытаний и импорт WSL

8 декабря 2026 года, Windows, PowerShell, Python 3.14. Выбран CachyOS Desktop 261123. Опубликованный манифест содержит cachyos-cli-installer-new и cachyos-installer-libs версии 0.13.1-1, util-linux версии 2.42.4-1. Эти версии относятся к составу выбранного образа. Параметры headless, поведение бинарника и итоговую загрузку предстоит проверить в VM. [Каталог выпуска](https://build.cachyos.org/ISO/desktop/261123/) · [Манифест](https://build.cachyos.org/ISO/desktop/261123/cachyos-desktop-linux-261123.pkgs.txt)

После получения ISO, файла контрольной суммы и списка пакетов из каталога выпуска выполнить в каталоге проекта:

```sh
python installer/preflight/release_check.py image cachyos-desktop-linux-261123.iso cachyos-desktop-linux-261123.iso.sha256
python installer/preflight/release_check.py manifest cachyos-desktop-linux-261123.pkgs.txt
```

Первая команда читает образ целиком и сравнивает его с SHA-256 в указанном файле. Подлинность источника проверяется по инструкции CachyOS. Вторая команда выводит ожидаемую и опубликованную версии каждого из трёх пакетов. В Live ISO с доступной копией проекта повторить сверку по локальной базе pacman и собрать отчёт:

```sh
python3 installer/preflight/release_check.py live
python3 installer/preflight/linux_audit.py --output audit-live-261123
```

При несовпадении версии или отсутствии пакета команда сверки возвращает код 1. [Проверка ISO CachyOS](https://wiki.cachyos.org/cachyos_basic/download/) · [Справочник pacman](https://man.archlinux.org/man/pacman.8.en)

| Проверка | Фактический результат |
|---|---|
| Проверка хоста | VBoxManage 7.2.22r175245 найден в Program Files. Запросы list vms и list dvds вернули E_ACCESSDENIED. В Downloads и workspace образ не найден. Запрос файла SHA-256 через curl завершился ошибкой DNS. |
| Проверка образа на фикстуре | SHA-256 совпал для исходных байтов. Изменённые байты и чужое имя отвергнуты. Сам образ выпуска локально не проверен. |
| Проверка манифеста | CLI проверен на совпадении версий, изменении версии и пустом манифесте. Отдельно проверен отказ при повторении имени пакета. |
| Восстановление WSL | На реальном временном TAR с подменённым вызовом службы проверены команда импорта WSL 2, контроль регистрации, занятые имя и каталог, повреждённый архив и частичный отказ. Данные при сбое сохраняются. Нативный импорт и запуск остаются открытыми. |
| Регрессия | python -m unittest discover -s tests — 56 тестов, 54 прошли, пропущены нативные Linux и GPG. tests/test_windows_audit.ps1 прошёл. |

Нативный сценарий WSL приведён в [инструкции миграции](../../migration/windows/PROFILE-MIGRATION.md). Установка в VM и проверки на GA63H ожидают соответствующей среды.
