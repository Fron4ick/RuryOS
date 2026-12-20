#!/usr/bin/python3 -I
"""Expose only the last ALPM transaction. No caller-supplied paths."""
import json
import os
from pathlib import Path
import re
import sys


def last_transaction(path=Path("/var/log/pacman.log")):
    """Read a bounded tail, retaining only package changes from the last ALPM transaction."""
    try:
        with path.open("rb") as stream:
            size = stream.seek(0, 2)
            stream.seek(max(0, size - 2097152))
            lines = stream.read(2097152).decode(errors="replace").splitlines()
    except OSError:
        return None
    result = None
    for line in lines:
        stamp, marker, event = line.partition("] [ALPM] ")
        if not marker:
            continue
        if event == "transaction started":
            result = {"time": stamp[1:17].replace("T", " "), "done": False, "changes": []}
        elif result and not result["done"]:
            if event == "transaction completed":
                result["done"] = True
            else:
                match = re.fullmatch(r"(upgraded|downgraded|installed|removed|reinstalled) ([\w@.+-]+) \(([^()]+)\)", event)
                if match:
                    result["changes"].append(match.groups())
    return result


if __name__ == "__main__":
    if os.getuid() or sys.argv[1:] != ["last"]:
        sys.exit(64)
    print(json.dumps(last_transaction()))
