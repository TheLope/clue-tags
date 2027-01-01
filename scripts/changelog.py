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

import generate_unmaxed
from lib.shared import ROOT, TIERS, git, read_bank
from lib.tag_file import LISTS

REPOSITORY = "https://github.com/TheLope/clue-tags"
TAGS = (*TIERS, "mimic")
KINDS = {"details.json": "Clue Details", "bank.txt": "Bank Tags"}
OVERLAY = "variants/unmaxed/"
INTRO = """---
icon: material/clock
---

# Changelog

**Do you need to update?** Find the last time you imported something. If anything newer lists your tier, import that tier again. Once is enough, even if it's listed several times.
"""


def git_text(*arguments):
    return git(*arguments).decode("utf-8", "replace")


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
    if text and text.startswith("banktags,"):
        header, slots = read_bank(text)
        return set(header), dict(slots)
    try:
        # An empty list clears old highlights, and a missing one leaves them
        return {tag["id"]: (tag.get("text"), tag.get("color"), *(
                    field in tag and sorted(json.dumps(entry, sort_keys=True) for entry in tag[field]) for field in LISTS))
                for tag in json.loads(text)}
    except (TypeError, ValueError, KeyError):
        return text


def generated_at(files, commit):
    """The unmaxed files at a commit, None if it's from before any were generated, or nothing if that commit can't generate them."""
    return generate_unmaxed.at(commit) or {} if files.read(commit, "scripts/generate_unmaxed.py") else None


def labels(files, commit, parent, paths):
    """Returns the lines that say what to import again."""
    update, optional, keys = defaultdict(set), defaultdict(set), set()
    generated = generated_at(files, commit)
    before = generate_unmaxed.at(parent) if generated else None
    if generated and before is None:
        generated = {}  # With nothing to compare, unmaxed goes by the maxed files that changed
    has_unmaxed = generated is not None or files.read(commit, f"{OVERLAY}tags/easy/details.json") is not None
    for path in paths:
        if swap := re.fullmatch(r"docs/swaps/hotkeys/(\w+)\.txt", path):
            keys.add(swap[1])
        shared = path.removeprefix(OVERLAY)
        tag = re.fullmatch(r"tags/(\w+)/(details\.json|bank\.txt)", shared)
        if not tag or tag[1] not in TAGS:
            continue
        # The generated ones are compared below
        if generated and path != shared:
            continue
        # Unmaxed uses the maxed file, unless it has its own
        versions = {"unmaxed"} if path != shared else {"maxed"}
        has_own = path in generated if generated else files.read(commit, OVERLAY + path) is not None
        if path == shared and not has_own:
            versions.add("unmaxed")
        same = tag[2] == "details.json" and in_game(files.read(parent, path)) == in_game(files.read(commit, path))
        (optional if same else update)[KINDS[tag[2]], tag[1]] |= versions

    if generated:
        # They aren't in the repository, so any change to what they're made from can change them
        for path, text in generated.items():
            tag = re.fullmatch(r"tags/(\w+)/(details\.json|bank\.txt)", path)
            if tag and path in before and before[path].strip() != text.strip():
                (optional if in_game(before[path]) == in_game(text) else update)[KINDS[tag[2]], tag[1]].add("unmaxed")

    def tiers(found, kind):
        groups = defaultdict(list)
        for tier in TAGS:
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
    start = git_text("log", "--diff-filter=A", "--format=%H", "--", "tags/easy/details.json").split()[-1]
    labelled = set(git_text("rev-list", f"{start}..HEAD").split())
    # The commits since the unmaxed files have been generated
    if added := git_text("log", "--diff-filter=A", "--format=%H", "--", "scripts/generate_unmaxed.py").split():
        generate_unmaxed.prepare(git_text("rev-list", "--first-parent", f"{added[-1]}^..HEAD").split())
    entries = [INTRO]
    for record in git_text("log", "--format=%x1e%H%x1f%h%x1f%P%x1f%ad%x1f%s", "--date=short", "-m", "--first-parent", "--name-only").split("\x1e")[1:]:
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
