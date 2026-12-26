"""§27 primary documentation sources for the Fron Hub offline Wiki."""

import argparse
import json
import re
import sys
from pathlib import Path
import tomllib


HERE = Path(__file__).resolve().parent
SOURCE_IDS = {f"R27-{n:03}" for n in range(1, 19)}


def read_sources(path=HERE / "sources.toml"):
    """Validate the §27 source list."""
    with path.open("rb") as stream:
        data = tomllib.load(stream)
    sources = data.get("sources")
    if data.get("schema") != 1 or not isinstance(sources, dict) or set(sources) != SOURCE_IDS:
        raise ValueError("invalid §27 manifest")
    for rid, row in sources.items():
        if (not isinstance(row, dict) or set(row) != {"url", "topic"}
                or not isinstance(row["url"], str) or not row["url"].startswith("https://")
                or not isinstance(row["topic"], str) or not row["topic"].strip()):
            raise ValueError(f"invalid source {rid}")
    return sources


def by_topic(sources):
    result = {}
    for row in sources.values():
        result.setdefault(row["topic"], []).append(row["url"])
    return {topic: sorted(urls) for topic, urls in sorted(result.items())}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("sources", "check"))
    args = parser.parse_args(argv)
    try:
        sources = read_sources()
        if args.action == "sources":
            print(json.dumps(by_topic(sources), ensure_ascii=False, indent=2))
            return 0
        print(json.dumps({"sources": len(sources), "topics": len(by_topic(sources))}))
        return 0
    except (OSError, ValueError) as exc:
        print(f"Cannot verify wiki sources ({type(exc).__name__})", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
