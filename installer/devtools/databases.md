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