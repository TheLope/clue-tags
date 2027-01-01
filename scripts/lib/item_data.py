"""The saved names and icons of the items on the bank tag pages, and which ones are missing. This never downloads anything."""

import json

import yaml

from lib.shared import ROOT, read_bank

DATA = ROOT / "docs/bank/data"
ICONS = DATA / "icons"
# Everything else the pages show, such as spellbooks
PICTURES = ROOT / "docs/images"
# Each item's name by its id, and the id of the real item if it's a placeholder
NAMES_FILE = DATA / "item-names.json"
# The id of each item on the setup pages, or null if the wiki has no item with that name, such as for a spellbook
ICON_IDS_FILE = DATA / "diagram-icons.json"


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}


def needed_items():
    """The ids in every bank tag, and the names on every setup page, in maxed and the generated versions."""
    ids, names = set(), set()
    for root in (ROOT, *(ROOT / "variants").glob("*/")):
        for path in root.glob("tags/*/bank.txt"):
            ids |= {abs(item) for _, item in read_bank(path.read_text(encoding="utf-8"))[1]}
        for path in root.glob("docs/bank/data/*.yml"):
            for setup in yaml.safe_load(path.read_text(encoding="utf-8")).values():
                names |= {name for name in (setup.get("equipment") or {}).values() if name and name != "~"}
                # Without the quantity, such as in "Aether rune/1025"
                names |= {item.split("/")[0] for row in setup.get("inventory") or [] for item in row if item}
                names |= {name for part in ("spellbook", "rune_pouch") for name in setup.get(part) or [] if name}
    return ids, names


def missing_items():
    """What the bank tags and setups use that isn't saved yet."""
    ids, names = needed_items()
    saved, icon_ids = read_json(NAMES_FILE), read_json(ICON_IDS_FILE)
    missing = [f"item {item} has no name in item-names.json" for item in sorted(ids) if str(item) not in saved]
    missing += [f"{name} isn't in diagram-icons.json" for name in sorted(names) if name not in icon_ids]
    missing += [f"{name} isn't an item on the wiki, and has no picture in docs/images" for name in sorted(names)
                if name in icon_ids and not icon_ids[name] and not (PICTURES / f"{name.replace(' ', '_')}.png").exists()]
    shown = {item for item in ids if str(item) in saved} | {icon_ids[name] for name in names if icon_ids.get(name)}
    return missing + [f"item {item} has no icon" for item in sorted(shown) if not (ICONS / f"{item}.png").exists()]
