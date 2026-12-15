# M09-T04 · Пример C17 и C++20

Статическая библиотека на C ограничивает значение заданным диапазоном. Программа на C++ вызывает библиотеку и печатает `volume=100`. Автотесты проверяют переставленные и совпадающие границы, выход из диапазона и крайние значения целого числа.

Нужны CMake 3.23 или новее, Ninja, GCC с библиотеками ASan и UBSan, Clang с инструментами разработки, GDB и LLDB. Для автоматического прогона нужен Python 3.11 или новее. Скопируйте шаблон вместе со скрытыми файлами. В каталоге копии выполните

~~~sh
cmake --preset clang
cmake --build --preset clang
ctest --preset clang --no-tests=error
./build/clang/range_demo
~~~

Для GCC подставьте `gcc` вместо `clang`. Для [AddressSanitizer и UndefinedBehaviorSanitizer](https://gcc.gnu.org/onlinedocs/gcc/Instrumentation-Options.html) используйте `sanitize`. Этот профиль наследует GCC, включает обе проверки на этапе компиляции и компоновки, отключает продолжение после обнаруженной ошибки. У каждого [профиля CMake](https://cmake.org/cmake/help/latest/manual/cmake-presets.7.html) свой каталог в build.

## Редактор и отладка

После конфигурации профиля clang редактор с [clangd](https://clangd.llvm.org/config) получает параметры из build/clang/compile_commands.json. Форматирование и статический анализ можно проверить отдельно

~~~sh
clang-format --dry-run --Werror clamp.c clamp.h main.cpp tests.cpp
clang-tidy -p build/clang clamp.c main.cpp tests.cpp
clangd --check=main.cpp
gdb build/clang/range_demo
~~~

В GDB поставьте точку останова командой `break clamp_int`, запустите `run` и посмотрите аргументы через `info args`. В LLDB откройте тот же файл командой `lldb build/clang/range_demo`, затем используйте `breakpoint set -n clamp_int`, `run` и `frame variable`.

## Дополнительный профиль vcpkg

Профиль активируется при непустой переменной VCPKG_ROOT. Укажите абсолютный путь к своей доверенной установке [vcpkg](https://learn.microsoft.com/en-us/vcpkg/users/buildsystems/cmake-integration), содержащей scripts/buildsystems/vcpkg.cmake. Включён классический режим без установки зависимостей из манифеста. У примера нет внешних библиотек.

~~~sh
export VCPKG_ROOT="$HOME/src/vcpkg"
cmake --preset vcpkg
cmake --build --preset vcpkg
ctest --preset vcpkg --no-tests=error
~~~

## Автономная проверка

Из каталога шаблона запустите `python3 smoke.py` от обычного пользователя Linux. Нужен временный каталог, разрешающий запуск исполняемых файлов. Скрипт собирает временную копию с тремя профилями, сверяет наличие флагов санитайзеров у всех исходных файлов и запускает CTest. Затем он проверяет формат, статический анализ, clangd для двух языков и поиск символа clamp_int через GDB и LLDB. Программа не устанавливает пакеты и не запускает профиль vcpkg. Проверка символов не требует подключения отладчика к живому процессу.

В stdout выводится JSON. Код 0 означает успех, 1 — сбой хотя бы одной группы, 2 — неподходящую среду или ошибку подготовки копии. Для подробной диагностики повторите команды проблемного профиля вручную.
