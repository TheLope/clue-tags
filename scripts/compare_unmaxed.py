#!/usr/bin/env python3
"""Lists what's different in unmaxed from a commit, as its files aren't in the repository. The check-tags summary shows this.

    python scripts/compare_unmaxed.py <commit>
"""

import difflib
import json
import sys
from pathlib import Path

import generate_unmaxed
from lib.shared import ROOT, RULES, read_bank
from lib.tag_file import complete


def tags_by_step(files):
    """Every tag by its tier and step. Older commits leave out empty lists, which highlights the same."""
    return {(path.split("/")[1], tag["id"]): complete(tag) for path, text in files.items() if path.endswith("details.json") for tag in json.loads(text)}


def compare_tags(before, after):
    """A row for each tag that's different."""
    old_tags, new_tags = tags_by_step(before), tags_by_step(after)
    for tier, step in sorted(old_tags.keys() | new_tags.keys(), key=lambda place: place[1]):
        old, new = (tags.get((tier, step)) for tags in (old_tags, new_tags))
        if old == new:
            continue
        texts = [f"`{tag['text']}`" if tag else "" for tag in (old, new)]
        changed = {field for field in ("itemIds", "widgetIds", "color") if old and new and old.get(field) != new.get(field)}
        other = [name for name, fields in (("Highlights", {"itemIds", "widgetIds"}), ("Colour", {"color"})) if changed & fields]
        yield f"| {tier.title()} | {step} | {' | '.join(texts)} | {', '.join(other)} |"


def compare_banks(before, after):
    """A row for each bank tag slot that's different."""
    names = {item: name for name, item in RULES["setup_items"].items()}
    for path in sorted(path for path in before.keys() & after.keys() if path.endswith("bank.txt")):
        old, new = (dict(read_bank(files[path])[1]) for files in (before, after))
        for slot in sorted(old.keys() | new.keys()):
            if old.get(slot) != new.get(slot):
                items = [names.get(abs(slots[slot]), slots[slot]) if slot in slots else "" for slots in (old, new)]
                yield f"| {path.split('/')[1].title()} | {slot} | {items[0]} | {items[1]} |"


def compare_setups(before, after):
    """A row for each line of a setup page that's different."""
    for path in sorted(path for path in before.keys() & after.keys() if path.endswith(".yml")):
        for change in difflib.ndiff(before[path].splitlines(), after[path].splitlines()):
            if change[0] in "+-":
                yield f"| {Path(path).stem.title()} | {'Before' if change[0] == '-' else 'After'} | {change[2:].strip().removeprefix('- ')} |"


def changes(commit):
    """Tables of what's different in unmaxed from a commit."""
    before, after = generate_unmaxed.at(commit), generate_unmaxed.read_files(ROOT)
    parts = ["## Unmaxed", "These files are generated, so they aren't in the diff."]
    if before is None:
        return "\n\n".join([*parts, "The commit before can't generate them, so there's nothing to compare with."])
    for title, columns, compare in (("Clue Details", ("Tier", "ID", "Before", "After", "Also changed"), compare_tags),
                                    ("Bank tags", ("Tier", "Slot", "Before", "After"), compare_banks),
                                    ("Setups", ("Tier", "Version", "Row"), compare_setups)):
        rows = list(compare(before, after))
        table = "\n".join([f"| {' | '.join(columns)} |", "| --- " * len(columns) + "|", *rows])
        parts.append(f"**{title}**\n\n{table}" if rows else f"**{title}:** nothing changes.")
    return "\n\n".join(parts)


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    generate_unmaxed.generate()
    print(changes(sys.argv[1]))
