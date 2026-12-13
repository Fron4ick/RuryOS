# M07-T05 · Комплект приложений в RuryOS-Test · 13 декабря 2026

Аудит после перезагрузки в установленной CachyOS. Команда `python -I /opt/ruryos/workstation/workstation.py audit` подтвердила 32 строки, 42 пакета. Проверка файлов всех перечисленных пакетов через `pacman -Qk` завершилась с кодом 0. Перечень фиксирует версии на дату проверки. Для повторной установки используются доступные версии репозиториев.

| Пункт §9 | Пакеты и версии |
|---|---|
| R9-002 | cosmic-session 1:1.12.0-1, cosmic-comp 1:1.12.0-1, cosmic-panel 1:1.12.0-1, cosmic-settings 1:1.12.0-2 |
| R9-003 | cosmic-files 1:1.12.0-1 |
| R9-004 | yazi 26.9.1-2 |
| R9-005 | fsearch 0.3.2-3 |
| R9-006 | ghostty 1.4.0-2 |
| R9-007 | zed 1.32.0-1 |
| R9-008 | firefox 162.0-1, zen-browser-bin 1.26b-1 |
| R9-009 | libreoffice-fresh 26.8.3-1 |
| R9-010 | zathura 2026.10.23-2, zathura-pdf-poppler 2026.07.18-3, papers 51.1-1 |
| R9-011 | calibre 9.19.0-4 |
| R9-012 | loupe 51.2-1 |
| R9-013 | gimp 3.2.8-2, krita 6.0.5-1 |
| R9-014 | inkscape 1.4.4-8 |
| R9-015 | darktable 2:5.6.2-2 |
| R9-016 | blender 17:5.3.1-1 |
| R9-017 | freecad 26.3-2 |
| R9-018 | mpv 1:0.42.0-3 |
| R9-019 | kdenlive 26.12.0-2 |
| R9-020 | audacity 1:3.7.9-1 |
| R9-021 | obs-studio 33.0.3-1 |
| R9-022 | transmission-gtk 4.1.4-2 |
| R9-023 | mission-center 1.2.0-1 |
| R9-024 | krokiet 12.0.2-2 |
| R9-025 | rustdesk 1.5.5-2 |
| R9-026 | syncthing 2.2.0-1 |
| R9-027 | restic 0.20.0-1 |
| R9-028 | keepassxc 2.8.0-6 |
| R9-029 | file-roller 44.8-1, 7zip 26.06-1 |
| R9-030 | gparted 1.8.1-2 |
| R9-031 | llama-cpp 1.1.1-1 |
| R9-032 | podman 6.2.1-1 |
| R9-033 | ttf-jetbrains-mono-nerd 3.5.1-2, inter-font 4.1-1, noto-fonts 1:2026.12.01-1 |
