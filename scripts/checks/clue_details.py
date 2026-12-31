"""Checks for the tags themselves: how they are written, and what they highlight."""

import json
import re
from collections import Counter, defaultdict
from itertools import zip_longest

from lib.shared import RULES
from checks.common import (
    CAPES, CONSTRUCTION_CAPE, DIARY_CAPE, EMOTE_TAB, EQUIPMENT_TAB, GRACEFUL_CAPE, GROUPING, HUNTER_CAPE, JEWELLERY_BOX, KANDARIN_HEADGEAR,
    MAGIC_TAB, MAX_CAPE, MUSIC_TAB, SCROLL_BOOK, SCROLL_BOOK_ITEM, SPADE, SPELLBOOK, SPELLBOOK_SWAP, STRANGE_DEVICE, SWAP_MENU, WEBWEAVER_BOW,
    WIDGET_ORDER, WILDERNESS_SWORD, WORN_MAX_CAPE, changes, optional_items, own_items, read, report, step_range, teleport_items,
)

FIELDS = ["id", "text", "color", "itemIds", "widgetIds"]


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

        stages = [WIDGET_ORDER.get(component, 3) for component, _ in t.widgets]
        if stages != sorted(stages):
            ordered = [w[0] for w in sorted(t.widgets, key=lambda w: WIDGET_ORDER.get(w[0], 3))]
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
        grouping = [w for w in t.widgets if w[0] in GROUPING]
        expected = [(c, minigame if c == GROUPING[-1] else None) for c in GROUPING] if minigame else []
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


def box_widget(letter):
    """Each section of the jewellery box lists its teleports from child 5."""
    for component, letters in RULES["jewellery_box"].items():
        if letter in letters:
            return (component, 5 + letters.index(letter))
    return None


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
