"""Compose validated RuryOS manifests without evaluating commands from TOML."""
from pathlib import Path
import tomllib

from installer.workstation import workstation as ws


ROOT = Path(__file__).resolve().parents[1]
NAMES = ("workstation", "developer")
COMPONENTS = {
    "workstation": ("R9", 34),
    "terminal": ("R11", 25),
    "devtools": ("R12-1", 18),
}


def load(name, root=ROOT):
    if name not in NAMES:
        raise ValueError("Unknown profile")
    manifest = tomllib.loads((root / "profiles" / f"{name}.toml").read_text(encoding="utf-8"))
    components = manifest.get("components")
    if (manifest.get("schema") != 1 or not isinstance(components, list)
            or not components or components[0] != "workstation"
            or not all(isinstance(c, str) and c in COMPONENTS for c in components)
            or len(set(components)) != len(components)):
        raise ValueError("Invalid components")
    profile = {}
    for component in components:
        prefix, end = COMPONENTS[component]
        keys = {f"{prefix}-{i:03}" for i in range(2, end)}
        path = root / "installer" / component / f"{component}.toml"
        profile.update(ws.read_profile(path, keys))
    return profile
