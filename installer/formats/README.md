# Поддержка файловых форматов · M07-T04

Профиль [formats.toml](formats.toml) охватывает приложения §8 (R8-018): FFmpeg,
GStreamer и плагины, libarchive, 7-Zip, распаковку RAR, ImageMagick, libheif,
libjxl, Poppler, DjVuLibre, Pandoc и ExifTool. В CachyOS/Arch Pandoc поставляется
пакетом `pandoc-cli` (предоставляет `pandoc`); ExifTool — пакетом
`perl-image-exiftool` (бинарник `exiftool`). Категории форматов R8-002…R8-017
обеспечиваются этими инструментами и настройкой MIME.

Из корня проекта выполнить

~~~sh
python3 installer/formats/formats.py packages
python3 installer/formats/formats.py check
python3 installer/formats/formats.py smoke
~~~

Архивы, документы, таблицы, презентации, электронные книги, изображения, фото
RAW, графика, видео, аудио, 3D, данные, образы дисков и субтитры открываются
установленными приложениями. MIME-ассоциации, контекстное меню и миниатюры
настраиваются COSMIC Files. Поддержка формата не обещает идеальное
редактирование проприетарных документов и DRM-контента (R8-020).