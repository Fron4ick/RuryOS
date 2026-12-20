# Fron Hub для RuryOS-Workstation39

В гостевой CachyOS требуются Python 3.11+, PyGObject, GTK 4, GioUnix и манифесты сессии 39 в /opt/fron39/installer. Из каталога hub в Linux для новой установки

~~~sh
desktop-file-validate io.ruryos.Fron.desktop
sudo install -Dm644 fron.py /opt/fron39/hub/fron.py
sudo install -Dm644 io.ruryos.Fron.svg /usr/local/share/icons/hicolor/scalable/apps/io.ruryos.Fron.svg
sudo install -Dm644 io.ruryos.Fron.desktop /usr/local/share/applications/io.ruryos.Fron.desktop
gtk-launch io.ruryos.Fron
~~~

Открывайте через меню приложений COSMIC от обычного пользователя. Вкладка «Программы» показывает доступные ярлыки из каталога, «Пакеты» — версии из профиля. Обновление перечитывает локальные данные. Кнопки команд только копируют текст.
