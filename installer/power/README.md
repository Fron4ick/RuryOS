# Производительность и энергопотребление · M06

`power.toml` объявляет три системных профиля §6: Eco, Balanced и Performance,
а также системные настройки (ZRAM, journald, очистка кэша pacman, fstrim).
`power.py` не меняет систему: `plan` показывает намерения, `check` читает
фактические интерфейсы (`platform_profile`, `energy_performance_preference`,
governor) и честно возвращает `null` при их отсутствии.

~~~sh
python3 -m installer.power.power packages
python3 -m installer.power.power plan
python3 -m installer.power.power check
python3 -m unittest tests.test_hardware_power
~~~

Не используйте одновременно несколько менеджеров питания. Профили Eco,
Balanced и Performance применяются явно на целевом оборудовании после проверки
поддержки AMD P-State и sched_ext; защитные механизмы процессора и файловой
системы не отключаются.
