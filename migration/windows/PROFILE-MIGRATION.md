# Перенос профилей Windows в RuryOS

Команды выполняются из корня проекта в PowerShell. Закройте браузер и редактор перед экспортом. Выберите новый путь для архива на личном защищённом носителе. ZIP и WSL TAR хранят открытые данные. Закладки могут содержать приватные URL, а настройки редактора — токены, если они были записаны в конфигурацию.

## Закладки и настройки

Пример для стандартных профилей Edge и VS Code:

```powershell
python migration/windows/export_profiles.py --chromium "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default" --vscode "$env:APPDATA\Code\User" --output profiles-backup.zip
python migration/windows/migration_backup.py verify profiles-backup.zip
python migration/windows/migration_backup.py restore profiles-backup.zip profiles-restored
python migration/windows/migration_backup.py compare profiles-backup.zip profiles-restored
```

Используйте только параметры установленных приложений. Каждый флаг можно повторять. Для нескольких профилей сохраняется порядок аргументов внутри каждого типа. Укажите свой каталог профиля через интерфейс приложения.

| Параметр | Как выбрать каталог | Что восстанавливается |
|---|---|---|
| `--chromium` | Строка «Путь к профилю» на chrome://version или edge://version | Дерево локальных закладок в bookmarks.html. Если есть AccountBookmarks, он экспортируется отдельно. |
| `--firefox` | Корневой каталог нужного профиля в about:profiles | Папки, URL и разделители в HTML. История посещений и дублирующее дерево тегов исключены. При непустом SQLite-журнале экспорт останавливается; можно воспользоваться встроенным экспортом HTML. |
| `--vscode` | Каталог User или каталог конкретного именованного профиля | settings.json, keybindings.json, tasks.json и файлы JSON/code-snippets из snippets. |
| `--zed` | Папка, в которой редактор открыл пользовательский settings.json | settings.json, keymap.json, tasks.json и JSON-сниппеты. |

После compare откройте мастер импорта закладок в браузере, выберите HTML и импортируйте нужные файлы по одному. В редакторе откройте каталог пользовательских настроек и перенесите выбранные файлы после сравнения с существующими. Проверьте сочетания клавиш, сниппеты и абсолютные пути в задачах после перехода на Linux. Архив рассчитан на выбранные конфигурационные файлы; расширения и авторизации устанавливаются отдельно. [Импорт закладок Chrome](https://support.google.com/chrome/answer/96816) · [Закладки Firefox](https://support.mozilla.org/en-US/kb/export-firefox-bookmarks-to-backup-or-transfer)

## Экспорт WSL

Сохраните работу в дистрибутиве и завершите его процессы. Утилита проверяет список работающих дистрибутивов перед экспортом.

```powershell
python migration/windows/wsl_backup.py list
$distro = Read-Host 'Имя остановленного дистрибутива из списка'
python migration/windows/wsl_backup.py export "$distro" wsl-backup.tar
python migration/windows/wsl_backup.py verify wsl-backup.tar
Get-FileHash -Algorithm SHA256 -LiteralPath wsl-backup.tar
```

Сохраните SHA-256 отдельно и сравните после копирования на другой носитель. Команда verify полностью читает TAR; успешный запуск дистрибутива проверяется импортом. На тестовой Windows-машине с WSL 2, свободным именем RuryOS-Restore-Test и новым каталогом выполните:

```powershell
python migration/windows/wsl_backup.py restore RuryOS-Restore-Test "$env:LOCALAPPDATA\RuryOS-Restore-Test" .\wsl-backup.tar
wsl.exe -d RuryOS-Restore-Test -- cat /etc/os-release
```

Для импорта используйте собственный архив, ранее сверенный по SHA-256. Утилита проверяет TAR, свободное имя, новый каталог и регистрацию после импорта. При частичном сбое каталог сохраняется для диагностики. Первой командой внутри восстановленного дистрибутива проверьте его запуск, затем проверьте нужные файлы внутри тестового дистрибутива. Данные с подключённых Windows-томов резервируются отдельно. [Документация WSL](https://learn.microsoft.com/en-us/windows/wsl/basic-commands)

## Сверка после импорта закладок

После импорта HTML закройте браузер. Для примера выше с профилем Edge сверка локальных закладок запускается так:

```powershell
python migration/windows/check_bookmarks.py profiles-restored/chromium-1/bookmarks.html --chromium-file "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default\Bookmarks"
```

Для проверки в Firefox передайте тот же HTML и параметр `--firefox-profile` с путём из about:profiles. При импорте файла account-bookmarks.html укажите именно этот файл и то хранилище назначения, куда браузер поместил результат. На Linux CLI принимает те же параметры.

Код 0 означает, что группа найдена целиком и в исходном порядке. Допускаются внешняя папка импорта и другие закладки рядом с группой. Проверяются точные адреса, заголовки, пустые папки, дубликаты и разделители. Код 1 означает расхождение, в том числе когда браузер изменил адрес, удалил пустую папку или разделитель. Код 2 означает ошибку чтения. Утилита сравнивает текущее состояние и не устанавливает, когда появилась группа. Для испытания самого процесса используйте чистый профиль.

## OneDrive, BitLocker и возврат к Windows

1. **OneDrive.** Для выбранных папок включите «Всегда хранить на этом устройстве». Дождитесь завершения синхронизации, разберите ошибки и проверьте открытие файлов офлайн. Скопируйте нужные файлы в обычную локальную папку вне OneDrive, запустите предварительный план для этой папки и сверьте список, исключения и объём. Из такой копии можно выполнить backup → verify → restore → compare. Планировщик пропускает точки повторной обработки, в том числе некоторые локально доступные облачные объекты. [Значения значков OneDrive](https://support.microsoft.com/en-us/onedrive/what-do-the-onedrive-icons-mean)
2. **BitLocker.** Владелец открывает «Управление BitLocker» и сохраняет ключ восстановления отдельно от шифруемого диска. С другого устройства убедитесь, что можете получить ключ для нужного идентификатора. В дневник проекта заносится только факт проверки. [Резервная копия ключа](https://support.microsoft.com/en-us/windows/security/encryption/back-up-your-bitlocker-recovery-key)
3. **Возврат к Windows.** Подготовьте отдельную USB-флешку: мастер сотрёт её содержимое. После проверки выбранного устройства запустите «Диск восстановления», включите копирование системных файлов и завершите мастер. Личные документы и архивы держите на другом носителе. Через разовое меню загрузки проверьте вход в среду восстановления Windows и выйдите из неё без запуска переустановки. [Создание и использование носителя](https://support.microsoft.com/en-us/windows/experience/backup-recovery/recovery-drive)
