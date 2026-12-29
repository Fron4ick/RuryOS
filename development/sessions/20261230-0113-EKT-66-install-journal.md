# 30 декабря 2026 · 01:13 ЕКТ · 66 · M03-T05 (журнал прогресса установщика)

## Результат

`installer/preflight/install_execute.py` интегрирован с журналом установки (`install_journal`):

- Каждый шаг `sequence()` теперь несёт поле `stage` — `partition` (sgdisk), `encrypt` (cryptsetup), `filesystem` (mkfs/mkswap), `subvolumes` (создание подтомов вместе с временным монтажом/размонтированием), `mount` (финальный монтаж, mkdir, swapon).
- `journal_stages()` — DAG из пяти этапов с зависимостями (`mount` зависит от `subvolumes` и т.д.) для `Journal.create`.
- `group_steps()` — группирует подряд идущие шаги по этапу; `stage_summary()` — счётчики по этапам.
- `run_staged(steps, journal, run, confirm)` — выполняет шаги поэтапно: уже завершённые (`DONE`) этапы пропускаются при возобновлении, необратимые требуют `confirm`, при ошибке/отказе этап помечается `FAILED` и исполнение останавливается. Прогресс фиксируется через `journal.set(RUNNING/DONE/FAILED)`.

Это реализует требования §4.5 «сохранение прогресса», «возобновление» и «повторные попытки» для этапа разметки накопителя.

Добавлено 6 тестов (всего 24 в `tests/test_install_execute.py`): счётчики этапов, непрерывность группировки, DAG этапов, возобновление с пропуском DONE, остановка без подтверждения, полное завершение всех этапов.

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6.

~~~sh
python -m unittest tests.test_install_execute -q
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

434 теста, 2 пропущено, ошибок нет; fron-dev validate актуален.

## Ограничения

Возобновление после `FAILED` требует `journal.rerun(name)` (сброс этапа) — `run_staged` сам не перезапускает неудачные этапы. Журнал тестируется на фикстуре и моках; реальное исполнение на диске не выполнялось. Режим `dual` не реализован.

## Следующая проверка

На одноразовом диске UEFI-VM прогнать `run_staged` с реальным исполнением безопасных этапов и подтверждением деструктивных, проверить возобновление после обрыва и откат через `journal.rerun`. Затем режим `dual`.