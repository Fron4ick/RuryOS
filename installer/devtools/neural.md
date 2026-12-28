# M13-T01 · Нейросети и GPU-вычисления

Профиль [neural.toml](neural.toml) охватывает строки R13-002…R13-008: CUDA Toolkit,
PyTorch с CUDA, CuPy, llama.cpp, ONNX Runtime и Vulkan-инструменты. R13-001 вводит
список; R13-006 (GGUF) — формат моделей, который загружает llama.cpp, а не пакет.

Из корня проекта выполнить

~~~sh
python3 installer/devtools/neural.py packages
python3 installer/devtools/neural.py check
python3 installer/devtools/neural.py smoke
~~~

`packages` печатает пакеты для pacman. `check` сверяет их с базой pacman и ищет
исполняемые файлы nvcc, llama-cli и vulkaninfo. `smoke` дополнительно проверяет
импорт torch, cupy и onnxruntime в Python. Пакет ONNX Runtime для GPU из
официальных репозиториев называется `python-onnxruntime-cuda` (предоставляет
`python-onnxruntime`); CPU-вариант — `python-onnxruntime-cpu`.

## Необязательные профили R13-009…R13-015

| Профиль | Способ установки |
|---|---|
| Ollama | `sudo pacman -S ollama-cuda` |
| ComfyUI | ручная установка из репозитория ComfyUI в venv |
| Локальная генерация изображений | ComfyUI + Stable Diffusion через venv |
| Whisper | `sudo pacman -S whisper.cpp` |
| Модели программирования | локальный сервер llama.cpp с моделью кода |
| Embedding-модели | локальный сервер llama.cpp или ONNX Runtime |

Модели подбираются по реально доступной VRAM и оперативной памяти (R13-016).
Десятки гигабайт весов не загружаются без подтверждения (R13-017). Серверы
нейросетей не запускаются при старте ОС, если пользователь не включил эту
функцию (R13-018) — развёртывание выполняется по требованию через systemd
пользовательские службы или вручную.