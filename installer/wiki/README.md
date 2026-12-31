# Основные источники документации · M14-T01

Список [sources.toml](sources.toml) хранит 18 основных источников §27, сгруппированных
по разделам Wiki Fron Hub: CachyOS, Arch Linux, COSMIC, оборудование, мультимедиа,
Python, редактор, терминал, файлы, восстановление и нейросети.

## Проверка

~~~sh
python3 installer/wiki/wiki.py sources
python3 installer/wiki/wiki.py check
~~~

`sources` печатает источники, сгруппированные по темам. `check` сверяет список с
реестром требований R27-001…R27-018 и проверяет формат URL.