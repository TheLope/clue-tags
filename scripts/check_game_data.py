#!/usr/bin/env python3
"""Compares the tags with RuneLite and the Clue Details plugin.

Game updates can add clue steps, or move the spell and menu buttons that the
tags highlight. This runs once a month, or from anywhere with:

    python scripts/check_game_data.py

Exits with 1 if anything needs fixing. Needs PyYAML and an internet connection.
"""

import json
import re
import sys
import time
import urllib.error
import urllib.request
from collections import defaultdict

import yaml

import generate_unmaxed

from check_tags import EMOTE_TAB, MUSIC_TAB, RULES, SPADE, TIERS, VARIANTS, load_bank, load_tags, read

RUNELITE = "https://raw.githubusercontent.com/runelite/runelite/master"
GAMEVAL = f"{RUNELITE}/runelite-api/src/main/java/net/runelite/api/gameval"
EMOTE_CLUES = f"{RUNELITE}/runelite-client/src/main/java/net/runelite/client/plugins/cluescrolls/clues/EmoteClue.java"
PLUGIN = "https://raw.githubusercontent.com/runelite/plugin-hub/master/plugins/clue-details"
CLUES = "https://raw.githubusercontent.com/{repository}/{commit}/src/main/java/com/cluedetails/Clues.java"

# Emotes whose name in a tag isn't in the clue's text
EMOTE_WORDS = {"Bang": "headbang", "Rasp": "raspberr", "Swing": "bullroarer|swing"}

problems = []


def report(where, message):
    problems.append(f"  {where}: {message}")


def download(url):
    request = urllib.request.Request(url, headers={"User-Agent": "clue-tags-check/1.0"})
    # GitHub is sometimes too busy for a moment, so try again before giving up
    for wait in (5, 15, 30, None):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                return response.read().decode("utf-8")
        except urllib.error.URLError as error:
            busy = not isinstance(error, urllib.error.HTTPError) or error.code == 429 or error.code >= 500
            if wait is None or not busy:
                raise
            print(f"{url}: {error}. Trying again in {wait} seconds.")
            time.sleep(wait)


def java_constants(source):
    """Returns {name: value} for the ints in a RuneLite file. Nested ones are Class.NAME."""
    constants, group = {}, ""
    for line in source.splitlines():
        if nested := re.search(r"static final class (\w+)", line):
            group = nested[1] + "."
        elif constant := re.search(r"static final int (\w+) = (\w+);", line):
            constants[group + constant[1]] = int(constant[2].replace("_", ""), 0)
    return constants


def simplify(name):
    return re.sub(r"[^a-z0-9]", "", name.lower())


def expect(what, count, least):
    """A check that finds nothing to compare isn't working."""
    if count < least:
        report(what, f"only found {count}, so the source file may have changed")


def check_steps(all_tags):
    """Every step in the released version of the plugin has a tag, and nothing else does."""
    release = dict(line.split("=", 1) for line in download(PLUGIN).splitlines() if "=" in line)
    repository = re.search(r"github\.com/(.+?)(?:\.git)?$", release["repository"])[1]
    source = download(CLUES.format(repository=repository, commit=release["commit"]))
    found = re.findall(r'new Clues\((?:(\d+), )?"((?:[^"\\]|\\.)*)", \w+\.(\w+)', source)
    expect("Clue Details steps", len(found), 1000)

    # The first clue, key and challenge of each tier has no number in RuneLite's old names
    first = {"CLUE_SCROLL_EASY": 2677, "CLUE_SCROLL_MEDIUM": 2801, "CLUE_SCROLL_HARD": 2722, "CLUE_SCROLL_ELITE": 12073,
             "KEY_MEDIUM": 2832, "CHALLENGE_SCROLL_MEDIUM": 2842, "CHALLENGE_SCROLL_HARD": 7269}
    steps = {}
    for step, description, item in found:
        number = step or first.get(item) or next(iter(re.findall(r"_(\d+)$", item)), None)
        if number:
            steps[int(number)] = description
        else:
            report("Clue Details", f"can't tell which step {item} is")

    tagged = {t.id: (tier, t.text) for (variant, tier), tags in all_tags.items() if variant == "maxed" for t in tags}
    for step in sorted(set(steps) - set(tagged)):
        report(f"step {step}", "is in Clue Details, but has no tag")
    for step in sorted(set(tagged) - set(steps)):
        report(f"step {step}", f"'{tagged[step][1]}' isn't in Clue Details")

    # Every dig highlights the spade, and nothing else does
    for (variant, tier), tags in all_tags.items():
        for t in tags:
            digs = steps.get(t.id, "").endswith(": Dig") or t.id in RULES["also_digs"]
            if t.text.startswith("Unobtainable"):
                continue
            if digs and SPADE not in t.items:
                report(f"{variant} {tier}, {t.id}", f"'{t.text}' is a dig, but doesn't highlight the spade")
            elif SPADE in t.items and not digs:
                report(f"{variant} {tier}, {t.id}", f"'{t.text}' highlights the spade, but Clue Details calls it '{steps.get(t.id)}'")
            # The emotes and music tabs are only for emote and song steps
            for tab, name, word in ((EMOTE_TAB, "emotes", ": Emote"), (MUSIC_TAB, "music", "Song: ")):
                if (tab in t.components) != (word in steps.get(t.id, "")):
                    report(f"{variant} {tier}, {t.id}", f"'{t.text}' {'highlights' if tab in t.components else 'should highlight'} the {name} tab, but Clue Details calls it '{steps.get(t.id)}'")
    return len(steps)


def check_buttons(all_tags):
    """RuneLite still has the same number for every spell and menu button."""
    interfaces = java_constants(download(f"{GAMEVAL}/InterfaceID.java"))
    for component, name in RULES["buttons"].items():
        if interfaces.get(name) != component:
            report(name, f"was {component}, and is now {interfaces.get(name, 'missing')}")
    highlighted = {component for tags in all_tags.values() for t in tags for component in t.components}
    for component in sorted(highlighted - set(RULES["buttons"])):
        report(f"button {component}", "is highlighted, but isn't in the buttons list in tag_rules.yml")
    return len(RULES["buttons"])


def check_items(all_tags, items):
    """Every item in a clue or bank tag exists."""
    known = set(items.values())
    used = {i for tags in all_tags.values() for t in tags for i in t.items}
    for variant in VARIANTS:
        for tier in (*TIERS, "mimic"):
            used |= set(load_bank(variant, tier).values())
    for item in sorted(used - known):
        report(f"item {item}", "is in a clue or bank tag, but isn't in RuneLite")
    return len(used)


def check_emotes(all_tags, items):
    """The last word of an emote tag is an emote from the clue's text."""
    clues = {items.get(name): text for name, text in re.findall(r'new EmoteClue\(ItemID\.(\w+), "([^"]+)"', download(EMOTE_CLUES))}
    checked = 0
    for (variant, tier), tags in all_tags.items():
        if tier not in ("easy", "hard", "elite"):
            continue
        for t in tags:
            if t.id in clues:
                checked += variant == "maxed"
                emote = t.text.split()[-1].lstrip("-")
                if not re.search(EMOTE_WORDS.get(emote, emote), clues[t.id], re.I):
                    report(f"{variant} {tier}, {t.id}", f"'{t.text}' doesn't match '{clues[t.id]}'")
    expect("emote steps", checked, 60)
    return checked


def check_setups(source):
    """Everything on a setup page is in its bank tag."""
    by_name = defaultdict(set)
    for name, item in re.findall(r"/\*\*\s*\* (.*?)\s*\*/\s*public static final int \w+ = (\d+);", source, re.S):
        by_name[simplify(name)].add(int(item))
        by_name[simplify(re.sub(r"\(.*?\)", "", name))].add(int(item))
    checked = 0
    for variant in VARIANTS:
        for tier in (*TIERS, "mimic"):
            setup = yaml.safe_load(read(variant, f"docs/bank/data/{tier}.yml"))[tier]
            banked = set(load_bank(variant, tier).values())
            for name in [*setup["equipment"].values(), *(i for row in setup["inventory"] for i in row)]:
                if not name or name == "Mimic":  # The casket
                    continue
                checked += 1
                # Blood rune/1025 is an amount, and any number of charges will do
                name = name.split("/")[0]
                if not (by_name[simplify(name)] | by_name[simplify(re.sub(r"\(.*?\)", "", name))]) & banked:
                    report(f"{variant} {tier} setup", f"{name} isn't in the bank tag")
    return checked


def main():
    generate_unmaxed.generate()
    all_tags = {(v, t): load_tags(v, t) for v in VARIANTS for t in TIERS}
    item_source = download(f"{GAMEVAL}/ItemID.java")
    items = java_constants(item_source)
    counts = {
        "steps": check_steps(all_tags),
        "buttons": check_buttons(all_tags),
        "items": check_items(all_tags, items),
        "emotes": check_emotes(all_tags, items),
        "setup items": check_setups(item_source),
    }
    print("Checked " + ", ".join(f"{count} {what}" for what, count in counts.items()) + ".")
    if problems:
        print(f"\n{len(problems)} problems:")
        print("\n".join(problems))
        return 1
    print("Everything matches.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
