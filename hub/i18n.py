"""GTK-free localization for Fron Hub (§14.3 Russian/English)."""


TRANSLATIONS = {
    # multimedia categories and descriptions
    "Профили изображения": "Image profiles",
    "Скрипты": "Scripts",
    "Шейдеры": "Shaders",
    "Кодеки и инструменты": "Codecs and tools",
    "Исходное изображение (по умолчанию)": "Source image (default)",
    "Минимальная нагрузка": "Minimal load",
    "Качественное масштабирование фильмов": "High-quality movie scaling",
    "Умеренная обработка низкокачественного видео": "Moderate low-quality video processing",
    "Tone mapping и обработка HDR": "Tone mapping and HDR processing",
    "Тяжёлые шейдеры при достаточной производительности": "Heavy shaders when performance allows",
    "Современный OSD": "Modern OSD",
    "Превью при перемотке": "Seek preview",
    "Улучшение аниме": "Anime enhancement",
    "Повышение резкости": "Sharpening",
    "Мультимедийный фреймворк": "Multimedia framework",
    "Обработка видео на GPU": "GPU video processing",
    "Загрузка медиа": "Media download",
    # development categories and descriptions
    "Языки и среды": "Languages and environments",
    "Базы данных": "Databases",
    "Контейнеры": "Containers",
    "Сетевые инструменты": "Network tools",
    "шаблоны проектов": "project templates",
    "rootless-контейнеры": "rootless containers",
    "совместимый CLI": "compatible CLI",
    "анализ трафика": "traffic analysis",
    "сканирование сети": "network scanning",
    "тест пропускной способности": "throughput test",
    "API-клиент (внешний)": "API client (external)",
    # disks categories and descriptions
    "Файловые системы": "Filesystems",
    "Шифрование и тома": "Encryption and volumes",
    "Внешние устройства": "External devices",
    "Инструменты": "Tools",
    "разметка дисков": "disk partitioning",
    "монтирование и безопасное извлечение": "mounting and safe removal",
    # hotkeys descriptions
    "Прочие приложения": "Other applications",
    "Профиль Native": "Native profile",
    "Профиль Cinema": "Cinema profile",
    "Профиль Restoration": "Restoration profile",
    "Профиль Anime": "Anime profile",
    "Профиль Maximum Quality": "Maximum Quality profile",
    "Профиль Battery": "Battery profile",
    "Переключение tone-mapping": "Toggle tone-mapping",
    "Переключение интерполяции": "Toggle interpolation",
    "Переключение масштабирования": "Toggle scaling",
    "Переключение deband": "Toggle deband",
    "Справка по профилям": "Profile help",
    "Клавиши uosc": "uosc keybindings",
    "по умолчанию": "default",
    # performance categories and descriptions
    "Профили питания": "Power profiles",
    "Планировщики": "Schedulers",
    "Бенчмарки": "Benchmarks",
    "Минимальное энергопотребление": "Minimal power consumption",
    "Баланс по умолчанию": "Default balance",
    "Максимальная производительность": "Maximum performance",
    "Расширяемый планировщик": "Extensible scheduler",
    "Замеры производительности на целевом ноутбуке": "Performance measurements on the target laptop",
}


def tr(text, lang="en"):
    """Return text translated to lang; Russian is the source language."""
    if lang == "ru":
        return text
    return TRANSLATIONS.get(text, text)