# GLSL-шейдеры mpv · R10-1-008

Совместимые GLSL-шейдеры копируются в `~/.config/mpv/shaders/` и подключаются
через `glsl-shaders` в профилях (например, profiles/anime.conf). Использовать
стабильные ревизии (R10-1-012).

| Шейдер | Репозиторий | Назначение |
|---|---|---|
| Anime4K | https://github.com/bloc97/Anime4K | Повышение резкости аниме (профиль Anime) |
| FSRCNNX | https://github.com/igv/FSRCNN-TensorFlow | Масштабирование |

Anime4K использует режимы Upscale и Restore; путь в профиле anime.conf сверяется
с фактическим именем файла после загрузки. Шейдеры включаются только явно
профилем Anime или Maximum Quality и не меняют изображение по умолчанию.