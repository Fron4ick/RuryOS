# M09-T11 · Сетевые инструменты

Профиль [network.toml](network.toml) охватывает строки R12-11-002…R12-11-012.
R12-11-001 вводит список. R12-11-013 требует выдавать анализаторам минимальные
полномочия.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/network.py packages
python3 installer/devtools/network.py check
python3 installer/devtools/network.py smoke
~~~

Wireshark и tcpdump требуют прав на захват трафика: добавляйте пользователя в
группу wireshark или используйте захват через sudo с минимальным объёмом прав,
а не запускайте GUI от root. Bruno — HTTP-клиент с графическим интерфейсом;
httpie — для командной строки. dig берётся из пакета bind, WireGuard — из
wireguard-tools.

В официальных репозиториях Arch/CachyOS пакета `bruno` нет: Bruno ставится из
GitHub Releases (AppImage/tarball) или из AUR (`bruno-bin`). `check` показывает
его отсутствующим, пока он не установлен внешним способом.