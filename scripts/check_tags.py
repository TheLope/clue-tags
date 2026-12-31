#!/usr/bin/env python3
"""Checks every tag, bank tag, setup and hotkey swap for mistakes.

Run from anywhere:

    python scripts/check_tags.py

Exits with 1 if anything needs fixing. The lookup tables and the allowed
exceptions are in tag_rules.yml, next to this file. Needs PyYAML.
"""

import json
import re
import sys
from collections import Counter, defaultdict
from itertools import zip_longest
from pathlib import Path

import yaml

import shared
import generate_unmaxed
from shared import RULES, TIERS

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else shared.ROOT
RULES["exceptions"] = RULES["exceptions"] or {}  # The list can be empty

VARIANTS = ("maxed", "unmaxed")

# RuneLite component ids are (interface id << 16) | child id
SPELLBOOK, JEWELLERY_BOX, SCROLL_BOOK = 218, 590, 597
MAGIC_TAB, EQUIPMENT_TAB, EMOTE_TAB, MUSIC_TAB, SPELLBOOK_SWAP, SWAP_MENU = (
    RULES["widgets"][name] for name in ("magic_tab", "equipment_tab", "emote_tab", "music_tab", "spellbook_swap", "swap_menu"))

SPADE, STRANGE_DEVICE, SCROLL_BOOK_ITEM, KANDARIN_HEADGEAR, WEBWEAVER_BOW, WILDERNESS_SWORD = (
    RULES["items"][name] for name in ("spade", "strange_device", "scroll_book", "kandarin_headgear", "webweaver_bow", "wilderness_sword"))
MAX_CAPE, WORN_MAX_CAPE, CONSTRUCTION_CAPE, DIARY_CAPE = (RULES["items"][name] for name in ("max_cape", "worn_max_cape", "construction_cape", "diary_cape"))
CAPES = {"maxed": {MAX_CAPE}, "unmaxed": {CONSTRUCTION_CAPE, DIARY_CAPE}}
# You can leave the Wilderness with the cape you came with
HUNTER_CAPE = RULES["items"]["hunter_cape"]
# Unmaxed wears this for 625, where maxed wears the Max cape
GRACEFUL_CAPE = RULES["items"]["graceful_cape"]

problems = []
used_exceptions = set()


def report(rule, where, step, message):
    """Records a problem, unless tag_rules.yml allows it."""
    allowed = RULES["exceptions"].get(rule) or {}
    if step in allowed:
        used_exceptions.add((rule, step))
    else:
        problems.append((rule, where, step, message))


def changes(variant, table):
    """What a version changes from maxed. Maxed is the baseline, so it changes nothing."""
    return RULES["versions_change"].get(variant, {}).get(table) or {}


# A whole tag, quoted on a page
QUOTED_TAG = re.compile(r"`(\+?[A-Z0-9][A-Z0-9 ]+: [^`\n]+)`")


def path_for(variant, relative):
    """The unmaxed site only holds the files that differ from maxed. They're generated first."""
    if variant != "maxed":
        overlay = ROOT / "variants" / variant / relative
        if overlay.exists():
            return overlay
    return ROOT / relative


def read(variant, relative):
    return path_for(variant, relative).read_text(encoding="utf-8")


class Tag:
    def __init__(self, data):
        self.data = data
        self.id = data["id"]
        self.text = data["text"]
        self.items = data.get("itemIds") or []
        self.widgets = [(w["componentId"], w.get("childIndex")) for w in data.get("widgetIds") or []]
        self.components = {component for component, _ in self.widgets}
        self.banks_first = self.text.startswith("+")
        self.degear = ": -" in self.text
        # Entrana doesn't allow weapons and naked emotes don't allow anything, but they aren't in the Wilderness
        self.suicide = self.degear and not re.search("entrana|naked", self.text.lower())
        teleport, _, self.directions = self.text.partition(":")
        self.teleport = teleport.lstrip("+").strip()

    def interface(self, interface_id):
        return [w for w in self.widgets if w[0] >> 16 == interface_id]


def load_tags(variant, tier):
    return [Tag(d) for d in json.loads(read(variant, f"tags/{tier}/details.json"))]


def load_bank(variant, tier):
    """Returns the bank tag as {slot: item id}."""
    text = read(variant, f"tags/{tier}/bank.txt")
    where = f"{variant} {tier} bank tag"
    if not text.startswith(f"banktags,1,{tier},{RULES['clue_icons'][tier]}"):
        report("bank-tag-format", where, tier, f"should start with banktags,1,{tier},{RULES['clue_icons'][tier]}")
    try:
        _, slots = shared.read_bank(text)
    except ValueError:
        report("bank-tag-format", where, tier, "a slot has no item, or something isn't a number")
        return {}
    for slot, count in Counter(slot for slot, _ in slots).items():
        if count > 1:
            report("bank-tag-format", where, slot, f"slot {slot} is used {count} times")
    return {slot: abs(item) for slot, item in slots}


def load_setup(variant, tier):
    """What a setup page shows."""
    return yaml.safe_load(read(variant, f"docs/bank/data/{tier}.yml"))[tier]


def load_inventory(variant, tier):
    """The name in each inventory slot of a setup page, or nothing if it's empty. Blood rune/1025 is an amount."""
    return [(name or "").split("/")[0] for row in load_setup(variant, tier)["inventory"] for name in row]


def check_format(where, tags):
    for step, count in Counter(t.id for t in tags).items():
        if count > 1:
            report("format", where, step, f"listed {count} times")
    # ID order puts each answer and key step right after its clue. Elite's Sherlock
    # steps have their own low IDs, so they go last.
    for before, after in zip(tags, tags[1:]):
        if (before.id < 1000 and "elite" in where, before.id) >= (after.id < 1000 and "elite" in where, after.id):
            report("order", where, after.id, f"'{after.text}' should be in ID order, not after {before.id}")
    for t in tags:
        if t.text != t.text.strip() or "  " in t.text or " :" in t.text:
            report("format", where, t.id, f"extra spaces in '{t.text}'")
        if not t.data.get("color"):
            report("format", where, t.id, f"'{t.text}' has no colour")
        if len(set(t.items)) < len(t.items):
            report("format", where, t.id, f"'{t.text}' lists an item twice")
        if len(set(t.widgets)) < len(t.widgets):
            report("format", where, t.id, f"'{t.text}' lists a highlight twice")
        if t.suicide != (t.data.get("color") == RULES["wilderness_colour"]):
            report("wilderness-colour", where, t.id, f"'{t.text}': only steps where you degear for the Wilderness should be red")


FIELDS = ["id", "text", "color", "itemIds", "widgetIds"]


def check_file_format(variant, tier, tags):
    """Every file is laid out the way Clue Details exports it, so changes are easy to compare."""
    where = f"{variant} {tier}"
    text = read(variant, f"tags/{tier}/details.json")
    expected = json.dumps([t.data for t in tags], indent=4)
    for character in "'<>&=":
        expected = expected.replace(character, f"\\u{ord(character):04x}")
    for number, (line, wanted) in enumerate(zip_longest(text.splitlines(), expected.splitlines()), 1):
        if line != wanted:
            report("style-file", where, f"line {number}", f"should be {wanted!r}, not {line!r}")
            break
    if not text.endswith("\n"):
        report("style-file", where, "end", "the file should end with a new line")


def item_stage(t, item, teleport_items):
    """When an item is used: starting the step, teleporting, doing the step, then the suicide kit."""
    if item in RULES["start_items"]:
        return (0, 0)
    if item in teleport_items or item == SCROLL_BOOK_ITEM:
        return (1, 0)
    if t.suicide and item != SPADE:
        for place, group in enumerate(RULES["suicide_kit"]):
            if item in group:
                return (4, place)
    return (3, 0) if item == SPADE else (2, 0)


def check_style(where, tags):
    # The items that every tag with the same teleport highlights are the teleport itself
    families = defaultdict(list)
    for t in tags:
        families[re.sub(r" [0-9A-Z]$", "", t.teleport)].append(set(t.items))
    for t in tags:
        if list(t.data) != [f for f in FIELDS if f in t.data]:
            report("style-fields", where, t.id, f"'{t.text}' should list its fields in the order {', '.join(FIELDS)}")
        for field in ("itemIds", "widgetIds"):
            if field in t.data and not t.data[field]:
                report("style-fields", where, t.id, f"'{t.text}' has an empty {field}, so remove it")

        same_teleport = families[re.sub(r" [0-9A-Z]$", "", t.teleport)]
        kit = {item for group in RULES["suicide_kit"] for item in group}
        teleport_items = set.intersection(*same_teleport) - {SPADE} if len(same_teleport) > 1 else set()
        if t.suicide:
            teleport_items -= kit
            teleport_items |= set(RULES["cape_teleports"].get(t.teleport.split()[0], []))
        ordered = sorted(t.items, key=lambda item: item_stage(t, item, teleport_items))
        if ordered != t.items:
            report("style-items", where, t.id, f"'{t.text}' should list its items in the order you use them: {ordered}")

        stages = [RULES["widget_order"].get(component, 3) for component, _ in t.widgets]
        if stages != sorted(stages):
            ordered = [w[0] for w in sorted(t.widgets, key=lambda w: RULES["widget_order"].get(w[0], 3))]
            report("style-widgets", where, t.id, f"'{t.text}' should list its highlights in the order you click them: {ordered}")
        for widget in t.data.get("widgetIds") or []:
            if list(widget) not in (["componentId"], ["componentId", "childIndex"]):
                report("style-widgets", where, t.id, f"'{t.text}' should list componentId, then childIndex")


def check_highlights(where, variant, tags):
    spells, scrolls = RULES["spells"], RULES["scrolls"]
    for t in tags:
        name = t.teleport
        swap = re.match(r"([123]) (.+)$", name)
        spell = swap[2] if swap else name

        # Spells highlight the magic tab and the right spell
        wanted = spells.get(spell.split(" ")[0] if spell.startswith("BOAT ") else spell)
        highlighted = {c for c, _ in t.interface(SPELLBOOK)} - {SPELLBOOK_SWAP}
        if highlighted and wanted and highlighted != {wanted}:
            report("spell", where, t.id, f"'{t.text}' highlights {sorted(highlighted)}, but {spell} is {wanted}")
        if highlighted and not wanted and not name.startswith("Unobtainable"):
            report("spell", where, t.id, f"'{t.text}' highlights a spell that isn't in tag_rules.yml")
        if highlighted and MAGIC_TAB not in t.components:
            report("spell", where, t.id, f"'{t.text}' doesn't highlight the magic tab")
        if wanted and not swap and not highlighted and not set(t.items) & set(RULES["spell_items"]):
            report("spell", where, t.id, f"'{t.text}' doesn't highlight its spell, or an item that does the same")
        if wanted and highlighted == {wanted}:
            book = spellbook(wanted)
            expected = int(swap[1]) if swap else RULES["spellbook"].get(where.split()[1], book)
            if book and book != expected:
                report("spellbook", where, t.id, f"'{t.text}' uses spellbook {book}, not {expected}")
        if swap:
            if not highlighted:
                report("spell", where, t.id, f"'{t.text}' doesn't highlight its spell")
            if SPELLBOOK_SWAP not in t.components or (SWAP_MENU, int(swap[1])) not in t.widgets:
                report("spellbook-swap", where, t.id, f"'{t.text}' should highlight Spellbook Swap and option {swap[1]}")

        # A tablet only skips the swap for free if the step banks anyway
        # Master cryptic steps show what to carry for a saved triple step
        triple = "master" in where and any(t.id in step_range(key) for key in RULES["optional_steps"]["master"])
        if swap and "+" not in t.text and not triple and set(t.items) & set(RULES["swap_tablets"]):
            report("tablet", where, t.id, f"'{t.text}' suggests a tablet, but doesn't bank")

        # The house jewellery box: BOX 1-9, then A onwards
        boxes = t.interface(JEWELLERY_BOX)
        if name.startswith("BOX "):
            if boxes != [box_widget(name.split()[1])]:
                report("jewellery-box", where, t.id, f"'{t.text}' should highlight {box_widget(name.split()[1])}, not {boxes}")
        elif boxes:
            report("jewellery-box", where, t.id, f"'{t.text}' highlights the jewellery box, but isn't a BOX tag")

        # Scrolls highlight the book, the loose scroll and the row in the book.
        # The book stays behind on suicide steps, so those only use the scroll.
        rows = {c for c, _ in t.interface(SCROLL_BOOK)}
        scroll = scrolls.get("REV" if name.startswith("REV") else name)
        if scroll and t.suicide:
            if scroll["item"] not in t.items:
                report("scroll", where, t.id, f"'{t.text}' doesn't highlight item {scroll['item']}")
            if rows or SCROLL_BOOK_ITEM in t.items:
                report("scroll", where, t.id, f"'{t.text}' shouldn't highlight the Master scroll book, as it's a suicide step")
        elif scroll:
            if rows != {scroll["row"]}:
                report("scroll", where, t.id, f"'{t.text}' should highlight row {scroll['row']} in the Master scroll book")
            for item in (SCROLL_BOOK_ITEM, scroll["item"]):
                if item not in t.items:
                    report("scroll", where, t.id, f"'{t.text}' doesn't highlight item {item}")
        elif rows or SCROLL_BOOK_ITEM in t.items:
            report("scroll", where, t.id, f"'{t.text}' highlights the Master scroll book, but its scroll isn't in tag_rules.yml")

        emote = re.search(rf"\b(stash|{'|'.join(RULES['emotes'])})\b", t.directions) or t.id in RULES["emote_steps"]
        if emote and EMOTE_TAB not in t.components:
            report("emote-tab", where, t.id, f"'{t.text}' doesn't highlight the emotes tab")
        if EMOTE_TAB in t.components and not emote:
            report("emote-tab", where, t.id, f"'{t.text}' highlights the emotes tab, but doesn't name an emote. If that's right, add it to emote_steps")
        if bool(re.search(r"\bsong\b", t.directions)) != (MUSIC_TAB in t.components):
            report("music-tab", where, t.id, f"'{t.text}' should say song and highlight the music tab, or neither")

        # Quetzals and gliders highlight the place on their map
        for vehicle, places in RULES["maps"].items():
            place = name.removeprefix(f"{vehicle} ")
            wanted = [tuple(places[place])] if name != place and place in places else []
            on_map = [w for w in t.widgets if w in {tuple(p) for p in places.values()}]
            if on_map != wanted or (name != place and not wanted):
                report("map", where, t.id, f"'{t.text}' should highlight {wanted or 'a place from maps in tag_rules.yml'}, not {on_map}")
        # Every dig ends with the word. check_game_data.py finds digs that have neither it nor the spade
        says_dig = re.search(r"\bdig$", t.directions)
        digs = says_dig or SPADE in t.items
        if re.search(r"\bdig\b", t.directions) and not says_dig:
            report("dig", where, t.id, f"'{t.text}' should end with dig, as it's the word that matters least if it's covered")
        if says_dig and SPADE not in t.items:
            report("spade", where, t.id, f"'{t.text}' is a dig, but doesn't highlight the spade")
        if SPADE in t.items and not says_dig and not name.startswith("Unobtainable"):
            report("dig", where, t.id, f"'{t.text}' highlights the spade, but doesn't say dig")
        first, last = RULES["sherlock"]["tasks"]
        if first <= t.id <= last and not t.degear and KANDARIN_HEADGEAR not in t.items:
            report("sherlock", where, t.id, f"'{t.text}' is a Sherlock task, but doesn't highlight the Kandarin headgear to go back to him")
        if t.teleport == "ROR" and WILDERNESS_SWORD not in t.items:
            report("web", where, t.id, f"'{t.text}' goes through the Deserted Keep's web, but doesn't highlight the Wilderness sword")
        if WEBWEAVER_BOW in t.items:
            missing = [names[0] for names in RULES["bow_kit"].values() if not set(names[1:]) & set(t.items)]
            if missing:
                report("suicide-kit", where, t.id, f"'{t.text}' brings the Webweaver bow, but doesn't highlight: {', '.join(missing)}")
        if t.id in RULES["puzzle_steps"] and t.id + 1 not in t.items:
            report("puzzle-box", where, t.id, f"'{t.text}' gives a puzzle box, but doesn't highlight it")
        if digs and any(first <= t.id <= last for first, last in RULES["hot_cold"]) and STRANGE_DEVICE not in t.items:
            report("strange-device", where, t.id, f"'{t.text}' is a Hot Cold step, but doesn't highlight the Strange device")

        # House and cape teleports highlight this version's cape
        other = CAPES["unmaxed" if variant == "maxed" else "maxed"] - {DIARY_CAPE}
        if other & set(t.items):
            report("cape", where, t.id, f"'{t.text}' highlights the other version's cape")
        if re.match(r"(MAX|CON|TREE|BOX|NEX) |(CRAFT|BANK|ZANA|[ABCD][IJKL][PQRS])$", name) and not CAPES[variant] & set(t.items):
            report("cape", where, t.id, f"'{t.text}' doesn't highlight a cape to teleport with")

        if WORN_MAX_CAPE in t.items:
            report("cape", where, t.id, f"'{t.text}' highlights the worn Max cape, but no setup wears it. Use {MAX_CAPE}")
        if t.suicide and not (CAPES[variant] | {HUNTER_CAPE}) & set(t.items):
            report("cape", where, t.id, f"'{t.text}' is a suicide step, but doesn't highlight a cape")

        # Jewellery is highlighted whatever charge it has
        for family, versions in RULES["charged"].items():
            missing = set(versions) - set(t.items)
            if missing and len(missing) < len(versions):
                report("charges", where, t.id, f"'{t.text}' is missing {family} versions {sorted(missing)}")


def check_teleports(where, tags, bank, worn):
    """The teleport in the text matches what is highlighted."""
    owners = defaultdict(set)
    for name, items in RULES["teleport_items"].items():
        for item in items:
            owners[item].add(name)
    not_teleports = CAPES["maxed"] | CAPES["unmaxed"] | set(RULES["start_items"])
    for t in tags:
        if ":" not in t.text:
            continue
        if t.teleport[:1].islower() and "beginner" not in where:
            report("teleport-item", where, t.id, f"'{t.text}' should start with a teleport")
        words = t.teleport.split(" ")
        name = next((n for n in (" ".join(words[:2]), words[0]) if n in RULES["teleport_items"]), None)
        if name and t.teleport not in RULES["scrolls"]:
            wanted = set(RULES["teleport_items"][name])
            # Without the item, you use the one mounted in your house
            if name in RULES["mounted"] and not t.banks_first and not wanted & set(bank.values()):
                wanted = {MAX_CAPE, CONSTRUCTION_CAPE}
            if not wanted & set(t.items):
                report("teleport-item", where, t.id, f"'{t.text}' doesn't highlight an item for {name}: {sorted(wanted)}")
        for item in t.items:
            if item in owners and item not in not_teleports and item not in RULES["step_needs"].get(t.id, []) and name not in owners[item] and not t.teleport.startswith("Unobtainable"):
                report("teleport-item", where, t.id, f"'{t.text}' highlights item {item}, which is for {' or '.join(sorted(owners[item]))}")
        # You only open the equipment tab for a teleport you wear
        wears = bool(name and not t.degear and worn & set(RULES["teleport_items"][name]) & set(t.items))
        if wears != (EQUIPMENT_TAB in t.components):
            report("equipment-tab", where, t.id, f"'{t.text}' {'should' if wears else 'should not'} highlight the equipment tab, going by what the setup wears")
        minigame = RULES["minigames"].get(words[0])
        grouping = [w for w in t.widgets if w[0] in RULES["grouping"]]
        expected = [(c, minigame if c == RULES["grouping"][-1] else None) for c in RULES["grouping"]] if minigame else []
        if grouping != expected:
            report("minigame-highlight", where, t.id, f"'{t.text}' should highlight {expected}, not {grouping}")
        if t.banks_first and not set(t.items) - {SPADE, STRANGE_DEVICE} - CAPES["maxed"] - CAPES["unmaxed"] - optional_items(t):
            report("plus", where, t.id, f"'{t.text}' starts with +, but doesn't highlight anything to bank for")
        tools = {SPADE, STRANGE_DEVICE, *RULES["start_items"]} | CAPES["maxed"] | CAPES["unmaxed"]
        if t.teleport == "BANK" and not set(t.items) - tools:
            report("bank-step", where, t.id, f"'{t.text}' goes to any bank, but doesn't highlight anything to bank for")


def check_step_needs(where, variant, tags):
    """Tags highlight everything in step_needs, and anything else they highlight has another reason."""
    needs, extra = RULES["step_needs"], changes(variant, "step_needs")
    kit = {item for group in RULES["suicide_kit"] for item in group}
    for t in tags:
        if t.text.startswith("Unobtainable"):
            continue
        needed = set(needs.get(t.id, [])) | set(extra.get(t.id, []))
        for item in sorted(needed - set(t.items)):
            report("step-needs", where, t.id, f"'{t.text}' needs item {item}, but doesn't highlight it")
        button = RULES["step_buttons"].get(t.id)
        found = t.components & set(RULES["step_buttons"].values())
        if found != ({button} if button else set()):
            report("step-needs", where, t.id, f"'{t.text}' should highlight button {button}, not {sorted(found)}. The list is step_buttons")
        other = set(t.items) - needed - own_items(t)
        if t.suicide:
            other -= kit
        if t.id in RULES["puzzle_steps"]:
            other.discard(t.id + 1)
        if re.search(r"\bdig\b", t.directions):
            other.discard(SPADE)
        for item in sorted(other):
            report("step-needs", where, t.id, f"'{t.text}' highlights item {item}. Add it to step_needs if the step can't be done without it, or to optional_items if it can")


def check_colours(where, tier, tags):
    for t in tags:
        if t.data.get("color") not in RULES["colours"][tier] + [RULES["wilderness_colour"]]:
            report("colour", where, t.id, f"'{t.text}' has the colour {t.data.get('color')}, which isn't one of {tier}'s")


def check_methodology(all_tags):
    """The minigame table on the methodology page lists the steps that use one."""
    page = (ROOT / "docs/methodology.md").read_text(encoding="utf-8")
    page = page.split('"What each step is worth"')[1].split("\n### ")[0]
    for tier in TIERS[1:]:
        shown = {int(i) for i in re.findall(rf"^ *\| {tier.title()} +\| (\d{{3,5}}) +\|", page, re.M)}
        used = {t.id for t in all_tags["maxed", tier] if t.teleport.split(" ")[0] in RULES["minigames"]}
        for step in sorted(shown ^ used):
            report("methodology", "docs/methodology.md", step, f"the minigame table and the {tier} tags don't agree on step {step}")


def spellbook(component):
    """1 is Standard, 2 Ancient, 3 Arceuus and 4 Lunar. Teleport to Boat is on Standard."""
    if component == RULES["spells"]["BOAT"]:
        return 1
    return next((book for book, (first, last) in RULES["spellbooks"].items() if first <= component <= last), None)


def check_limits(where, tier, tags, faq):
    """Teleports that are limited, and names the FAQ has to explain."""
    minigames = [t for t in tags if t.teleport.split(" ")[0] in RULES["minigames"]]
    if len(minigames) > RULES["minigame_limit"]:
        report("minigames", where, tier, f"{len(minigames)} steps use a minigame teleport, but the limit is {RULES['minigame_limit']}: {[t.id for t in minigames]}")

    # The Max cape and Hunter cape's Hunter teleports share 5 a day, so adding steps means checking the limit again
    for t in tags:
        if t.teleport in ("MAX 6", "MAX 7", "HUNT 1", "HUNT 2") and t.id not in RULES["hunter_steps"]:
            report("hunter-teleports", where, t.id, f"'{t.text}' shares 5 teleports a day. Check the limit still holds, then add it to hunter_steps")

    for t in tags:
        if t.id in RULES["upstairs"] and not {"up", "top", "climb"} & set(t.text.replace("+", " ").split()):
            report("upstairs", where, t.id, f"'{t.text}' goes up a floor, so it should say up, top or climb")

    section = "### Master boats" if tier == "master" else "### Non-master boats"
    boats = set(re.findall(r"`(\w+)`", faq.split(section)[1].split("###")[0]))
    if len(boats) > 5:
        report("boats", "docs/faq.md", tier, f"lists {len(boats)} boats, but you can only have 5")
    for t in tags:
        boat = re.match(r"(?:MAX K|1 BOAT) (\w+)", t.teleport)
        if boat and boat[1] not in boats:
            report("boats", where, t.id, f"'{t.text}' uses a boat that isn't in the FAQ's list for this tier")

    # Fairy ring codes don't need explaining
    explained = set(re.findall(r"^ *\| ([^|]+?) +\|", faq, re.M)) | set(RULES["plain_names"])
    for t in tags:
        name = re.sub(r"^[123] ", "", t.teleport)
        if ":" not in t.text or not name[:1].isupper() or re.fullmatch(r"[ABCD][IJKL][PQRS]", name):
            continue
        words = name.split(" ")
        if not any(" ".join(words[:n]) in explained for n in range(1, len(words) + 1)):
            report("faq", where, t.id, f"'{t.text}': the FAQ doesn't explain {name}")


def step_range(key):
    """Turns 401 or '400-424' into the steps it covers."""
    first, _, last = str(key).partition("-")
    return range(int(first), int(last or first) + 1)


def box_widget(letter):
    """Each section of the jewellery box lists its teleports from child 5."""
    for component, letters in RULES["jewellery_box"].items():
        if letter in letters:
            return (component, 5 + letters.index(letter))
    return None


def check_banking(where, tier, tags, bank):
    """Compares the + in each tag with what the setup carries."""
    carried = carried_items(tier, bank)
    banked = set(bank.values()) - carried
    always = {SPADE, STRANGE_DEVICE} | CAPES["maxed"] | CAPES["unmaxed"]

    loose_scrolls = {s["item"] for s in RULES["scrolls"].values()}
    for t in tags:
        if t.banks_first and (t.degear or t.teleport in ("CRAFT", "BANK")):
            report("plus", where, t.id, f"'{t.text}' doesn't need the +, as it already goes to a bank")
        if t.degear or ":" not in t.text or t.teleport in ("CRAFT", "BANK"):
            continue
        items = [i for i in t.items if i not in always and i not in optional_items(t)]
        if not items:
            continue
        # The loose scroll is only for people without the book, and puzzle boxes come from the step
        if t.banks_first and all(i in carried or i in loose_scrolls or i - 1 in RULES["puzzle_steps"] for i in items):
            report("plus", where, t.id, f"'{t.text}' starts with +, but everything it highlights is carried")
        if "+" not in t.text and any(i in banked for i in items) and not any(i in carried for i in items):
            report("plus", where, t.id, f"'{t.text}' needs a banked item, but has no +")
        if t.banks_first and "+" in t.text[1:]:
            report("plus", where, t.id, f"'{t.text}' only needs the first +, as one bank trip covers everything")

    # The same teleport is either carried or banked, not both
    seen = defaultdict(lambda: defaultdict(list))
    for t in tags:
        if not t.suicide and re.match(r"[A-Z]{3,} \d", t.teleport):
            seen[t.teleport.split()[0]][t.banks_first].append(t)
    for teleport, groups in seen.items():
        if len(groups) == 2:
            for t in groups[False]:
                report("plus", where, t.id, f"'{t.text}' has no +, but '{groups[True][0].text}' does")

    # Highlighted items have to be in the bank tag. Any version will do.
    in_bank = set(bank.values())
    optional = [step_range(key) for key in RULES["optional_steps"].get(tier, {})]
    for t in tags:
        if any(t.id in steps for steps in optional):
            continue
        for item in t.items:
            if not any_version(item) & in_bank and (t.suicide or item not in loose_scrolls) and item - 1 not in RULES["puzzle_steps"] and item not in CAPES["maxed"] | CAPES["unmaxed"]:
                report("missing-from-bank-tag", where, t.id, f"'{t.text}' highlights item {item}, which isn't in the bank tag")

    # The bank filter only shows highlighted items
    highlighted = {i for t in tags for i in t.items}
    for slot, item in sorted(bank.items()):
        if item in banked and item not in highlighted and item not in RULES["never_highlighted"].get(tier, {}):
            report("not-highlighted", where, item, f"item {item} (slot {slot}) is in the bank tag, but no tag highlights it")


def check_variants(tier, maxed, unmaxed, carried):
    where = f"{tier}, maxed and unmaxed"
    if [t.id for t in maxed] != [t.id for t in unmaxed]:
        report("variants", where, tier, "the two versions don't have the same steps in the same order")
        return
    expected = RULES["steps"][tier]
    if len(maxed) != expected:
        report("variants", where, tier, f"{len(maxed)} steps, but tag_rules.yml expects {expected}")
    capes = CAPES["maxed"] | CAPES["unmaxed"]
    for m, u in zip(maxed, unmaxed):
        # The Construction cape goes to the same places as MAX A to J, and Teleport to Boat replaces MAX K
        if same := re.match(r"MAX ([A-K])\b", m.teleport):
            wanted = m.text.replace(same[0], "1 BOAT" if same[1] == "K" else f"CON {'123456789A'['ABCDEFGHIJ'.index(same[1])]}")
            # Unmaxed can have an item banked that maxed carries, and the + is checked on its own
            if u.text.replace("+", "") != wanted.replace("+", ""):
                report("variants", where, m.id, f"'{m.text}' should be '{wanted}' in unmaxed, not '{u.text}'")
        if m.text == u.text:
            extra = capes | set(changes("unmaxed", "step_needs").get(m.id, []))
            if set(m.items) - extra != set(u.items) - extra or set(m.widgets) != set(u.widgets):
                report("variants", where, m.id, f"'{m.text}' has different highlights in each version")
        # An item can be carried in one version and banked in the other. check_banking checks which
        # Another teleport is fine if maxed uses the Max cape, or an item that only maxed carries
        elif m.text.replace("+", "") != u.text.replace("+", "") and not re.match(r"(MAX|CRAFT|Unobtainable)\b", m.teleport):
            uses = set(RULES["teleport_items"].get(m.teleport.split(" ")[0], []))
            uses |= {item for item, names in RULES["spell_items"].items() if m.teleport in names and item in m.items}
            # Unmaxed can also carry something faster that maxed doesn't
            new = set(RULES["teleport_items"].get(u.teleport.split(" ")[0], [])) & carried["unmaxed"] - carried["maxed"]
            if not new and (not uses & carried["maxed"] or uses & carried["unmaxed"]):
                report("variants", where, m.id, f"'{m.text}' and '{u.text}' differ, but unmaxed has everything maxed uses for it")
        same_teleport = m.teleport == u.teleport and not m.teleport.startswith("Unobtainable")
        if same_teleport and bool(set(m.items) & capes) != bool(set(u.items) & (capes | {GRACEFUL_CAPE})):
            report("variants", where, m.id, f"'{m.text}' only highlights a cape in one version")
        # A different teleport still needs the same items for the step
        if m.text != u.text and not m.teleport.startswith("Unobtainable"):
            different = (set(m.items) ^ set(u.items)) - (teleport_items() - set(RULES["start_items"])) - set(changes("unmaxed", "step_needs").get(m.id, []))
            if different:
                report("variants", where, m.id, f"'{m.text}' and '{u.text}' don't both highlight {sorted(different)}")
        only_plus = m.text != u.text and m.text.replace("+", "") == u.text.replace("+", "")
        if only_plus and m.id not in changes("unmaxed", "step_needs"):
            if not any((item in carried["maxed"]) != (item in carried["unmaxed"]) for item in m.items):
                report("variants", where, m.id, f"'{m.text}' and '{u.text}' only differ by the +, but both setups carry the same items for it")


def teleport_items():
    """Every item that is only highlighted because it's the teleport."""
    items = {SCROLL_BOOK_ITEM} | CAPES["maxed"] | CAPES["unmaxed"] | set(RULES["spell_items"])
    items |= {s["item"] for s in RULES["scrolls"].values()}
    for table in ("teleport_items", "charged"):
        items |= {item for group in RULES[table].values() for item in group}
    return items


def optional_items(t):
    return {item for item, optional in RULES["optional_items"].items() if t.id in optional["steps"]}


def own_items(t):
    """The items a tag can highlight for its own teleport, or for an optional one."""
    name = re.sub(r"^[123] ", "", t.teleport)
    def goes_to(names):
        return any(name == n or name.startswith(f"{n} ") for n in names)
    items = CAPES["maxed"] | CAPES["unmaxed"] | set(RULES["start_items"])
    items |= {item for n, group in RULES["teleport_items"].items() if goes_to([n]) for item in group}
    items |= {item for table in ("spell_items", "swap_tablets") for item, names in RULES[table].items() if goes_to(names)}
    items |= optional_items(t)
    if scroll := next((s for n, s in RULES["scrolls"].items() if goes_to([n])), None):
        items |= {SCROLL_BOOK_ITEM, scroll["item"]}
    items |= {item for family in RULES["charged"].values() if set(family) & items for item in family}
    return items


def any_version(item):
    """An item with its other charges and versions, as one of them in the bank tag is enough."""
    return next((set(items) for items in [*RULES["charged"].values(), *RULES["versions"].values()] if item in items), {item})


def carried_items(tier, bank):
    slots = RULES["carried_slots"].get(tier, {"below": 0, "also": []})
    return {item for slot, item in bank.items() if slot < slots["below"] or slot in slots["also"]}


def check_item_lists(tier, bank):
    """Items that the rules explain are still in the bank tag."""
    where = f"{tier} bank tag"
    for table in ("never_highlighted", "next_to_setup"):
        for item in RULES[table].get(tier, {}):
            if item not in bank.values():
                report("item-lists", where, item, f"item {item} is in {table}, but isn't in the bank tag")


def check_setups(variant):
    """Shared items sit in the same inventory spot in every tier."""
    spots = defaultdict(dict)
    for tier in TIERS[1:]:
        setup = load_setup(variant, tier)
        free = 28 - sum(bool(item) for items in setup["inventory"] for item in items)
        expected = changes(variant, "free_slots").get(tier, RULES["free_slots"][tier])
        if free != expected:
            report("free-slots", f"{variant} setups", tier, f"{tier} has {free} free slots, not {expected}")
        for row, items in enumerate(setup["inventory"], 1):
            for column, item in enumerate(items, 1):
                if item:
                    spots[re.sub(r" \((easy|medium|hard|elite|master)\)$", "", item)][tier] = (row, column)
    for item, by_tier in spots.items():
        for tier in RULES["moved_items"].get(item, {}):
            spot = by_tier.pop(tier, None)
            if spot and spot in by_tier.values():
                report("setup-position", f"{variant} setups", item, f"{item} is in its usual spot in {tier}, so remove it from moved_items")
        if len(set(by_tier.values())) > 1:
            detail = ", ".join(f"{t} row {r} column {c}" for t, (r, c) in by_tier.items())
            report("setup-position", f"{variant} setups", item, f"{item} moves between tiers: {detail}")


def is_together(places, width):
    """Whether you can get from each place to the others through ones that touch, also diagonally."""
    left = set(places)
    reached = [left.pop()] if left else []
    for place in reached:
        near = {other for other in left if abs(other // width - place // width) <= 1 and abs(other % width - place % width) <= 1}
        left -= near
        reached += near
    return not left


def check_groups(variant, tier):
    """Similar items are together in the inventory, and in the extra items of the bank tag."""
    names = load_inventory(variant, tier)
    away = RULES["away_from_group"].get(tier, {})
    for group, items in RULES["groups"].items():
        places = {place: name for place, name in enumerate(names) if name in items and name not in away}
        if not is_together(places, 4):
            report("groups", f"{variant} {tier} setup", group, f"the {group} aren't together: {', '.join(places.values())}")
    for group, items in RULES["bank_groups"].items():
        extras = [slot for slot, item in load_bank(variant, tier).items() if item in items and slot >= RULES["carried_slots"][tier]["below"]]
        if not is_together(extras, 8):
            report("groups", f"{variant} {tier} bank tag", group, f"the {group} isn't together, in slots {extras}")


def check_wilderness_items(variant, tier, tags, bank):
    """The rows from the second clue scroll to the first empty row are for suicide steps."""
    slots = RULES["carried_slots"][tier]
    allowed = {RULES["setup_items"][f"Clue scroll ({tier})"], *RULES["also_wilderness"].get(tier, {}), *RULES["never_highlighted"].get(tier, {})}
    used = {item for t in tags if t.suicide for item in t.items}
    row = slots["below"] // 8
    while places := [slot for slot in sorted(bank) if slot // 8 == row]:
        for slot in places:
            if slot not in slots["also"] and bank[slot] not in allowed and not any_version(bank[slot]) & used:
                report("wilderness-items", f"{variant} {tier} bank tag", bank[slot], f"item {bank[slot]} (slot {slot}) is with the Wilderness items, but no suicide step uses it")
        row += 1


def check_gaps(tier, banks):
    """The extra items have no gaps, and there's one empty row between each part."""
    carried = RULES["carried_slots"][tier]
    first = max(carried["below"] - 1, *carried["also"], 0) // 8 + 1
    on_purpose = RULES["gap_before"].get(tier, {})
    used = set()
    for variant, bank in banks.items():
        where = f"{variant} {tier} bank tag"
        rows = sorted({slot // 8 for slot in bank})
        jumps = [(before, after) for before, after in zip(rows, rows[1:]) if after > before + 1]
        parts = RULES["bank_tag_parts"][tier]
        if len(jumps) + 1 != parts:
            report("bank-tag-parts", where, tier, f"has {len(jumps) + 1} parts with an empty row between them, not {parts}")
        for before, after in jumps:
            if after > before + 2:
                report("bank-tag-parts", where, after + 1, f"rows {before + 2} to {after} are all empty, but one empty row is enough")
        slots = sorted(slot for slot in bank if slot // 8 >= first)
        starts = [first * 8 - 1, *slots]
        for before, slot in zip(starts, slots):
            # A new part starts at the left of its row
            before = max(before, slot // 8 * 8 - 1) if slot // 8 > before // 8 + 1 else before
            if slot > before + 1:
                used.add(bank[slot])
                if bank[slot] not in on_purpose:
                    report("bank-tag-gaps", where, before + 1, f"slot {before + 1} is empty, but item {bank[slot]} comes after it in slot {slot}")
    for item in set(on_purpose) - used:
        report("bank-tag-gaps", f"{tier} bank tags", item, f"item {item} is in gap_before, but there's no gap before it")


def check_withdraw_order(variant, tier):
    """Withdrawing the bank tag in order fills the inventory like the setup page, apart from two items you drag to the bottom row."""
    names = load_inventory(variant, tier)
    # The last two rows start with free slots, which the dragged items fill until you move them
    dragged = [name for name in names[20:22] + names[24:] if name]
    wanted = names[:20] + (dragged + ["", ""])[:2] + names[22:24]
    bank = load_bank(variant, tier)
    slots = [slot + row for slot in range(16, 24) for row in (0, 8)] + RULES["withdraw_order"][tier]
    for slot, name in zip(slots, wanted):
        if bank.get(slot) != RULES["setup_items"].get(name):
            report("withdraw-order", f"{variant} {tier} bank tag", slot, f"slot {slot} should have {name or 'nothing'}, to match the inventory on the setup page")


def worn_items(variant, tier):
    setup = load_setup(variant, tier)
    return {RULES["setup_items"].get(name) for name in setup["equipment"].values()} - {None}


def check_setup_items(variant, tier):
    """Everything on a setup page is in its bank tag, and the other way around."""
    where = f"{variant} {tier} setup"
    setup = load_setup(variant, tier)
    bank = load_bank(variant, tier)
    carried = [*setup["equipment"].values(), *(item for row in setup["inventory"] for item in row)]
    # The runes in the pouch are optional in a bank tag, but it has all of them or none
    pouch = setup.get("rune_pouch") or []
    if any(RULES["setup_items"].get(rune) in bank.values() for rune in pouch):
        carried += pouch
    known = set(RULES["next_to_setup"].get(tier, {})) | set(RULES["never_highlighted"].get(tier, {}))
    for name in carried:
        # Blood rune/1025 is an amount. The Mimic is a casket
        name = (name or "").split("/")[0]
        if not name or name == "Mimic":
            continue
        item = RULES["setup_items"].get(name)
        known.add(item)
        if not item:
            report("setup-items", where, name, f"add {name} and its item id to setup_items in tag_rules.yml")
        elif item not in bank.values():
            report("setup-items", where, name, f"{name} ({item}) isn't in the bank tag")
    slots = RULES["carried_slots"].get(tier)
    for slot, item in sorted(bank.items()) if slots else []:
        if (slot < slots["below"] or slot in slots["also"]) and item not in known:
            report("setup-items", where, item, f"item {item} (slot {slot}) is with the setup in the bank tag, but isn't on the setup page")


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


def main():
    generate_unmaxed.generate()
    all_tags = {(v, t): load_tags(v, t) for v in VARIANTS for t in TIERS}
    faq = (ROOT / "docs/faq.md").read_text(encoding="utf-8-sig")
    for (variant, tier), tags in all_tags.items():
        where = f"{variant} {tier}"
        check_format(where, tags)
        check_file_format(variant, tier, tags)
        check_style(where, tags)
        check_highlights(where, variant, tags)
        check_limits(where, tier, tags, faq)
        check_colours(where, tier, tags)
        check_step_needs(where, variant, tags)
        bank = load_bank(variant, tier)
        check_teleports(where, tags, bank, worn_items(variant, tier))
        if tier != "beginner":
            check_banking(where, tier, tags, bank)
            if RULES["carried_slots"][tier]["below"] < 48 and tier not in RULES["skip_layout_checks"]:
                check_wilderness_items(variant, tier, tags, bank)
    for tier in TIERS:
        banks = {variant: load_bank(variant, tier) for variant in VARIANTS}
        carried = {variant: carried_items(tier, bank) for variant, bank in banks.items()}
        check_variants(tier, all_tags["maxed", tier], all_tags["unmaxed", tier], carried)
        check_item_lists(tier, banks["maxed"])
        if tier in RULES["bank_tag_parts"] and tier not in RULES["skip_layout_checks"]:
            check_gaps(tier, banks)
    for variant in VARIANTS:
        check_setups(variant)
        for tier in (*TIERS, "mimic"):
            check_setup_items(variant, tier)
            if tier in RULES["withdraw_order"] and tier not in RULES["skip_layout_checks"]:
                check_withdraw_order(variant, tier)
                check_groups(variant, tier)
    check_methodology(all_tags)
    check_swaps(all_tags)
    check_quotes(all_tags)
    check_notes(all_tags)

    for rule, steps in RULES["exceptions"].items():
        for step in steps or {}:
            if (rule, step) not in used_exceptions:
                problems.append(("unused-exception", "scripts/tag_rules.yml", step, f"'{rule}' doesn't need an exception for {step} any more, so remove it"))

    checked = sum(len(tags) for tags in all_tags.values())
    if not problems:
        print(f"All {checked} tags passed.")
        return 0
    by_rule = defaultdict(list)
    for rule, where, step, message in problems:
        by_rule[rule].append(f"  {where}, {step}: {message}")
    for rule, lines in by_rule.items():
        print(f"\n{rule} ({len(lines)})")
        print("\n".join(lines))
    print(f"\n{len(problems)} problems in {checked} tags. If one is deliberate, add it to the exceptions in scripts/tag_rules.yml with a reason.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
