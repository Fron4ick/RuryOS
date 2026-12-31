"""GTK-free CSS themes for Fron Hub (§14.3 light/dark themes)."""


DARK_CSS = b"""
window, viewport, scrolledwindow {background:#171a1e;color:#e3e7ed;}
label {color:#dae0e8;font-size:14px;}
.side {background:#22262c;border-right:1px solid #44494f;padding:10px 0;}
.page {padding:10px 14px;}
.title {font-size:18px;font-weight:600;}
.muted {color:#a7b2c1;font-size:13px;}
.green {color:#8ac8fa;font-weight:bold;}
.warn {color:#ffc57c;}
.bad {color:#ff9797;}
.card {background:#1d2126; border:1px solid #41464e; padding:9px;}
.page button,.side button,entry {background:#30353d;border:1px solid #4b515a;
 border-radius:2px;box-shadow:none;padding:5px 10px;min-height:20px;}
.side button {background:transparent;border:0;border-left:3px solid transparent;
 border-radius:0;padding:8px 12px;}
.page button:hover,.side button:hover {background:#384658;}
.side button.active {background:#284766;border-left-color:#61b8ff;}
.side button.active label {color:white;}
.section {background:#292e35;border-bottom:1px solid #4b515a;padding:6px 10px;}
.strip {background:#21252a;padding:4px 9px;border-bottom:1px solid #31373e;}
.mono {font-family:monospace;font-size:13px;}
.even {background:#20242a;}
.table label.mono {padding:0 6px;}
.table label.hot {color:#ffd27a;}
.table label.memory {color:#9bcaff;}
.table button {border-radius:0;padding:2px 6px;}
"""


LIGHT_CSS = b"""
window, viewport, scrolledwindow {background:#f4f5f7;color:#1b1f24;}
label {color:#23282e;font-size:14px;}
.side {background:#e7eaee;border-right:1px solid #c9ced5;padding:10px 0;}
.page {padding:10px 14px;}
.title {font-size:18px;font-weight:600;}
.muted {color:#5b6673;font-size:13px;}
.green {color:#1a6fd0;font-weight:bold;}
.warn {color:#b06a00;}
.bad {color:#c0392b;}
.card {background:#ffffff; border:1px solid #cfd4da; padding:9px;}
.page button,.side button,entry {background:#e2e6eb;border:1px solid #b7bdc5;
 border-radius:2px;box-shadow:none;padding:5px 10px;min-height:20px;}
.side button {background:transparent;border:0;border-left:3px solid transparent;
 border-radius:0;padding:8px 12px;}
.page button:hover,.side button:hover {background:#d3d9e1;}
.side button.active {background:#cfe1f5;border-left-color:#1a6fd0;}
.side button.active label {color:#10233a;}
.section {background:#dfe4ea;border-bottom:1px solid #c9ced5;padding:6px 10px;}
.strip {background:#e9edf1;padding:4px 9px;border-bottom:1px solid #d2d7dd;}
.mono {font-family:monospace;font-size:13px;}
.even {background:#eef1f4;}
.table label.mono {padding:0 6px;}
.table label.hot {color:#a06400;}
.table label.memory {color:#1a6fd0;}
.table button {border-radius:0;padding:2px 6px;}
"""


def theme_css(dark):
    """Return the active CSS theme as bytes (§14.3 light/dark themes)."""
    return DARK_CSS if dark else LIGHT_CSS


DARK_ACCENT = "#61b8ff"
LIGHT_ACCENT = "#1a6fd0"


def apply_accent(css, accent):
    """Substitute the accent color in a CSS theme, returning bytes (§14.3)."""
    text = css.decode() if isinstance(css, bytes) else css
    for old in (DARK_ACCENT, LIGHT_ACCENT):
        text = text.replace(old, accent)
    return text.encode() if isinstance(css, bytes) else text