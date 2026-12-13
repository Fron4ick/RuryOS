# M05-T01 · Проверка отката в изолированной VM

Только для новой независимой копии с тестовыми данными и отключённой сетью. Не подключать исходные диски и общие каталоги. Восстановление заменяет корень копии. Для повторения создать новый клон с другим именем. Не повторять в рабочей системе. Снимки могут содержать секреты.

Проверить в VirtualBox отсутствие родительского VDI и физических устройств. В гостевой системе от root проверить findmnt для /, /home, /.snapshots и /boot. Ожидаются /@, /@home, /@snapshots и отдельный ESP. Записать ID корня и убедиться в наличии свободного места. В копии стенда 34 в /etc/default/limine и /boot/limine.conf убрали quiet, вместо splash задали plymouth.enable=0. В меню выставили timeout 60 и отключили remember_last_entry.

~~~sh
set -eu
test "$(ls /sys/class/net)" = lo
test "$(findmnt -no FSROOT /)" = /@
test "$(findmnt -no FSROOT --mountpoint /home)" = /@home
test "$(findmnt -no FSROOT --mountpoint /.snapshots)" = /@snapshots
btrfs inspect-internal rootid /
set -C
echo ready >/etc/rury-recovery36.conf
cat >/etc/systemd/system/rury-recovery36.service <<'UNIT'
[Unit]
Description=RuryOS recovery probe
[Service]
Type=oneshot
ExecStart=/usr/bin/grep -qx ready /etc/rury-recovery36.conf
RemainAfterExit=yes
[Install]
WantedBy=multi-user.target
UNIT
systemctl enable --now rury-recovery36
systemctl is-active rury-recovery36
good=$(snapper -c root create -p -d RuryOS-36-good)
echo "$good"
grep -qx ready "/.snapshots/$good/snapshot/etc/rury-recovery36.conf"
echo after-snapshot-36 >/home/.rury-recovery36
sha256sum /home/.rury-recovery36
echo broken >|/etc/rury-recovery36.conf
systemctl restart rury-recovery36 || systemctl is-failed rury-recovery36
systemctl is-failed rury-recovery36
limine-snapper-sync
~~~

1. Перезагрузить копию. В Limine открыть Snapshots, выбрать записанный номер и linux-cachyos. Проверить findmnt -no FSROOT /, свойство btrfs property get / ro, контрольную сумму и systemctl is-active rury-recovery36. Продолжать только из выбранного снимка с ro=true и исправной службой.
2. Вызвать limine-snapper-restore. Сверить номер, описание и метод replace. В версии 1.33.1 выбрать r, описать сохраняемый корень как RuryOS-36-broken. После успешного завершения перезагрузиться через обычный linux-cachyos. Проверить snapper list и ID старого корня в резервном снимке.
3. Для проверки периодичности только в копии выполнить команды ниже. На часовом расписании дождаться следующего часа. Для ускорения в сессии 36 до запуска таймера временно добавляли в /run/systemd/system/snapper-timeline.timer.d/probe36.conf секцию [Timer] с OnActiveSec=5s и AccuracySec=1s, затем выполняли systemctl daemon-reload. После срабатывания убрали этот файл, перечитали настройки и перезапустили таймер. Убедиться, что создан новый снимок с очисткой timeline.

~~~sh
snapper -c root set-config TIMELINE_CREATE=yes
systemctl enable --now snapper-timeline.timer
systemctl list-timers snapper-timeline.timer
snapper list
~~~

Проверка из каталога проекта только читает состояние. Аргументы по порядку — номера исправного, резервного и периодического снимков, затем исходный ID подтома. Пример для сессии 36

~~~sh
sudo python3 installer/virtualbox/check_recovery.py 3 4 5 256
~~~

Код 0 означает успешную проверку, 1 — расхождение, 2 — нет достаточных данных или неверные аргументы. До очистки снимков повторить проверку. Факт запуска по таймеру дополнительно проверить через systemctl status snapper-timeline.service. Наличие снимка с пометкой timeline само по себе не доказывает срабатывание таймера.

## Проверка файлового архива Restic

В Linux от обычного пользователя с Restic в PATH и временной файловой системой с поддержкой ссылок выполнить из корня проекта

~~~sh
restic version
python3 installer/virtualbox/restic_drill.py
~~~

Проверено с Restic 0.18.1. Скрипт не принимает пути или параметры. Он создаёт собственный временный репозиторий со случайным паролем, игнорирует настройки Restic из окружения и работает только с тестовыми файлами. Временный каталог автоматически очищается при штатном выходе. Для проверки сохранности реальных данных этот сценарий не подходит.

Успех означает код 0 и пять строк PASS. Проверяются отказ с неверным паролем, предпросмотр хранения последней версии без удаления, восстановление двух версий по полным ID и обнаружение повреждения. Только внутри одноразового архива скрипт инвертирует бит, затем возвращает исходный байт и повторяет полную проверку. Это имитация известной ошибки, не способ ремонта настоящих архивов.
