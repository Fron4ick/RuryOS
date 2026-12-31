"""§16 Fron Hub COSMIC integration: validate desktop entry, AppStream and PKGBUILD."""

import argparse
import json
import sys
from pathlib import Path
import xml.etree.ElementTree as ET


HERE = Path(__file__).resolve().parent


def check_desktop_entry():
    text = (HERE / "io.ruryos.Fron.desktop").read_text(encoding="utf-8")
    errors = []
    for token in ("[Desktop Entry]", "Type=Application", "Icon=io.ruryos.Fron",
                  "Categories=System;", "Exec=", "Name=Fron Hub"):
        if token not in text:
            errors.append(f"desktop entry missing {token!r}")
    return errors


def check_metainfo():
    path = HERE / "io.ruryos.Fron.metainfo.xml"
    try:
        root = ET.parse(path).getroot()
    except ET.ParseError as exc:
        return [f"metainfo parse error: {exc}"]
    errors = []
    if root.tag != "component" or root.get("type") != "desktop-application":
        errors.append("metainfo component tag")
    if "io.ruryos.Fron" not in [e.text for e in root.findall("id")]:
        errors.append("metainfo id")
    if not any(e.get("type") == "desktop-id" for e in root.findall("launchable")):
        errors.append("metainfo launchable")
    return errors


def check_pkgbuild():
    text = (HERE / "PKGBUILD").read_text(encoding="utf-8")
    errors = []
    for token in ("pkgname=", "pkgver=", "pkgdesc=", "arch=(", "depends=(", "package()"):
        if token not in text:
            errors.append(f"PKGBUILD missing {token!r}")
    return errors


def check_icon():
    path = HERE / "io.ruryos.Fron.svg"
    if not path.is_file():
        return ["icon missing"]
    if "<svg" not in path.read_text(encoding="utf-8", errors="ignore").lower():
        return ["icon is not an SVG"]
    return []


def check_package_files():
    """Ensure every shipped hub file is installed by PKGBUILD (R22-1-011)."""
    text = (HERE / "PKGBUILD").read_text(encoding="utf-8")
    errors = []
    for name in ("fron.py", "monitor.py", "history.py", "help.py", "welcome.py", "shortcut.py", "catalog.py", "nav.py", "theme.py", "i18n.py", "accent.py", "perf.py", "highlight.py", "fron-snapshots", "fron-upgrade",
                 "io.ruryos.Fron.desktop", "io.ruryos.Fron.svg",
                 "io.ruryos.Fron.metainfo.xml", "io.ruryos.fron.snapshots.policy",
                 "io.ruryos.fron.upgrade.policy", "io.ruryos.fron.power.policy", "fron-power"):
        if name not in text:
            errors.append(f"PKGBUILD does not install {name}")
    for module in ("__init__", "config", "engine", "providers", "rag", "safety", "secrets", "view"):
        if module not in text:
            errors.append(f"PKGBUILD does not install assistant/{module}.py")
    for asset in ("installer/__init__.py", "installer/recovery/update_check.py",
                  "installer/reserve/reserve.py", "installer/reserve/reserve.toml",
                  "installer/wiki/wiki.py", "installer/wiki/sources.toml",
                  "installer/workstation/workstation.toml",
                  "installer/terminal/terminal.toml",
                  "installer/devtools/devtools.toml"):
        if asset not in text:
            errors.append(f"PKGBUILD does not install {asset}")
    if 'cd "$startdir"' not in text:
        errors.append("PKGBUILD package() does not enter $startdir")
    if "libsecret" not in text:
        errors.append("PKGBUILD missing libsecret dependency")
    return errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("check",))
    args = parser.parse_args(argv)
    errors = (check_desktop_entry() + check_metainfo() + check_pkgbuild()
              + check_package_files() + check_icon())
    print(json.dumps({"ok": not errors, "errors": errors}))
    return 0 if not errors else 1


if __name__ == "__main__":
    sys.exit(main())
