#!/usr/bin/env python3
"""Writes docs/changelog.md from the git history, with what each change needs updating.

The site build runs this. To try it locally:

    python scripts/changelog.py
"""

import json
import re
import subprocess
import sys
from collections import defaultdict
from pathlib import Path

import generate_unmaxed

ROOT = Path(__file__).resolve().parent.parent
REPOSITORY = "https://github.com/TheLope/clue-tags"
TIERS = ["beginner", "easy", "medium", "hard", "elite", "master", "mimic"]
KINDS = {"details.json": "Clue Details", "bank.txt": "Bank Tags"}
OVERLAY = "variants/unmaxed/"
INTRO = """---
icon: material/clock
---

# Changelog

**Do you need to update?** Find the last time you imported something. If anything newer lists your tier, import that tier again. Once is enough, even if it's listed several times.
"""


def git(*arguments):
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8", "replace")


class Files:
    """Reads files from any commit through one git process, as starting one for each is slow."""

    def __init__(self):
        self.process = subprocess.Popen(["git", "cat-file", "--batch"], cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE)

    def read(self, commit, path):
        self.process.stdin.write(f"{commit}:{path}\n".encode())
        self.process.stdin.flush()
        header = self.process.stdout.readline().split()
        if len(header) != 3 or header[1] != b"blob":
            return None
        content = self.process.stdout.read(int(header[2]))
        self.process.stdout.read(1)
        return content.decode("utf-8", "replace")


def in_game(text):
    """What a tag file does in game, ignoring the order things are listed in."""
    try:
        return {tag["id"]: (tag.get("text"), tag.get("color"), sorted(tag.get("itemIds") or []),
                            sorted(json.dumps(w, sort_keys=True) for w in tag.get("widgetIds") or []))
                for tag in json.loads(text)}
    except (TypeError, ValueError, KeyError):
        return text


def generated_at(files, commit):
    """The unmaxed Clue Details at a commit, or None if it's from before they were generated."""
    return generate_unmaxed.at(commit) if files.read(commit, "scripts/generate_unmaxed.py") else None


def labels(files, commit, parent, paths):
    """Returns the lines that say what to import again."""
    update, optional, keys = defaultdict(set), defaultdict(set), set()
    generated = generated_at(files, commit)
    has_unmaxed = generated is not None or files.read(commit, f"{OVERLAY}tags/easy/details.json") is not None
    for path in paths:
        if swap := re.fullmatch(r"docs/swaps/hotkeys/(\w+)\.txt", path):
            keys.add(swap[1])
        shared = path.removeprefix(OVERLAY)
        tag = re.fullmatch(r"tags/(\w+)/(details\.json|bank\.txt)", shared)
        if not tag or tag[1] not in TIERS:
            continue
        # The generated ones are compared below
        if generated and path != shared and tag[2] == "details.json":
            continue
        # Unmaxed uses the maxed file, unless it has its own
        versions = {"unmaxed"} if path != shared else {"maxed"}
        if path == shared and files.read(commit, OVERLAY + path) is None and not (generated and tag[2] == "details.json"):
            versions.add("unmaxed")
        same = tag[2] == "details.json" and in_game(files.read(parent, path)) == in_game(files.read(commit, path))
        (optional if same else update)[KINDS[tag[2]], tag[1]] |= versions

    if generated and any(path.startswith(("scripts/generator/", "scripts/tag_rules.yml", "tags/", "variants/")) for path in paths):
        # They aren't in the repository, so a change to the maxed Clue Details, the bank tags or the generator can change them
        before = generated_at(files, parent)
        for tier, text in generated.items():
            old = before[tier] if before else files.read(parent, f"{OVERLAY}tags/{tier}/details.json")
            if old is not None and old.replace("\r\n", "\n") != text:
                (optional if in_game(old) == in_game(text) else update)["Clue Details", tier].add("unmaxed")

    def tiers(found, kind):
        groups = defaultdict(list)
        for tier in TIERS:
            if versions := found.get((kind, tier)):
                only = "" if len(versions) == 2 or not has_unmaxed else f"{min(versions)} only: "
                groups[only].append(tier.title())
        return "; ".join(only + ", ".join(names) for only, names in sorted(groups.items()))

    lines = [f"**Update {kind}:** {names}" for kind in KINDS.values() if (names := tiers(update, kind))]
    if keys:
        lines.append(f"**Update Custom Swaps:** {', '.join(sorted(keys))}")
    for kind in KINDS.values():
        if names := tiers({k: v for k, v in optional.items() if k not in update}, kind):
            lines.append(f"**Optional:** {names} {kind}. Nothing changes in game")
    return lines or ["**No update needed**"]


def main():
    files = Files()
    # Older changes kept the tags in other files, so there's nothing reliable to say about them
    start = git("log", "--diff-filter=A", "--format=%H", "--", "tags/easy/details.json").split()[-1]
    labelled = set(git("rev-list", f"{start}..HEAD").split())
    entries = [INTRO]
    for record in git("log", "--format=%x1e%H%x1f%h%x1f%P%x1f%ad%x1f%s", "--date=short", "-m", "--first-parent", "--name-only").split("\x1e")[1:]:
        fields, _, changed = record.partition("\n")
        commit, short, parents, date, subject = fields.split("\x1f")
        lines = [f"**Committed on** {date}"]
        if commit in labelled and parents:
            lines += labels(files, commit, parents.split()[0], changed.split("\n"))
        lines.append(f"[`{short}`]({REPOSITORY}/commit/{commit})")
        entries.append(f"### {subject}\n" + "\n".join(f"> {line}  " for line in lines) + "\n\n---\n")
    (ROOT / "docs/changelog.md").write_text("\n".join(entries), encoding="utf-8", newline="\n")
    print(f"Wrote {len(entries) - 1} changes to docs/changelog.md")


if __name__ == "__main__":
    sys.exit(main())
