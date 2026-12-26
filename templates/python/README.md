# M09-T02 · Шаблоны проектов на Python

Семь шаблонов покрывают строки R12-2-016…R12-2-023. Каждый шаблон — автономный
проект с [pyproject.toml](https://packaging.python.org/en/latest/specifications/pyproject-toml/)
и исходниками в каталоге src. Зависимости объявляются в pyproject.toml и
разрешаются через [uv](https://docs.astral.sh/uv/) в виртуальном окружении,
чтобы не засорять системный интерпретатор (R12-2-015).

| Шаблон | Назначение | Зависимости |
|---|---|---|
| cli | Инструмент командной строки через argparse | — |
| web_server | Веб-сервер на Flask | flask |
| rest_api | REST API на FastAPI | fastapi, uvicorn |
| data_analysis | Анализ данных на Polars, NumPy, Pandas | polars, numpy, pandas, matplotlib |
| jupyter | Блокнот JupyterLab | jupyterlab, numpy, pandas, matplotlib |
| gui | Оконное приложение на tkinter | — (стандартная библиотека) |
| cuda | Проверка доступности CUDA через PyTorch | torch |

## Запуск шаблона

Скопируйте нужный каталог вместе с pyproject.toml и запустите в копии

~~~sh
uv sync
uv run rury-cli --help          # cli
uv run python -m web_server.app # web_server, в другом терминале
uv run uvicorn rest_api.main:app --reload
uv run python -m data_analysis.analyze
uv run jupyter lab              # jupyter
uv run python -m gui.app        # gui
uv run python -m cuda.device    # cuda
~~~

uv создаёт виртуальное окружение и lock-файл, ничего не записывая в системный
Python. Шаблон gui использует tkinter из стандартной библиотеки; для
промышленного GUI замените его на PySide6 или libcosmic. Шаблон cuda требует
установки CUDA Toolkit и совместимой сборки PyTorch; без GPU он выводит
cuda_available: False.

## Автономная проверка

Из каталога templates/python выполните `python3 smoke.py`. Скрипт копирует все
семь шаблонов во временный каталог, разбирает каждый pyproject.toml,
проверяет синтаксис исходников через ast.parse и структуру блокнота. Команда не
запускает приложения и не скачивает зависимости. В stdout выводится JSON; код 0
означает успех, 1 — ошибку в шаблоне, 2 — неподходящую среду.
