# M09-T08 · Дополнительные языки

Профиль [languages.toml](languages.toml) охватывает R12-8-001 — Go и Zig.
R12-8-002 описывает короткие методы установки остальных языков.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/languages.py packages
python3 installer/devtools/languages.py check
python3 installer/devtools/languages.py smoke
~~~

Короткие методы установки по R12-8-002:

| Язык | Метод установки |
|---|---|
| Lua | `sudo pacman -S lua` |
| Ruby | `sudo pacman -S ruby` |
| PHP | `sudo pacman -S php` |
| Swift | `sudo pacman -S swift` |
| Deno | `sudo pacman -S deno` |
| Haskell | `sudo pacman -S ghc cabal-install` или GHCup |

Специализированные инструменты ставятся по необходимости, не все сразу.