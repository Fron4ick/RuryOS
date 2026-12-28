# Fron Hub · установка пакета и проверка состава

`hub/PKGBUILD` устанавливает `fron.py`, `monitor.py`, `history.py`, модули
`assistant/*.py` и файлы интеграции в `/opt/fron/hub` и системные каталоги.
Проверка состава выполняется без изменения системы:

~~~sh
python hub/integration.py check
~~~

Для проверки самой функции `package()` из PKGBUILD можно выполнить в Linux:

~~~sh
tmp=$(mktemp -d)
(cd hub && pkgdir="$tmp" bash -c 'source PKGBUILD; package')
find "$tmp" -type f | sort
rm -rf "$tmp"
~~~

Полная установка и удаление пакета `fron-hub` через pacman проверяются на
тестовой CachyOS VM после сборки релиза.
