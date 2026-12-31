# 28 декабря 2026 · 15:48 ЕКТ · 57 · M14-T01 / M15-T01 / M17-T01 / M18-T01…T03 / M07-T06

## Проверено в VirtualBox

28 декабря · RuryOS-Workstation53 (CachyOS, ядро 7.3.9-1-cachyos): прошли 23 теста automation/hub_integration/wiki/reserve, release_check подтвердил 14 материалов, benchmark harness выполнил реальные пробы, упаковка `hub/PKGBUILD` в временный pkgdir создала 18 файлов, Wiki — 18 источников и 11 тем.

## Результат

Добавлены `development/ACCEPTANCE.md` (20 критериев §24), `development/RELEASE-MATERIALS.md` (19 материалов §25 + R25-020), ADR-0013 о главной цели §28, CI-workflow `.github/workflows/ci.yml`, harness `benchmarks/bench.py` для честных реальных замеров §23 и `scripts/release/release_check.py` с контрольными суммами материалов. `hub/integration.py` проверяет полноту установки всех файлов `hub/PKGBUILD`, включая `assistant/*.py` и `libsecret`; `hub/PACKAGE.md` описывает проверку состава пакета.

В RuryOS-Workstation53:
- `python3 -m unittest tests.test_automation tests.test_hub_integration tests.test_wiki tests.test_reserve -q` — 23 OK;
- `python3 scripts/release/release_check.py` — `ok=true`, 14 файлов с SHA-256;
- `python3 benchmarks/bench.py --label Workstation53-vm` — доступны пробы boot, app_start, file_search, compile, memory, battery; thermal недоступна (`available=false`), вымышленных значений нет;
- staging-упаковка `package()` из `hub/PKGBUILD` во временном `pkgdir` создала 18 файлов;
- `python3 -m installer.wiki.wiki check` — `{"sources": 18, "topics": 11}`;
- `python3 -m installer.reserve.reserve check` — 23 карточки, отсутствующие необязательные пакеты перечислены (код 1 ожидаем для чистой VM, каталог проверен).

На Windows полный набор — 388 тестов, 2 пропущено, ошибок нет; `hub/integration.py check` — `{"ok": true, "errors": []}`; `scripts/release/release_check.py` — `ok=true`.

## Команды и среда

Windows, Python 3.13.14, Git worktree `dsh-853d4a38-95e6`; RuryOS-Workstation53 (CachyOS 7.3.9-1-cachyos, Python 3.14.10).

~~~sh
python3 -m unittest tests.test_automation tests.test_hub_integration tests.test_wiki tests.test_reserve -q
python3 scripts/release/release_check.py
python3 benchmarks/bench.py --label Workstation53-vm
tmp=$(mktemp -d); (cd hub && pkgdir="$tmp" bash -c 'source PKGBUILD; package'); find "$tmp" -type f | wc -l; rm -rf "$tmp"
python3 -m installer.wiki.wiki check
python3 -m installer.reserve.reserve check
~~~

## Ограничения

CI-workflow добавлен в репозиторий, но на GitHub Actions ещё не запускался. Benchmark harness собран, но сравнение штатной CachyOS и итоговой Workstation на целевом ноутбуке (R23-001, R23-018) не выполнено; значения Workstation53 — только VM-пробы. Полная установка/удаление `fron-hub` через pacman и финальный release с учётом hardware не проверены; `reserve check` возвращает отсутствующие необязательные инструменты. `development/ACCEPTANCE.md` содержит ожидаемые `HARDWARE_PENDING` до проверки GA63H.

## Следующая проверка

Запушить ветку и проверить CI на GitHub; выполнить сравнительные замеры на GA63H по `benchmarks/bench.py`; собрать и установить `fron-hub` pacman в тестовой VM с проверкой удаления; продолжить закрытие аппаратных критериев §24.

## Git

Изменения сессии зафиксированы отдельным коммитом с ID M14-T01 / M15-T01 / M17-T01 / M18-T01…T03 / M07-T06 после записи протокола.
