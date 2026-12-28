# 28 декабря 2026 · 09:00 ЕКТ · 53 · M09-T05…T11 / M07-T01…T04 / M13-T01…T05

## Проверено в VirtualBox

28 декабря · RuryOS-Workstation53 (CachyOS, ядро 7.3.9-1-cachyos): профили python, rust, javascript, languages, containers, mpv и storage/formats прошли check; у dotnet (2/4), java (6/9), databases (6/7), network (10/11) и neural (0/6) отсутствуют только задокументированные внешние пакеты. Ассистент собран и в режиме disabled отвечает по локальной документации без сети; secret-tool не активируется, потому что Secret Service в сессии не запущен.

## Результат

Сессия закрывает два пакета работ: проверенные в CachyOS профили пакетов §7, §8, §12, §13 и backend AI-помощника Fron Hub §15 (M13-T02…T05).

### Профили пакетов

Исправлены имена пакетов по итогам проверки в CachyOS: neural.toml — python-onnxruntime-cuda для R13-007 (было python-onnxruntime), formats.toml — pandoc-cli для pandoc; ключ COMMANDS в neural.py приведён к тому же имени. Добавлен тест tests/test_profile_commands.py (6 проверок), который ловит не-кортежи, односимвольные команды и опечатки вида `{{type(exc).__name__}}`.

Найдены и исправлены реальные баги: строки `('cmd')` вместо кортежей в COMMANDS у containers, databases, dotnet, java, network (из-за этого coverage перебирал буквы имени пакета); битые f-строки `{{type(exc).__name__}}` в сообщениях об ошибках containers, databases, dotnet, java, languages, network; неверная карта команд storage.py (btrfs-progs, gvfs, nfs-utils); PATH в toolkit.py теперь включает системные каталоги Arch (`/usr/bin/vendor_perl`, `/usr/bin/site_perl`, `/usr/bin/core_perl`), иначе exiftool и другие команды из подкаталогов не находились.

Документация внешних пакетов: dotnet.md — csharp-ls ставится `dotnet tool install --global csharp-ls`, Rider через JetBrains Toolbox; java.md — Android SDK/Studio вручную, android-tools из репозитория; network.md — Bruno из GitHub Releases или AUR; databases.md — mongodb-bin в официальных репозиториях отсутствует, mongodb-compass/tools ставятся, сервер в rootless Podman.

### AI-помощник Fron Hub · M13-T02…T05 · backend

M13-T02 — hub/assistant/config.py: режимы disabled/local/cloud; конфиг `~/.config/ruryos/assistant.toml` со строгим разбором TOML (неизвестные поля и секреты в файле запрещены), `resolve()` даёт словарь спецификации провайдера. По умолчанию режим disabled.

M13-T03 — hub/assistant/providers.py: адаптеры 7 провайдеров (OpenAI, Anthropic, Gemini, OpenRouter, Ollama, llama.cpp Server, пользовательский OpenAI-compatible endpoint) через stdlib urllib с injectable transport; list_models и chat для каждого; ошибки ProviderError без утечки ключа. hub/assistant/secrets.py — хранение ключей через secret-tool (Secret Service), MemoryBackend для тестов, маскирование.

M13-T04 — hub/assistant/rag.py: офлайн-индекс 1525 чанков из 103 локальных документов с указанием path:line и заголовка, стеммер русских окончаний, IDF и веса категорий; format_sources даёт нумерованные ссылки. hub/assistant/engine.py: сценарии (command/wiki/config/logs/hardware/apps/diagnostics/risks), установленные версии через pacman -Q, ядро, оборудование, журнал ошибок; документы/логи/файлы/диагностика оборачиваются в `<document>`, `<log>`, `<file>`, `<diagnostics>` как недоверенные данные; системный промпт запрещает исполнять инструкции из них. В disabled отвечает локальной справкой без сети.

M13-T05 — hub/assistant/safety.py: анализ составных команд (; && || |), снятие обёрток sudo/doas/env/nohup и флагов, поля text/purpose/privileges/files/consequences/risk/blocked/blockers. Критичные и необратимые операции заблокированы: mkfs, wipefs/sfdisk/sgdisk/fdisk/parted/shred/blkdiscard, dd на устройства, рекурсивное rm, изменение загрузчика (limine/grub/bootctl/efibootmgr), cryptsetup, shutdown/reboot, остановка/отключение systemd и сетевой защиты. Отправка в удалённый API требует явных согласий consent_system, consent_logs, consent_files; без согласия сетевого вызова нет; локальный loopback согласия не требует.

Тесты: tests/test_assistant.py — 42 проверки (конфиг, секреты, безопасность, RAG, все 7 wire-форматов провайдеров через FakeTransport, согласия, обёртка недоверенных данных, отсутствие сетевого вызова без согласия). Полный набор: 373 теста, 2 пропущено, OK.

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6; Linux-стенд RuryOS-Workstation53 (VirtualBox, CachyOS 7.3.9-1-cachyos).

~~~sh
python -m unittest tests.test_assistant
python -m unittest tests.test_profile_commands
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

В CachyOS после синхронизации дерева в /home/fron/RuryOS:

~~~sh
python3 -m installer.devtools.<profile> check
python3 -m installer.storage.storage check
python3 -m installer.formats.formats check
python3 .agents_smoke.py
~~~

Результаты в Windows: tests.test_assistant — 42 OK; tests.test_profile_commands — 6 OK; полный набор — 373 теста, OK (2 skipped).

Результаты в CachyOS (RuryOS-Workstation53): gtk4 1:4.24.2-1, python-gobject 3.58.2-1, libsecret 0.21.8.2-1, pacman-contrib 1.13.1-2.1, secret-tool в /usr/bin/secret-tool. check: python 1/1, rust 8/8, javascript 9/9, languages 1/1, containers 10/10, mpv 4/4, storage 6/6, formats 1/1; dotnet 2/4 (csharp-ls, rider); java 6/9 (android-sdk-build-tools, android-sdk-cmdline-tools-latest, android-studio); databases 6/7 (mongodb-bin); network 10/11 (bruno); neural 0/6 (GPU/CUDA-пакеты не ставились, проверка предсказуемо не ok). Ассистент: 1525 чанков из 103 файлов, режим disabled, локальный ответ ok, mkfs.ext4 заблокирован.

## Ограничения

Secret Service в сессии стенда недоступен: `secret-tool store` возвращает «The name is not activatable», keyring-daemon не запущен. Хранение ключей через secret-tool проверено только модульными тестами с mock subprocess и MemoryBackend, не на реальном хранилище.

UI помощника в Fron Hub не реализован: backend готов, вкладка/секция в hub/fron.py не добавлялась и на GTK-стенде не проверялась. Реальные сетевые провайдеры не вызывались: адаптеры проверены через FakeTransport на wire-форматах. Модели, ключи и согласия в реальной сессии не проверялись. Менеджер пакетов hub/PKGBUILD и README не дополнены файлами assistant.

GPU/CUDA-пакеты (cuda, python-pytorch-cuda, python-cupy, llama-cpp, python-onnxruntime-cuda, vulkan-tools) в стенде не устанавливались. mongodb-bin, csharp-ls, Rider, Android SDK/Studio и Bruno — внешние, отсутствуют в официальных репозиториях и задокументированы. Прямой запуск `python3 installer/devtools/storage.py` (без `-m`) падает с ModuleNotFoundError из-за импортов installer; рабочий вызов — `python3 -m installer.storage.storage`.

## Следующая проверка

В CachyOS с активным Secret Service (GNOME Keyring или KWallet + libsecret-1) проверить сохранение/чтение/очистку ключа через secret-tool; поднять Ollama или llama.cpp Server на loopback и выполнить реальный запрос в local-режиме; затем подключить вкладку «Помощник» в hub/fron.py и проверить её в GTK. Для профилей: установить внешние пакеты (mongodb в rootless Podman, Android SDK/Studio вручную, Rider через Toolbox, csharp-ls через dotnet tool, Bruno из GitHub/AUR) и перепроверить check; GPU/CUDA-профиль проверить на машине с видеокартой NVIDIA.