# 30 декабря 2026 · 00:43 ЕКТ · 62 · M09-T07 (kotlin fix) / smoke java·dotnet·databases·network

## Проверено в VirtualBox

30 декабря · RuryOS-Workstation53 (CachyOS 7.3.9-1-cachyos): прогон smoke оставшихся профилей — java/dotnet/databases/network падают только на задокументированные внешние пакеты (sdkmanager, csharp-ls, mongod, bruno); исправлен java.py (`kotlinc -version` вместо `kotlin --version`) — Kotlin 2.4.21 теперь проверяется корректно.

## Результат

### Исправление Java/Kotlin

`installer/devtools/java.py` в `versions` вызывал `kotlin --version`, но раннер Kotlin 2.x не поддерживает этот флаг и возвращал код 1 («error: unknown option: --version»). Заменено на `kotlinc -version` (выводит `kotlinc-jvm 2.4.21`). После исправления smoke проходит java/javac/gradle/mvn/kotlinc/adb/fastboot и останавливается только на `sdkmanager` — внешнем Android SDK (задокументировано в java.md).

### Smoke профилей (без внешних пакетов)

- `java smoke` — ok=false: только `sdkmanager` (android-sdk-cmdline-tools-latest) и aapt2/android-studio (внешние).
- `dotnet smoke` — ok=false: только `csharp-ls` (внешний, ставится `dotnet tool install --global csharp-ls`).
- `databases smoke` — ok=false: только `mongod` (mongodb-bin отсутствует в официальных репозиториях; сервер в rootless Podman).
- `network smoke` — ok=false: только `bruno` (внешний, GitHub Releases/AUR).

Все прочие команды этих профилей (OpenJDK 27, Gradle, Maven, Kotlin 2.4.21, sqlite3/psql/mariadb/valkey-server/duckdb/dbeaver, wireshark/nmap/iperf3/tcpdump/mtr/dig/traceroute/wg/openvpn/http) отрабатывают. Это подтверждает, что smoke-скрипты корректно доходят до внешних компонентов и не скрывают ошибок.

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6; RuryOS-Workstation53 (CachyOS 7.3.9-1-cachyos, Python 3.14.10).

~~~sh
python -m unittest tests.test_java_env -q
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

В VM:

~~~sh
python3 -m installer.devtools.java smoke
python3 -m installer.devtools.dotnet smoke
python3 -m installer.devtools.databases smoke
python3 -m installer.devtools.network smoke
~~~

Windows: 410 тестов OK (2 пропущено). VM: java — только sdkmanager (внешний); dotnet — csharp-ls; databases — mongod; network — bruno.

## Ограничения

Внешние компоненты (Android SDK/Studio, csharp-ls, Rider, mongodb-bin, bruno) не устанавливались и отсутствуют в официальных репозиториях; их smoke ожидаемо не проходит. `python smoke` требует PyPI/uv. GPU-профиль neural не проверялся (нет NVIDIA-карты).

## Следующая проверка

При наличии сети прогнать `python smoke` (M09-T02); при необходимости установить внешние пакеты (Android SDK вручную, csharp-ls через dotnet tool, mongodb в rootless Podman, bruno из GitHub/AUR) и перепроверить соответствующие smoke. Затем визуальная проверка окон приветствия/справки в COSMIC-сеансе.