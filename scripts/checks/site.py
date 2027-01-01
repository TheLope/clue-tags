"""Checks that the pages on the site match the tags."""

import re
from collections import defaultdict

from lib.item_data import missing_items
from lib.shared import RULES, TIERS
from checks.common import ROOT, load_inventory, load_setup, report

# An address on the OSRS Wiki, or on the site its item database is on
WIKI_ADDRESS = re.compile(r"(?:https?:)?//(?:[\w-]+\.)*(?:runescape\.wiki|weirdgloop\.org)[^\s\"'`<>)]*", re.I)
# A page on the wiki, which is fine to link to. These special pages give a file instead
WIKI_PAGE = re.compile(r"(?:https?:)?//oldschool\.runescape\.wiki/w/(?!Special:(?:Filepath|Redirect))(?!.*[?&]action=)", re.I)
WIKI_HOME = re.compile(r"https://oldschool\.runescape\.wiki/?$", re.I)
# What comes before an address that the browser loads, instead of one that's clicked
LOADS = re.compile(r"(?:!\[[^\]]*\]\(|\bsrc\s*=|\burl\(|\bimport\b\s*\(?|\bfetch\()\s*[\"'`]?$", re.I)
# A whole tag, quoted on a page
QUOTED_TAG = re.compile(r"`(\+?[A-Z0-9][A-Z0-9 ]+: [^`\n]+)`")


def check_methodology(all_tags):
    """The minigame table on the methodology page lists the steps that use one."""
    page = (ROOT / "docs/methodology.md").read_text(encoding="utf-8")
    page = page.split('"What each step is worth"')[1].split("\n### ")[0]
    for tier in TIERS[1:]:
        shown = {int(i) for i in re.findall(rf"^ *\| {tier.title()} +\| (\d{{3,5}}) +\|", page, re.M)}
        used = {t.id for t in all_tags["maxed", tier] if t.teleport.split(" ")[0] in RULES["minigames"]}
        for step in sorted(shown ^ used):
            report("methodology", "docs/methodology.md", step, f"the minigame table and the {tier} tags don't agree on step {step}")


def check_item_data():
    """Every item on the bank tag pages has a saved name and icon, so building the site doesn't have to download any."""
    for missing in missing_items():
        report("item-data", "docs/bank/data", "items", f"{missing}. Run python scripts/update_item_data.py, and commit what it changes")


def check_wiki_files():
    """Nothing on the site loads from the OSRS Wiki, only links go there. Its files have to be saved in the repository instead."""
    files = [ROOT / "main.py", ROOT / "mkdocs.yml"]
    for folder in ("docs", "overrides"):
        files += [p for p in (ROOT / folder).rglob("*") if p.suffix in (".md", ".html", ".js", ".css", ".yml", ".svg")]
    for path in files:
        for number, line in enumerate(path.read_text(encoding="utf-8-sig").splitlines(), 1):
            for address in WIKI_ADDRESS.finditer(line):
                is_link = WIKI_PAGE.match(address[0]) or path.suffix == ".md" and WIKI_HOME.match(address[0])
                if not is_link or LOADS.search(line[:address.start()]):
                    report("wiki-files", path.relative_to(ROOT).as_posix(), f"line {number}",
                           f"{address[0]} loads from the OSRS Wiki. Save the file in docs/images or docs/fonts, and use that")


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


def page_text(page, variant):
    """What a page says in one version. Pages can have {% if variant == "unmaxed" %}, with or without an {% else %}."""
    text = re.sub(r"\s*{%-", "{%", page.read_text(encoding="utf-8-sig"))
    only = r'{% if variant == "(\w+)" %}(.*?)(?:{% else %}(.*?))?{% endif %}'
    return re.sub(only, lambda m: m[2] if m[1] == variant else m[3] or "", text, flags=re.S)


def check_notes(all_tags):
    """The notes on a bank page fit that version: it has the tags they quote, and carries the items they say to drop."""
    for (variant, tier), tags in all_tags.items():
        where = f"docs/bank/{tier}.md in {variant}"
        text = page_text(ROOT / f"docs/bank/{tier}.md", variant)
        texts = {t.text for t in tags}
        for quote in QUOTED_TAG.findall(text):
            if quote not in texts:
                report("notes", where, quote, f"`{quote}` isn't one of its tags")
        setup = load_setup(variant, tier)
        carried = " / ".join(name for name in [*load_inventory(variant, tier), *setup["equipment"].values()] if name).lower()
        drops = re.search(r"^- To reduce inventory space.*\n((?:    - .*\n?)+)", text, re.M)
        for line in drops[1].splitlines() if drops else []:
            for name in re.findall(r"\*\*(.+?)\*\*", line.partition(":")[0]):
                if name.lower().removesuffix("s") not in carried:
                    report("notes", where, name, f"says to drop the {name}, which isn't in the setup")


def check_quotes(all_tags):
    """Tags quoted on the site still exist."""
    texts = {t.text for tags in all_tags.values() for t in tags}
    for page in sorted((ROOT / "docs").rglob("*.md")):
        for quote in QUOTED_TAG.findall(page.read_text(encoding="utf-8-sig")):
            if quote not in texts:
                report("quoted-tags", page.relative_to(ROOT).as_posix(), quote, f"`{quote}` isn't a tag any more")
