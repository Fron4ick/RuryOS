# M09-T05 · Проверка среды C# и .NET

Профиль [dotnet.toml](dotnet.toml) охватывает пакетные строки §12.5: dotnet SDK,
ASP.NET Core, C# Language Server и резервные редакторы Rider и VS Code. R12-5-001
и R12-5-002 вводят список. Остальные строки описывают возможности SDK, которые
проверяются в smoke, а не отдельными пакетами.

| Строка | Где реализовано |
|---|---|
| R12-5-005 NuGet | `dotnet nuget` из dotnet-sdk |
| R12-5-007 Форматирование | `dotnet format` |
| R12-5-008 Unit-тестирование | `dotnet test` и тестовые каркасы через NuGet |
| R12-5-009 Консоль и веб | `dotnet new console` и `dotnet new web` |
| R12-5-010 Avalonia | пакет Avalonia через NuGet |
| R12-5-012 WPF/WinForms | без нативной поддержки Linux — документировано |

Из корня проекта выполнить

~~~sh
python3 installer/devtools/dotnet.py packages
python3 installer/devtools/dotnet.py check
python3 installer/devtools/dotnet.py smoke
~~~

Команда `packages` печатает пакеты для pacman. Команда `check` сверяет их с базой
pacman и ищет исполняемые файлы. `smoke` выводит версии dotnet, csharp-ls и code.
Полная проверка сборки консольного и веб-приложения, форматирования и unit-тестов
требует расширения smoke на стенде. Avalonia собирается из исходников или через
NuGet; Rider устанавливается из JetBrains Toolbox. Кроссплатформенные GUI на .NET
строятся на Avalonia, так как WPF и Windows Forms не имеют полной поддержки Linux.

В официальных репозиториях Arch/CachyOS нет пакетов `csharp-ls` и `rider`.
`csharp-ls` ставится как глобальный инструмент .NET:
`dotnet tool install --global csharp-ls` (каталог `~/.dotnet/tools` должен быть в
PATH). `check` показывает их отсутствующими, пока они не установлены внешним
способом; `dotnet-sdk`, `aspnet-runtime` и `code` ставятся из репозиториев.