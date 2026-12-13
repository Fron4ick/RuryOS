# Приложения Workstation · §9

Из корня репозитория в установленной CachyOS. Нужен Python 3.11+. Вывод JSON содержит идентификаторы требований и обнаруженные версии. Состав задаётся в workstation.toml.

~~~sh
cd installer/workstation
python3 workstation.py audit
python3 workstation.py plan
~~~

Проверить список transaction и свободное место перед применением. В RuryOS-Test использовать доверенную копию скрипта и TOML с владельцем root. Применение устанавливает недостающие программы после проверки пакетов и снимка Snapper. Ход работы выводится в stderr. Код завершения 1 означает ошибку. Повторный запуск при полном составе возвращает unchanged.

~~~sh
sudo python3 -I /opt/ruryos/workstation/workstation.py apply-vm
python3 /opt/ruryos/workstation/smoke.py
~~~

Последнюю команду запускать без sudo в пользовательском сеансе с D-Bus. В отдельном временном каталоге проверяются LibreOffice, Inkscape, mpv с отключённым звуковым выходом, 7-Zip и Restic. Затем проверяются системные и пользовательские службы. Скрипт не запускает серверы. Проверка не оценивает качество звука, графическое ускорение или возможность отката системы.

[Границы решения](../../development/decisions/0006-workstation-profile.md) · [pacman](https://man.archlinux.org/man/pacman.8.en) · [политика подписей](https://man.archlinux.org/man/pacman.conf.5.en)
