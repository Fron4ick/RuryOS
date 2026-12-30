"""COSMIC accent color inheritance for Fron Hub (§14.3). Best-effort and GTK-free.

COSMIC exposes the user accent color through cosmic-config; its stable key is
not yet documented, and the config files under ~/.config/cosmic are interim RON.
This module returns the accent hex when it can be found and a safe fallback
otherwise. It never rewrites configuration.
"""

import re
import shutil
from pathlib import Path


FALLBACK = "#61b8ff"
HEX = re.compile(r"#([0-9a-fA-F]{6})\b")


def config_root(home=None):
    root = Path(home) if home else Path.home()
    return root / ".config" / "cosmic"


def accent_color(home=None, which=shutil.which):
    """Return the COSMIC accent color as #rrggbb, or None when unavailable."""
    if which("cosmic-config") is None:
        return None
    root = config_root(home)
    if not root.is_dir():
        return None
    for path in sorted(root.rglob("*.ron")):
        name = path.name.casefold()
        if "appearance" not in name and "accent" not in name:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="ignore")
        except OSError:
            continue
        match = HEX.search(text)
        if match:
            return "#" + match.group(1)
    return None


def resolve(home=None, which=shutil.which):
    """Return the accent color, falling back to the default when unavailable."""
    return accent_color(home, which) or FALLBACK