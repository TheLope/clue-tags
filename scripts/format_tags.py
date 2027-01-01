#!/usr/bin/env python3
"""Tidies the details.json files. Run it after pasting in an export from Clue Details, as those leave out empty lists.

    python scripts/format_tags.py
"""

import json

from lib.shared import ROOT, TIERS
from lib.tag_file import complete, serialise


def main():
    for tier in TIERS:
        path = ROOT / f"tags/{tier}/details.json"
        before = path.read_text(encoding="utf-8")
        after = serialise([complete(tag) for tag in json.loads(before)])
        if after != before:
            path.write_text(after, encoding="utf-8", newline="\n")
            print(f"Tidied {tier}")


if __name__ == "__main__":
    main()
