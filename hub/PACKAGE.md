# Fron Hub · установка пакета и проверка состава

`hub/PKGBUILD` устанавливает `fron.py`, `monitor.py`, `history.py`, модули
`assistant/*.py` в `/opt/fron/hub`, манифесты профилей и `update_check.py` в
`/opt/fron/installer`, а также файлы интеграции в системные каталоги.
Проверка состава выполняется без изменения системы:

~~~sh
python hub/integration.py check
~~~

Для проверки самой функции `package()` из PKGBUILD можно выполнить в Linux:

~~~sh
tmp=$(mktemp -d)
(cd hub && startdir="$PWD" pkgdir="$tmp" bash -c 'source PKGBUILD; package')
find "$tmp" -type f | sort
rm -rf "$tmp"
~~~

Полная установка и удаление пакета `fron-hub` через pacman проверяются на
тестовой CachyOS VM после сборки релиза.
