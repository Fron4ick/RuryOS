# 10 декабря 2026 · 17:10 ЕКТ · сессия 29 · M02-T02 · перенос на внешний носитель exFAT

Проверен рубеж M02-T02 «перенос на внешний носитель» на реальном внешнем диске Seagate Portable 250 ГБ (exFAT, диск D:). Среда — Windows, Python 3.14, Git 2.55, диск пустой (только System Volume Information). Все операции — на тестовых данных, созданных для эксперимента; пользовательские данные не затрагивались.

## Состав эксперимента

1. Создана тестовая папка `D:\fron-external-probe\main` с автономным Git-репозиторием: коммит, staged и unstaged изменения, untracked-файл `личное.txt`, пустой каталог, исключаемый `node_modules`, executable-скрипт `tool.sh` (100755 через index).
2. Папка `docs` с кириллическими именами и вложенными каталогами — эмуляция переноса документов/фото/загрузок.
3. Семейство связанных Git worktree `family2` (main + detached с `--relative-paths`).
4. Для каждого случая пройдена цепочка `backup` → копия ZIP (эмуляция переноса) → `verify` → `restore` → `compare` → ручная проверка Git (rev-parse, ls-files, status, worktree list, fsck).

## Результаты

| Сценарий | backup | verify | restore | compare | Git-проверка |
|---|---|---|---|---|---|
| Отдельный репозиторий с exec-флагом | ok (36) | ok | ok | ok | index/HEAD/worktree идентичны; exec 100755 сохранён в manifest и после restore |
| Папка документов с кириллицей | ok (5) | ok | ok | ok | файлы байт-в-байт (SHA-256 совпадает) |
| Семейство worktree `family2` | ok (32) | ok | ok | ok | worktree list (2 дерева, detached), fsck чистый |

Контрольные суммы сохраняемых архивов: `family2.zip` F274A5C6…55C8, `family.zip` F2A24EB5…6AC1, `docs.zip` 9622E11D…0BF4.

## Найденное ограничение и исправление

На exFAT (и других ФС без записи владельца) Git при каждом обращении к репозиторию возвращает `fatal: detected dubious ownership in repository at '...'`. Следствие: для связанных worktree `git config --local` из detached-каталога возвращал rc=128, из-за чего `migration_backup.py backup` отклонял семейство сообщением «External Git configuration or repository location requires separate migration».

Изменение `migration/windows/migration_backup.py`: вспомогательная функция `git()` внутри `snapshot()` теперь передаёт `-c safe.directory=<проект>` и для всех родительских каталогов. После этого резервное копирование и восстановление семейства worktree на exFAT работает без ручной глобальной настройки. Ручная проверка Git пользователем (`git worktree list`, `git fsck`) по-прежнему требует добавления каталога в `safe.directory` — это документировано в README.md.

Добавлен тест `test_git_safe_directory_announced_for_external_fs` в `tests/test_migration_backup.py`: проверяет, что `snapshot()` передаёт `-c safe.directory` для проекта и родителей.

## Воспроизведение

```text
python -m unittest discover -s tests -p test_migration_backup.py
python -m unittest discover -s tests -v
python scripts/development/fron-dev validate
python scripts/development/fron-dev report
```

Профильный набор миграции — 11 из 11. Общий прогон — 98 тестов (с добавленным), 96 прошли, 2 пропущены (Linux-only).

## Ограничения

- Восстановление проверено на exFAT в Windows. Проверка восстановления на Linux (CachyOS) с этого носителя остаётся открытой — итоговые ZIP (family2.zip, docs.zip) оставлены в `D:\fron-external-probe\media\` для повторной проверки.
- ACL Windows, временные метки и альтернативные потоки NTFS не переносятся (известное ограничение формата).
- Глобальные safe.directory, добавленные в процессе эксперимента для старых путей, не влияют на проект; код теперь работает без них.

## Следующий шаг

Повторить восстановление ZIP-архивов с внешнего диска в Linux (CachyOS Live) после перехода, включая `git fsck` и `worktree list` на целевой системе. Далее — продолжение M03-T03 (UEFI-VM) либо орг-доработка M00.