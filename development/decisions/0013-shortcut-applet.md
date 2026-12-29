# ADR-0013 · Глобальная горячая клавиша и COSMIC Applet

29 декабря 2026 · M12-T07 · §16 (R16-008, R16-010).

COSMIC (System76) не предоставляет XDG Desktop Portal GlobalShortcuts: интерфейс
отсутствует и во фронтенде org.freedesktop.portal.Desktop, и в бэкенде
org.freedesktop.impl.portal.desktop.cosmic (pop-os/xdg-desktop-portal-cosmic#4).
Нативное GTK-приложение поэтому не может зарегистрировать глобальную горячую
клавишу через портал, как это делают приложения под GNOME или KDE.

Действующий interim-механизм COSMIC — RON-записи в
~/.config/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom, которые читает
композитор через cosmic-config / cosmic-settings-daemon. Формат считается
временным и может измениться. Исходя из этого R16-008 реализуется как
вспомогательный модуль hub/shortcut.py: он проверяет доступность (наличие
cosmic-config в PATH) и формирует RON-запись Spawn(...) для открытия Fron Hub,
но не перезаписывает пользовательскую конфигурацию автоматически. Регистрацию
выполняет пользователь вручную по инструкции в hub/README.md.

R16-010 (необязательный COSMIC Applet) откладывается до отдельного компонента
libcosmic: он не входит в GTK-пакет Fron Hub и не блокирует остальные пункты §16.

Интерфейсы сверены с issues pop-os/cosmic-epoch (#1388, #288, #1959, #4082) и
pop-os/xdg-desktop-portal-cosmic#4.