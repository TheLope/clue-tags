#!/usr/bin/env python3
"""Downloads the names and icons of the items on the bank tag pages. Run it after adding an item, and commit what it changes.

    python scripts/update_item_data.py            only if something is missing
    python scripts/update_item_data.py --refresh  all the names again, such as after the wiki renamed an item

Nothing else asks the OSRS Wiki for item data, and the workflows never run this. It makes about 3 requests, and 1 for each new icon.
Needs Node.js, PyYAML and an internet connection.
"""

import argparse
import json
import re
import shutil
import sys
import time
import urllib.parse
import urllib.request

import generate_unmaxed
from lib.item_data import ICONS, NAMES_FILE, ICON_IDS_FILE, missing_items, needed_items, read_json

HEADERS = {"User-Agent": "clue-tags item data (https://github.com/TheLope/clue-tags)"}
# The most rows the wiki gives at once
PAGE = 5000
PAUSE = 1


def get(url, timeout=60):
    """One request at a time, with a pause after each."""
    with urllib.request.urlopen(urllib.request.Request(url, headers=HEADERS), timeout=timeout) as response:
        content = response.read()
    time.sleep(PAUSE)
    return content


def _preferred_image(name, images):
    """
    Picks which image in an infobox row's list to use for `name`. Prefers
    the last entry only when every entry matches "<name> <number>.png" (a
    genuine size/pile-tier series); otherwise falls back to the first entry
    (infobox convention's primary image).
    """
    if not images:
        return None
    if len(images) == 1:
        return images[0]

    tier_pattern = re.compile(re.escape(name) + r' \d+\.png$', re.IGNORECASE)
    if all(tier_pattern.match(image) for image in images):
        return images[-1]
    return images[0]


def fetch_infobox_items():
    """Every item on the OSRS Wiki, as item_id -> {name, image}. See _preferred_image() for how the image gets picked.

    Covers untradeable items too, unlike the price-mapping API. Category exclusions mirror github.com/JZomDev/BankLayoutViewer's own
    generation script (skips interface elements, unobtainable/beta/discontinued content).
    """
    items = {}
    for offset in range(0, 100 * PAGE, PAGE):
        query = (
            "bucket('infobox_item').select('item_id','item_name','image')"
            ".where('Category:Items')"
            ".where('item_id', '!=', bucket.Null())"
            ".where('item_name', '!=', bucket.Null())"
            ".where(bucket.Not('Category:Interface items'))"
            ".where(bucket.Not('Category:Unobtainable items'))"
            ".where(bucket.Not('Category:Pages using information from game APIs or cache'))"
            ".where(bucket.Not('Category:Discontinued content'))"
            ".where(bucket.Not('Category:Beta items'))"
            f".limit({PAGE}).offset({offset}).run()"
        )
        params = urllib.parse.urlencode({"action": "bucket", "format": "json", "query": query})
        data = json.loads(get(f"https://oldschool.runescape.wiki/api.php?{params}"))
        if "error" in data:
            sys.exit(f"The wiki gave an error: {data['error']}")
        rows = data.get("bucket", [])
        for row in rows:
            ids, name = row.get("item_id"), row.get("item_name")
            if ids and name and str(ids[0]).isdigit():
                images = [image.removeprefix("File:") for image in (row.get("image") or [])]
                items[int(ids[0])] = {"name": name, "image": _preferred_image(name, images)}
        if len(rows) < PAGE:
            return items
    sys.exit("The wiki kept giving more items, so something is wrong")


def resolve_placeholder_ids(ids):
    """
    Some IDs that can end up in tags/*/bank.txt aren't real items - they're
    the game's own placeholder cache entry for one (e.g. Max cape 13280's
    placeholder is a distinct 14281, configName "placeholder_skillcape_max").
    RuneLite's *internal* layout storage negates the real ID for this (see
    LayoutManager.java upstream), but the "Copy Banktag Loadout" clipboard
    format doesn't - the placeholder's own unsigned ID is what would show up
    directly in a bank.txt layout.

    The Bucket API doesn't know about placeholders, so this fetches
    chisel.weirdgloop.org's full item cache dump (~11MB) instead - only
    called when the normal infobox crawl leaves IDs unresolved.

    Returns {placeholder_id: real_item_id} for whichever of `ids` are
    placeholders.
    """
    content = get('https://chisel.weirdgloop.org/moid/data_files/itemsmin.js').decode('utf-8')
    data = json.loads(content[content.index('['):])

    wanted = set(ids)
    placeholders = {}
    for item in data:
        item_id = item.get('id')
        if item_id not in wanted:
            continue
        real_id = item.get('placeholderId')
        if (item.get('configName') or '').startswith('placeholder_') and isinstance(real_id, int) and real_id >= 0:
            placeholders[item_id] = real_id
    return placeholders


def find_ids(names, infobox_items):
    """
    The item ID behind each name on the setup pages, so they can use the same icons as bank-view.

    A name can have more than one infobox row behind it (e.g. a plain
    "Blood rune" vs. a separate "Blood rune" used only in the Barbarian
    Assault shop's own UI) - the row whose image is the plain "<name>.png"
    wins over one with an extra qualifier like "(Barbarian Assault)".

    Matching is case-insensitive: docs/bank/data/*.yml is hand-typed and
    doesn't always match the wiki's own capitalization exactly. Three more
    rules cover cases an exact match still misses:
      - A bare name (no parenthetical qualifier of our own) with a
        charge-count series prefers the *highest* charge over the bare
        infobox entry, even when that entry technically matches - it can
        represent the *uncharged* state instead (Combat bracelet, Ring of
        wealth, Skills necklace), and some names (Burning amulet, Necklace
        of passage) have no bare entry at all.
      - An explicit qualifier we typed ourselves is honored exactly, not
        overridden by the rule above - e.g. "Pharaoh's sceptre (uncharged)"
        has its own exact infobox entry.
      - Failing an exact match, our name may carry a qualifier the wiki's
        item_name doesn't (e.g. "Catherby teleport (tablet)" vs. the wiki's
        "Catherby teleport") - strip a trailing "(...)" and retry.
    Names with no match by any of these get None, and need a picture in docs/images, such as the spellbooks.
    """
    by_name = {}  # lowercase name -> (item_id, image)
    by_charge_base = {}  # lowercase base name -> [(charge_num, item_id)]
    charge_pattern = re.compile(r'^(.*?)\s*\((\d+)\)$')
    for item_id, item in infobox_items.items():
        if not item['image']:
            continue
        key = item['name'].lower()
        is_default = item['image'].lower() == f"{item['name']}.png".lower()
        current = by_name.get(key)
        current_is_default = current is not None and current[1].lower() == f"{item['name']}.png".lower()
        if current is None or (is_default and not current_is_default):
            by_name[key] = (item_id, item['image'])

        charge_match = charge_pattern.match(item['name'])
        if charge_match:
            base_key = charge_match.group(1).lower()
            by_charge_base.setdefault(base_key, []).append((int(charge_match.group(2)), item_id))

    def resolve(name):
        key = name.lower()

        # Bare name: prefer a charge-count series over the bare infobox
        # entry, if one exists - the bare entry is often the *uncharged*
        # look instead (see docstring above).
        if '(' not in name:
            variants = by_charge_base.get(key)
            if variants:
                return max(variants, key=lambda v: v[0])[1]

        if key in by_name:
            return by_name[key][0]

        # Our name may carry a qualifier the wiki's item_name doesn't
        # (e.g. "Catherby teleport (tablet)" vs. the wiki's "Catherby
        # teleport"). Doesn't fall through to the charge-count
        # preference above - an explicit qualifier we typed, like
        # "(uncharged)", should be honored exactly.
        stripped = re.sub(r'\s*\([^)]*\)\s*$', '', name).strip().lower()
        if stripped and stripped != key and stripped in by_name:
            return by_name[stripped][0]

        return None

    return {name: resolve(name) for name in names}


def download_icon(item_id, image):
    """The wiki's own image if it has one, as Special:Filepath follows renames. Otherwise the sprite with that ID."""
    urls = [f"https://chisel.weirdgloop.org/static/img/osrs-sprite/{item_id}.png"]
    if image:
        urls.insert(0, f"https://oldschool.runescape.wiki/w/Special:Filepath/{urllib.parse.quote(image.replace(' ', '_'))}")
    for url in urls:
        try:
            (ICONS / f"{item_id}.png").write_bytes(get(url))
            return
        except OSError as error:
            print(f"{url}: {error}")
    sys.exit(f"Couldn't get an icon for item {item_id}")


def save(path, entries):
    """One entry on each line, in order, so two branches that add an item rarely conflict."""
    lines = ",\n".join(f"  {json.dumps(str(key), ensure_ascii=False)}: {json.dumps(value, ensure_ascii=False)}" for key, value in entries)
    path.write_text(f"{{\n{lines}\n}}\n", encoding="utf-8", newline="\n")


def main():
    parser = argparse.ArgumentParser(description="Downloads the names and icons of the items on the bank tag pages.")
    parser.add_argument("--refresh", action="store_true", help="get all the names again")
    options = parser.parse_args()

    generate_unmaxed.generate()
    if not options.refresh and not missing_items():
        print("Every item already has a name and an icon, so nothing was downloaded.")
        return

    ids, names = needed_items()
    saved, icon_ids = read_json(NAMES_FILE), read_json(ICON_IDS_FILE)
    # Items of other branches stay, as they'd have to be downloaded again otherwise
    ids |= {int(item) for item in saved}
    names |= set(icon_ids)
    items = fetch_infobox_items()

    found = {item: {"name": items[item]["name"]} for item in ids if item in items}
    unknown = ids - set(found)
    placeholders = {int(item): entry["placeholder"] for item, entry in saved.items() if "placeholder" in entry}
    if unknown - set(placeholders):
        placeholders |= resolve_placeholder_ids(unknown)
    found |= {item: {"name": items[real]["name"], "placeholder": real} for item, real in placeholders.items() if item in unknown and real in items}
    if lost := [item for item in saved if int(item) not in found]:
        sys.exit(f"The wiki has no name any more for items {', '.join(lost)}, so nothing was saved")
    icon_ids = find_ids(names, items)

    # A placeholder uses the real item's icon
    for item in sorted({entry.get("placeholder", item) for item, entry in found.items()} | {item for item in icon_ids.values() if item}):
        if not (ICONS / f"{item}.png").exists():
            download_icon(item, items.get(item, {}).get("image"))
    for item, entry in found.items():
        if "placeholder" in entry:
            shutil.copyfile(ICONS / f"{entry['placeholder']}.png", ICONS / f"{item}.png")

    save(NAMES_FILE, sorted(found.items()))
    save(ICON_IDS_FILE, sorted(icon_ids.items()))
    if missing := missing_items():
        sys.exit("The wiki doesn't have everything:\n" + "\n".join(missing))
    print("Saved. Commit what changed in docs/bank/data.")


if __name__ == "__main__":
    main()
