"""Checks for the bank tags and the setup pages."""

import re
from collections import Counter, defaultdict

import yaml

from lib.shared import RULES, TIERS
from checks.common import CAPES, SPADE, STRANGE_DEVICE, carried_items, changes, load_bank, optional_items, read, report, step_range


def check_layout(where, tier, bank):
    """The last section of a long bank tag starts with the clue again, after an empty row."""
    last = RULES["last_section"].get(tier)
    if not last:
        return
    rows = [slot // 8 for slot, item in bank.items() if slot % 8 == 0 and item == last]
    row = max(rows, default=0)
    if any(slot // 8 == row - 1 for slot in bank):
        report("bank-tag-layout", where, tier, f"the last section starts on row {row + 1}, so row {row} should be empty")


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
    families = [set(v) for v in list(RULES["charged"].values()) + list(RULES["versions"].values())]
    in_bank = set(bank.values())
    optional = [step_range(key) for key in RULES["optional_steps"].get(tier, {})]
    for t in tags:
        if any(t.id in steps for steps in optional):
            continue
        for item in t.items:
            family = next((f for f in families if item in f), {item})
            if not family & in_bank and (t.suicide or item not in loose_scrolls) and item - 1 not in RULES["puzzle_steps"] and item not in CAPES["maxed"] | CAPES["unmaxed"]:
                report("missing-from-bank-tag", where, t.id, f"'{t.text}' highlights item {item}, which isn't in the bank tag")

    # The bank filter only shows highlighted items
    highlighted = {i for t in tags for i in t.items}
    for slot, item in sorted(bank.items()):
        if item in banked and item not in highlighted and item not in RULES["never_highlighted"].get(tier, {}):
            report("not-highlighted", where, item, f"item {item} (slot {slot}) is in the bank tag, but no tag highlights it")


def check_bank_variants(tier, maxed, unmaxed):
    """Both versions of a bank tag hold the same items, except for the capes and bank_differences."""
    where = f"{tier} bank tags"
    capes = CAPES["maxed"] | CAPES["unmaxed"]
    m, u = (Counter("cape" if item in capes else item for item in bank.values()) for bank in (maxed, unmaxed))
    allowed = changes("unmaxed", "bank_differences").get(tier, {})
    different = {item for item in m | u if m[item] != u[item]}
    for item in sorted(different - set(allowed), key=str):
        report("bank-variants", where, item, f"maxed has {m[item]} of item {item} and unmaxed has {u[item]}. If that's right, add it to bank_differences")
    for item in sorted(set(allowed) - different):
        report("bank-variants", where, item, f"item {item} is in bank_differences, but both versions have {m[item]}")
    for table in ("never_highlighted", "next_to_setup"):
        for item in RULES[table].get(tier, {}):
            if item not in m:
                report("bank-variants", where, item, f"item {item} is in {table}, but isn't in the bank tag")


def check_setups(variant):
    """Shared items sit in the same inventory spot in every tier."""
    spots = defaultdict(dict)
    for tier in TIERS[1:]:
        setup = yaml.safe_load(read(variant, f"docs/bank/data/{tier}.yml"))[tier]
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


def check_setup_items(variant, tier):
    """Everything on a setup page is in its bank tag, and the other way around."""
    where = f"{variant} {tier} setup"
    setup = yaml.safe_load(read(variant, f"docs/bank/data/{tier}.yml"))[tier]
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
