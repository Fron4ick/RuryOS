"""GTK-free shell code highlighting for Fron Hub code blocks (§14.3)."""

import html


COLORS = {
    "cmd": "#8be9fd",
    "flag": "#ffb86c",
    "string": "#50fa7b",
    "comment": "#6272a4",
}


def _span(text, color):
    return '<span foreground="' + color + '">' + html.escape(text) + "</span>"


def highlight(command):
    """Return Pango markup highlighting one shell command line.

    The first word is the command, ``-x``/``--word`` are flags, quoted
    substrings are strings, and ``# ...`` is a comment. Everything else is
    emitted as escaped plain text. The result is safe for Gtk.Label markup.
    """
    text = str(command)
    out = []
    i, n = 0, len(text)
    first_word = True
    while i < n:
        ch = text[i]
        if ch == "#":
            out.append(_span(text[i:], COLORS["comment"]))
            break
        if ch in "'\"":
            j = i + 1
            while j < n and text[j] != ch:
                j += 1
            out.append(_span(text[i:j + 1], COLORS["string"]))
            i = j + 1
            first_word = False
            continue
        if ch == "-" and i + 1 < n and (text[i + 1] == "-" or text[i + 1].isalpha()):
            j = i
            while j < n and not text[j].isspace() and text[j] not in "'\"#":
                j += 1
            out.append(_span(text[i:j], COLORS["flag"]))
            i = j
            first_word = False
            continue
        if ch.isspace():
            out.append(ch)
            i += 1
            continue
        j = i
        while j < n and not text[j].isspace() and text[j] not in "'\"#":
            j += 1
        word = text[i:j]
        if first_word:
            out.append(_span(word, COLORS["cmd"]))
            first_word = False
        else:
            out.append(html.escape(word))
        i = j
    return "".join(out)