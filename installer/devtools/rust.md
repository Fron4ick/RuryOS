# M09-T03 · Проверка окружения Rust

Профиль [rust.toml](rust.toml) охватывает строки §12.3 от R12-3-002 до
R12-3-013. R12-3-001 вводит список, R12-3-014 ограничивает nightly отдельными
проектами, а R12-3-015 описывает шаблоны в
[templates/rust/](../../templates/rust/README.md). Компоненты toolchain
(стабильный канал, cargo, rustfmt, clippy) устанавливаются через rustup;
остальные инструменты — системные пакеты.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/rust.py packages
python3 installer/devtools/rust.py check
python3 installer/devtools/rust.py smoke
~~~

Команда `packages` печатает системные пакеты для pacman и компоненты для
rustup. Команда `check` сверяет системные пакеты с локальной базой pacman и
ищет их исполняемые файлы в /usr/bin; компоненты toolchain выводятся полем
`toolchain` и проверяются в `smoke`.

Проверку `smoke` запускать от обычного пользователя Linux. Сценарий создаёт
временные проекты и проверяет девять групп без сети:

| Группа | Что проверяется |
|---|---|
| project | Сборка, тесты, форматирование, clippy и nextest небольшого крейта |
| toolchain | Версии rustc, cargo, rustfmt, clippy и отсутствие nightly в rustup |
| analyzer | rust-analyzer: вывод версии |
| nextest | cargo-nextest: вывод версии |
| watch | cargo-watch: вывод версии |
| audit | cargo-audit: вывод версии |
| deny | cargo-deny: вывод версии |
| sccache | sccache: вывод версии |
| mold | mold: вывод версии |

Группа toolchain дополнительно проверяет, что в списке установленных каналов
rustup нет nightly (R12-3-014). Для дочерних процессов задаётся временный HOME и
CARGO_HOME, а RUSTUP_HOME указывает на реальный `~/.rustup`, чтобы shim-команды
rustc/cargo находили установленный toolchain. Перед smoke выполните
`rustup default stable` (или `rustup toolchain install stable --component cargo,
rustfmt, clippy`) — иначе версии rustc/cargo не разрешатся. Результаты выводятся
в JSON без личных путей; код 0 означает успех, 1 — неполный набор или сбой,
2 — ошибку запуска.

Шаблоны проектов описаны в [templates/rust/README.md](../../templates/rust/README.md).
Аудит уязвимостей cargo-audit требует доступа к базе RustSec при первом запуске;
сборка с sccache и mold на реальном проекте проверяется отдельно.
