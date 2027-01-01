"""Checks for the bank tags and the setup pages."""

import re
from collections import defaultdict

from lib.shared import RULES, TIERS
from checks.common import (
    CAPES, SPADE, STRANGE_DEVICE, any_version, carried_items, changes, load_bank, load_inventory, load_setup, optional_items, report,
    step_range,
)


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


def check_item_lists(tier, bank):
    """Items that the rules explain are still in the bank tag."""
    where = f"{tier} bank tag"
    for item in RULES["never_highlighted"].get(tier, {}):
        if item not in bank.values():
            report("item-lists", where, item, f"item {item} is in never_highlighted, but isn't in the bank tag")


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


def check_setup_items(variant, tier):
    """Everything on a setup page is in its bank tag, and the other way around."""
    worn = load_setup(variant, tier)["equipment"].values()
    for step, item in RULES["worn_for"].get(tier, {}).items():
        if item not in worn:
            report("worn-for", f"{variant} {tier} setup", step, f"needs {item} worn. If something else does the same, change worn_for")
    where = f"{variant} {tier} setup"
    setup = load_setup(variant, tier)
    bank = load_bank(variant, tier)
    carried = [*setup["equipment"].values(), *(item for row in setup["inventory"] for item in row)]
    for rune in setup.get("rune_pouch") or []:
        if rune not in carried and RULES["setup_items"].get(rune) in bank.values():
            report("pouch-runes", where, rune, f"{rune} goes in the rune pouch, which the setup page shows, so leave it out of the bank tag")
    known = set(RULES["never_highlighted"].get(tier, {}))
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
