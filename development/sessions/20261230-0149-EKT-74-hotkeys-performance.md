# 30 декабря 2026 · 01:49 ЕКТ · 74 · M12-T04 (разделы «Горячие клавиши» и «Производительность»)

## Результат

Завершены реализуемые разделы Fron Hub §14.4:

- «Горячие клавиши»: `catalog.HOTKEYS` + `format_hotkeys(query)` — сочетания mpv §10.4 (Ctrl+0…9, F8, F9) и приложения по умолчанию (Ghostty/Zed/Yazi/Fish).
- «Производительность»: `catalog.PERFORMANCE` + `format_performance(query)` — профили питания (Eco/Balanced/Performance), планировщик sched_ext, бенчмарк fronctl.
- В `hub/fron.py` добавлены пункты навигации и методы `hotkeys_page()` / `performance_page()`.

Теперь реализованы 12 из 13 разделов §14.4; «Мой ноутбук» (характеристики, температура, MUX) требует физического GA63H. 4 новых теста (всего 22 в `tests/test_hub_catalog.py`). Полный набор — 463 теста, OK (2 пропущено).

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6.

~~~sh
python -m unittest tests.test_hub_catalog -q
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

463 теста, 2 пропущено, ошибок нет; fron-dev validate актуален.

## Ограничения

Разделы статичны. «Горячие клавиши» показывают только mpv (остальные приложения используют значения по умолчанию); «Производительность» не показывает фактические значения платформы (требует GA63H). Визуальная проверка и пересборка пакета в VM не выполнялись в этой сессии.

## Следующая проверка

В VM пересобрать пакет (`makepkg`) и визуально проверить все 12 разделов §14.4; раздел «Мой ноутбук» — на GA63H (HARDWARE_PENDING).