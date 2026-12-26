# M09-T06 · Проверка среды JavaScript и TypeScript

Профиль [javascript.toml](javascript.toml) охватывает строки §12.6 от R12-6-002
до R12-6-012. R12-6-001 вводит список, а R12-6-013 описывает шаблоны в
[templates/javascript/](../../templates/javascript/README.md). Среда выполнения,
менеджеры пакетов и глобальные инструменты — системные пакеты; Vite и Playwright
разрешаются на проект через pnpm.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/javascript.py packages
python3 installer/devtools/javascript.py check
python3 installer/devtools/javascript.py smoke
~~~

Команда `packages` печатает системные пакеты для pacman и инструменты для pnpm.
Команда `check` сверяет системные пакеты с базой pacman и ищет их исполняемые
файлы (для nodejs это node, для typescript — tsc); инструменты выводятся полем
`tools` и проверяются в `smoke`.

Проверку `smoke` запускать от обычного пользователя Linux. Сценарий проверяет
восемь групп:

| Группа | Что проверяется |
|---|---|
| runtime | Версии node, npm, pnpm и bun |
| typescript | tsc: версия и строгая проверка типов файла без вывода |
| biome | Biome: версия и проверка чистого файла |
| eslint | ESLint: версия |
| prettier | Prettier: версия и проверка форматирования |
| chromium | Chromium: версия |
| vite | Vite через pnpm dlx (требует сети или кэша) |
| playwright | Playwright через pnpm dlx (требует сети или кэша) |

Группы vite и playwright требуют доступа к npm-реестру либо прогретого кэша pnpm.
ESLint проверяется только по версии, поскольку фактическая проверка требует
конфигурации проекта. Для дочерних процессов задаётся временный HOME и
ограниченный набор переменных среды. Код 0 означает успех, 1 — неполный набор или
сбой, 2 — ошибку запуска. Шаблоны описаны в
[templates/javascript/README.md](../../templates/javascript/README.md).
