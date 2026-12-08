# 8 декабря 2026 · 19:39 ЕКТ · сессия 21 · M02-T01

Требования R2-2-005 и R2-2-006 (частично), раздел 2.2. Windows-аудит получает модель и версию BIOS из системного реестра при ошибке CIM или пустой выдаче. В резервных записях указывается источник registry. Объём памяти при этом остаётся неизвестным. Ревизия платы и аппаратная приёмка GA63H остаются открытыми.

Windows PowerShell 5.1, обычные права процесса. Проверка на фикстурах успешно завершилась, включая проверку модели, версии, отсутствующего объёма RAM и исключения приватного идентификатора. Нативный экспорт в отдельный временный каталог подтвердил модель GIGABYTE GAMING A16 3VH и BIOS FB09. Оба значения совпали с чтением реестра. Состояние дисковых счётчиков unavailable. Оба запуска завершились с кодом 0. Git доступен только для чтения.

Воспроизведение из корня:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File tests/test_windows_audit.ps1
$dest = Join-Path $env:TEMP ([guid]::NewGuid().ToString())
powershell.exe -NoProfile -ExecutionPolicy Bypass -File migration/windows/Export-FronHardware.ps1 -OutputDirectory $dest
python scripts/development/fron-dev report
python scripts/development/fron-dev validate
```

Следующая проверка на ноутбуке с доступом к CIM — повторить экспорт и сопоставить данные о платформе и прошивке с Win32_ComputerSystem и Win32_BIOS, затем проверить доступность Get-StorageReliabilityCounter.
