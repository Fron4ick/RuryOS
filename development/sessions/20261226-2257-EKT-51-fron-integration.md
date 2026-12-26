# 26 декабря 2026 · 22:57 ЕКТ · 51 · M12-T01, M12-T02, M12-T07

## Результат

Интеграция Fron Hub в COSMIC и архитектура. Статус M12-T01, M12-T02 и M12-T07
переведён из BACKLOG в IN_PROGRESS.

M12-T07 (§16): подготовлены PKGBUILD, AppStream-метаданные io.ruryos.Fron.metainfo.xml,
обновлён Desktop Entry (Name=Fron Hub — Центр системы), проверены иконка и запуск;
hub/integration.py проверяет структуру всех четырёх артефактов.

M12-T01 и M12-T02 (§14.1, §14.2): ADR-0011 фиксирует назначение и технологический
стек Fron Hub — Rust, libcosmic/Iced, Tokio, SQLite и FTS5, TOML, Markdown, Serde,
D-Bus, Polkit, Secret Service, reqwest, llama.cpp/Ollama, без Electron и браузерной
обвязки. Функции COSMIC Settings не дублируются.

## Команды и среда

Windows, Python 3.13.14, Git worktree dsh-853d4a38-95e6.

~~~sh
python -m unittest tests.test_hub_integration -q
python -m unittest discover -s tests -q
python scripts/development/fron_dev.py report
python scripts/development/fron_dev.py validate
~~~

316 тестов, 2 пропущено, ошибок нет; fron-dev validate актуален.

## Ограничения

PKGBUILD и AppStream не собраны в пакет — проверяется только структура файлов.
Целевой Rust-клиент ещё не реализован; прототип Python проверяет интеграцию.
Глобальная горячая клавиша (R16-008), приветственное окно (R16-012) и AI-помощник
реализуются после нативного клиента. Сборка пакета и установка в COSMIC требуют VM.

## Следующая проверка

В CachyOS выполнить

~~~sh
desktop-file-validate hub/io.ruryos.Fron.desktop
appstreamcli validate hub/io.ruryos.Fron.metainfo.xml
makepkg -f --printsrcinfo
python3 hub/integration.py check
~~~

Собрать пакет makepkg, установить, проверить запуск gtk-launch io.ruryos.Fron и
наличие в меню приложений COSMIC. После нативного Rust-клиента отметить задачи
ACCEPTED с evidence.