# Стенд RuryOS-Test · EFI и два VDI по 64 GiB

Для сессии 34 использованы VirtualBox 7.2.22 и CachyOS Live 261123. ISO и журнал проверки описаны в сессии 32. [Границы адаптации](../../development/decisions/0005-virtualbox-profile.md).

## Повторяемая диагностика

Из корня проекта в Live выполнить команды ниже. До запуска проверить в VBoxManage showvminfo привязку system.vdi к SATA 0 и second.vdi к SATA 1, включая родительскую цепочку снимков. На сохранённом диске и его разделах в Live должна быть включена защита от записи, на втором VDI — эмуляция SSD. Защиту ядра необходимо проверять после каждой перезагрузки.

~~~sh
out=$(mktemp -d)/audit
python3 installer/preflight/linux_audit.py --output "$out"
python3 installer/preflight/install_plan.py "$out/hardware-report.json" list
lsblk -o NAME,SIZE,RO,ROTA,MODEL,FSTYPE,MOUNTPOINTS
python3 installer/preflight/vm_profile.py
~~~

Последняя команда выдаёт только фрагмент для пустого или неактивного стенда. При открытом cryptroot ожидается отказ. Ни JSON из install_plan, ни фрагмент vm_profile нельзя использовать как готовый settings.json. До записи нужны снимок, проверка соответствия выбранного VDI и разрешение владельца. Новый запуск установщика переразмечает цель, не следует повторять его для проверки уже установленной системы.

## Особенность 0.13.1

Для воспроизведения эксперимента в приватном каталоге /run/rury34 (root, 0700, tmpfs) использованы отдельная копия штатного /usr/bin/pacstrap с именем pacstrap.real и исполняемый pacstrap-0.13.1.sh с именем pacstrap. Вызов установщика в отдельной службе systemd-run с параметром BindReadOnlyPaths=/run/rury34/pacstrap:/usr/bin/pacstrap. Для самой службы оставить UMask=0022. Маска 0077 допустима при создании закрытого файла, но её наследование pacstrap приводит к недоступности системных каталогов обычному пользователю. Параметры headless_mode=true, user_pass, root_pass, luks_passphrase добавлены только в закрытый settings.json (0600) в оперативной памяти. Секреты не помещать в Git или аргументы команд. Официальная [схема JSON](https://github.com/CachyOS/New-Cli-Installer/blob/0.13.1/docs/config.md).

## Проверка после установки

В Live при смонтированных корне и ESP указать путь к корню. В установленной гостевой ОС указать / вместо /mnt. Дополнительный флаг --tools требует fish, ghostty и zed.

~~~sh
python3 installer/preflight/check_target.py /mnt
~~~

Код 0 означает, что проверены fstab, набор пакетов и наличие файлов. Код 1 сообщает о расхождениях, 2 — о недоступной проверке. Отдельно проверить тип LUKS, загрузку без Live, оба ядра, вход в сеанс COSMIC, работу сети, сна и восстановления.

## COSMIC и Snapper

В [списке окружений CLI 0.13.1](https://github.com/CachyOS/New-Cli-Installer/blob/0.13.1/gucc/src/package_list.cpp) отсутствует cosmic. Этап Desktop может сообщать об успехе с пустым списком. Сверить пакеты с ISO следующей командой.

~~~sh
python3 installer/preflight/vm_packages.py /var/lib/cachyos-installer/net-profiles.toml
~~~

Для стенда 34 получено 28 уникальных имён с учётом Fish, Ghostty, Zed и virtualbox-guest-utils. Пакеты установлены отдельным шагом в смонтированный корень через arch-chroot и pacman -S --needed. Затем включены cosmic-greeter, vboxservice и NetworkManager, выбран graphical.target. Имя исполняемого файла Zed — zeditor.

При наличии отдельного /@snapshots штатное создание конфига Snapper может завершиться ошибкой существующего подтома. На чистом стенде 34 использован шаблон /etc/snapper/config-templates/cachyos-root в /etc/snapper/configs/root и SNAPPER_CONFIGS="root" в /etc/conf.d/snapper. Прежде чем применять это решение, проверить источник монтирования /.snapshots и отсутствие существующего конфига. Успех проверяется созданием и чтением списка снимков. Проверку восстановления проводить отдельно.
