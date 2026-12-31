"""COSMIC global hotkey support for Fron Hub (§16, R16-008). GTK-free and unit-testable.

COSMIC (System76) does not yet expose the XDG GlobalShortcuts desktop portal
(pop-os/xdg-desktop-portal-cosmic#4). Custom shortcuts are stored as RON entries
under ~/.config/cosmic/com.system76.CosmicSettings.Shortcuts/v1/custom and run a
command through the compositor. This module probes availability and produces the
RON entry; it never rewrites user configuration automatically.
"""

import shutil
from pathlib import Path


SHORTCUTS_DIR = Path(".config") / "cosmic" / "com.system76.CosmicSettings.Shortcuts" / "v1"
CONFIG_TOOL = "cosmic-config"
DEFAULT_MODIFIERS = ("Super",)
DEFAULT_KEY = "f"
FRON_COMMAND = "gtk-launch io.ruryos.Fron"


def shortcuts_dir(home=None):
    root = Path(home) if home else Path.home()
    return root / SHORTCUTS_DIR


def config_tool_available(which=shutil.which):
    return which(CONFIG_TOOL) is not None


def availability(home=None, which=shutil.which):
    """Describe whether a COSMIC global hotkey can be registered right now."""
    reasons = []
    if not config_tool_available(which):
        reasons.append("cosmic-config CLI не найден")
    return {"available": not reasons, "reasons": reasons,
            "config_dir": str(shortcuts_dir(home))}


_Q = chr(34)


def ron_entry(command=FRON_COMMAND, modifiers=DEFAULT_MODIFIERS, key=DEFAULT_KEY):
    """Return a best-effort COSMIC custom-shortcut RON entry spawning command."""
    mods = ", ".join(str(m) for m in modifiers)
    return "(modifiers: [{}], key: {}{}{}): Spawn({}{}{}),".format(mods, _Q, key, _Q, _Q, command, _Q)


def fron_command():
    """Command that opens or raises the single-instance Fron Hub window."""
    return FRON_COMMAND