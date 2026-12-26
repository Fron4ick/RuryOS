# M09-T06 · Шаблоны JavaScript и TypeScript

Пять шаблонов покрывают R12-6-013. Каждый — автономный проект с package.json
(кроме html_css_js) и исходниками. Зависимости разрешаются pnpm или npm.

| Шаблон | Назначение | Стек |
|---|---|---|
| react | SPA на React через Vite | react, react-dom, @vitejs/plugin-react |
| vue | SPA на Vue через Vite | vue, @vitejs/plugin-vue |
| svelte | SPA на Svelte через Vite | svelte, @sveltejs/vite-plugin-svelte |
| typescript | Консольный TypeScript-проект | typescript |
| html_css_js | Обычный HTML/CSS/JS без сборки | — |

## Запуск шаблона

Скопируйте каталог и выполните в копии

~~~sh
pnpm install && pnpm dev        # react, vue, svelte
pnpm install && pnpm build      # typescript
open index.html                 # html_css_js
~~~

Шаблоны react, vue и svelte запускаются через Vite. Chromium для тестирования и
Playwright устанавливаются по профилю [javascript.toml](../../installer/devtools/javascript.toml).

## Автономная проверка

Из каталога templates/javascript выполните `python3 smoke.py`. Скрипт копирует
пять шаблонов, разбирает package.json и проверяет наличие исходников. Команда не
устанавливает зависимости и не запускает сборку. В stdout выводится JSON; код 0
означает успех, 1 — ошибку в шаблоне, 2 — неподходящую среду.
