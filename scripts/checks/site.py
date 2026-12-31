"""Checks that the pages on the site match the tags."""

import re
from collections import defaultdict

from lib.shared import RULES, TIERS
from checks.common import ROOT, report


def check_methodology(all_tags):
    """The minigame table on the methodology page lists the steps that use one."""
    page = (ROOT / "docs/methodology.md").read_text(encoding="utf-8")
    page = page.split('"What each step is worth"')[1].split("\n### ")[0]
    for tier in TIERS[1:]:
        shown = {int(i) for i in re.findall(rf"^ *\| {tier.title()} +\| (\d{{3,5}}) +\|", page, re.M)}
        used = {t.id for t in all_tags["maxed", tier] if t.teleport.split(" ")[0] in RULES["minigames"]}
        for step in sorted(shown ^ used):
            report("methodology", "docs/methodology.md", step, f"the minigame table and the {tier} tags don't agree on step {step}")


def check_swaps(all_tags):
    """Numbered teleports have a matching line in docs/swaps/hotkeys."""
    lines = {p.stem: [l.strip().lower() for l in p.read_text(encoding="utf-8-sig").splitlines()]
             for p in (ROOT / "docs/swaps/hotkeys").glob("*.txt")}
    used = defaultdict(set)
    for tags in all_tags.values():
        for t in tags:
            m = re.match(r"(\w+) ([0-9A-Z])$", t.teleport)
            if m and m[1] in RULES["swaps"]:
                used[m[1]].add(m[2])
    keys = "123456789ABCDEFGHIJKLMNOPQRSTUVWXYZ"
    for teleport, swap in RULES["swaps"].items():
        for key in used[teleport]:
            if keys.index(key) >= len(swap["options"]):
                report("swaps", "tags", f"{teleport} {key}", f"{teleport} only has {len(swap['options'])} options")
        for key, option in zip(keys, swap["options"]):
            wanted = f"{option},{swap['item']}".lower()
            if wanted not in [re.sub(r",\s+", ",", l) for l in lines.get(key, [])]:
                report("swaps", f"docs/swaps/hotkeys/{key}.txt", f"{teleport} {key}", f"no line '{option},{swap['item']}' for {teleport} {key}")


def check_quotes(all_tags):
    """Tags quoted on the site still exist."""
    texts = {t.text for tags in all_tags.values() for t in tags}
    for page in sorted((ROOT / "docs").rglob("*.md")):
        for quote in re.findall(r"`(\+?[A-Z0-9][A-Z0-9 ]+: [^`\n]+)`", page.read_text(encoding="utf-8-sig")):
            if quote not in texts:
                report("quoted-tags", page.relative_to(ROOT).as_posix(), quote, f"`{quote}` isn't a tag any more")
