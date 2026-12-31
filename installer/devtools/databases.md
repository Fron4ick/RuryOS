# M09-T09 · Базы данных

Профиль [databases.toml](databases.toml) охватывает строки R12-9-002…R12-9-008.
R12-9-001 вводит список. R12-9-009 направляет серверные БД в rootless-контейнеры,
а R12-9-010 запрещает держать их постоянно запущенными.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/databases.py packages
python3 installer/devtools/databases.py check
python3 installer/devtools/databases.py smoke
~~~

SQLite и DuckDB — встраиваемые, работают без службы. PostgreSQL, MariaDB, Valkey
и MongoDB разворачиваются через Podman rootless (см. containers.toml), а не как
постоянные системные службы. DBeaver — графический клиент. Серверы запускаются
только на время работы и останавливаются после.

Пакета `mongodb-bin` нет в официальных репозиториях Arch/CachyOS; вместо него
в них есть `mongodb-compass` (GUI) и `mongodb-tools-bin` (утилиты). Сервер MongoDB
запускается в rootless-контейнере Podman; `check` показывает `mongodb-bin`
отсутствующим, пока пакет не установлен из AUR или контейнер не признан заменой
на уровне стенда.