"""What the checks share: reading the files, the items and buttons they look for, and reporting a problem."""

import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml

from lib import shared
from lib.shared import RULES

ROOT = Path(sys.argv[1]).resolve() if len(sys.argv) > 1 else shared.ROOT
RULES["exceptions"] = RULES["exceptions"] or {}  # The list can be empty

VARIANTS = ("maxed", "unmaxed")

# RuneLite component ids are (interface id << 16) | child id
SPELLBOOK, JEWELLERY_BOX, SCROLL_BOOK = 218, 590, 597
MAGIC_TAB, EQUIPMENT_TAB, EMOTE_TAB, MUSIC_TAB, SPELLBOOK_SWAP, SWAP_MENU = (
    RULES["widgets"][name] for name in ("magic_tab", "equipment_tab", "emote_tab", "music_tab", "spellbook_swap", "swap_menu"))
WIDGET_ORDER = {RULES["widgets"][name]: stage for name, stage in RULES["widget_order"].items()}
# What a minigame teleport highlights, in order
GROUPING = [RULES["widgets"][name] for name in RULES["grouping"]]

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
        self.suicide = self.degear and not any(word in self.text.lower() for word in RULES["rewriting"]["not_wilderness"])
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


def step_range(key):
    """Turns 401 or '400-424' into the steps it covers."""
    first, _, last = str(key).partition("-")
    return range(int(first), int(last or first) + 1)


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


def worn_items(variant, tier):
    setup = load_setup(variant, tier)
    return {RULES["setup_items"].get(name) for name in setup["equipment"].values()} - {None}
