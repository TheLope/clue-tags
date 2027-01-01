#!/usr/bin/env python3
"""Measures how far each step is from where each teleport lands, for the files in data/routes.

    python scripts/measure_routes.py          lists what would change
    python scripts/measure_routes.py --write  also saves it
    python scripts/measure_routes.py --networks  lists the steps where a glider, quetzal, mushtree, minecart or portal is faster

It downloads the newest maps and step locations, and takes a few minutes. What the maps get wrong or don't have is in
data/set_by_hand.yml, which always wins. Needs PyYAML and an internet connection.
"""

import argparse
import json
import math
import re
import sys
from concurrent.futures import ProcessPoolExecutor

import yaml

from generate_unmaxed import run
from lib.game_map import Map, World, around
from lib.plugin import clue_details, step_number
from lib.shared import ROOT, RULES, TIERS, download

DATA = ROOT / "scripts/data"
GPS = "https://raw.githubusercontent.com/PauloAguiar/runelite-gps-plugin/HEAD/src/main/resources"
SHORTEST_PATH = "https://raw.githubusercontent.com/Skretzo/shortest-path/HEAD/src/main/resources"
HOT_COLD = "https://raw.githubusercontent.com/runelite/runelite/master/runelite-client/src/main/java/net/runelite/client/plugins/cluescrolls/clues/hotcold/HotColdLocation.java"
CROSSINGS = ("transports", "agility_shortcuts", "boats", "ships", "magic_carpets", "teleportation_levers")
# You can go from any stop to any other. Only used with --networks, as a tag has to say which stop to pick
NETWORKS = ("gnome_gliders", "quetzals", "magic_mushtrees", "minecarts", "teleportation_portals", "mountain_guides")
# Choosing a stop, if the plugin has no time for the whole trip. Minecarts and charter ships both took this long in game
NETWORK_TICKS = 6

# How far to look, and again if nothing reaches a step. You run 2 tiles a tick
FURTHEST, LAST_RESORT = 200, 320
# A step lists the teleports within this many ticks of its fastest one, up to MOST of them
WITHIN, MOST = 45, 24
# How far from the middle of a Hot Cold spot you can dig, in beginner and master. RuneLite's HotColdTemperature has the same numbers
DIG_AREA = {"BEGINNER": 3, "MASTER": 4}


# ---- Reading the sources -----------------------------------------------------------------------------------------------


def read_table(text):
    """The rows of one of the plugins' tables."""
    first, *lines = text.splitlines()
    names = [name.strip() for name in first.lstrip("# ").split("\t")]
    return [dict(zip(names, line.split("\t") + [""] * len(names))) for line in lines if line.strip() and not line.startswith("#")]


def place(text):
    return tuple(map(int, text.split())) if re.fullmatch(r"\d+ \d+ \d+", text.strip()) else None


def timed_in_game(name, start, by_hand):
    """The ticks set by hand for a crossing, if there are any. Some names are used in more than one place, and only one was timed."""
    for entry in by_hand["crossings"]:
        if name in entry["names"] and ("near" not in entry or math.dist(start[:2], entry["near"]) < 15):
            return entry["ticks"]
    return None


def crossings(tables, by_hand, step=None):
    """Doors, shortcuts, boats and so on: where from, where to, and how long in tiles. Not the ones that need an item, unless
    this step has it."""
    item = by_hand["items"].get(step)
    found = [(tuple(link["from"]), tuple(link["to"]), 2 * link["ticks"]) for link in by_hand["links"] if step in link.get("only", [step])]
    for row in tables:
        start, end = place(row["Origin"]), place(row["Destination"])
        needs = row.get("Items", "")
        # The Shantay pass is free after the Desert diary
        if not start or not end or (needs and "SHANTAY" not in needs and not (item and item in needs and "COINS" not in needs)):
            continue
        name = next(value for column, value in row.items() if column.startswith("menuOption"))
        ticks = timed_in_game(name, start, by_hand) or int(row["Duration"] or 1)
        # A shortcut with no time takes at least as long as running that far
        if "Agility" in row.get("Skills", "") and not row["Duration"] and start[2] == end[2] and math.dist(start[:2], end[:2]) < 20:
            ticks = max(ticks, math.ceil(max(abs(start[0] - end[0]), abs(start[1] - end[1])) / 2))
        found.append((start, end, 2 * ticks))
    return found


def network_crossings(rows):
    """Every way between the stops of one network. Some rows are a whole trip, and others only a stop to leave from or to arrive at."""
    rows = [row for row in rows if not row.get("Items")]
    stops = [(place(row["Origin"]), place(row["Destination"]), row["Duration"]) for row in rows]
    trips = [(start, end, ticks) for start, end, ticks in stops if start and end]
    trips += [(start, end, ticks) for start, no_end, _ in stops if start and not no_end for no_start, end, ticks in stops if end and not no_start]
    return [(start, end, 2 * int(ticks or NETWORK_TICKS)) for start, end, ticks in trips if start != end]


def read_spots(clues, hot_cold):
    """Where each step is, from the Clue Details plugin, and how far away you can dig if it's a Hot Cold one."""
    digs = {name: (tuple(map(int, spot)), DIG_AREA["BEGINNER" if "BEGINNER" in start else "MASTER"])
            for name, start, *spot in re.findall(r"^\s*(\w+)\(([^\n]*?)new WorldPoint\((\d+), (\d+), (\d+)\)", hot_cold, re.M)}
    spots, areas = {}, {}
    for entry in re.split(r"new Clues\(", clues)[1:]:
        found = re.match(r'\s*(?:(\d+),\s*)?"(?:[^"\\]|\\.)*",\s*\w+\.(\w+)', entry)
        if not found:
            continue
        step = step_number(*found.groups())
        places = [tuple(map(int, spot)) for spot in re.findall(r"WorldPoint\(\s*(\d+),\s*(\d+),\s*(\d+)\)", entry)]
        found_digs = [digs[name] for name in sorted(set(re.findall(r"HotColdLocation\.(\w+)\.getWorldPoint", entry))) if name in digs]
        places += [spot for spot, _ in found_digs]
        if step and places:
            spots[int(step)] = places
        if step and found_digs:
            areas[int(step)] = found_digs[0][1]
    return spots, areas


# ---- The Wilderness ----------------------------------------------------------------------------------------------------

# The last tile of level 30, and how long most teleports take
LEVEL_30, TELEPORT_TICKS = 3767, 4


def wilderness_level(spot):
    x, y, _ = spot
    if 2944 <= x <= 3392:
        if 3523 <= y <= 3970:
            return (y - 3520) // 8 + 1
        if 9923 <= y <= 10370:
            return (y - 9920) // 8 + 1
    return 0


def risk(landing, spots):
    """Nothing outside the Wilderness. "risk" keeps your gear on, and "suicide" is too dangerous for that."""

    def is_calm(spot):
        if wilderness_level(spot) < 20:
            return True
        # Close enough to level 30, where you can still teleport, to be back there in the time one takes
        y = spot[1] - (6400 if spot[1] > 9000 else 0)
        return y - LEVEL_30 <= 2 * TELEPORT_TICKS

    step = max(spots, key=wilderness_level)
    if not wilderness_level(step) and not wilderness_level(landing):
        return []
    return ["risk"] if is_calm(step) and is_calm(landing) else ["suicide"]


# ---- Measuring ---------------------------------------------------------------------------------------------------------


def prepare(*arguments):
    """Each process keeps the maps, as they're too big to send along with every step."""
    global WORLDS, LANDINGS, AREAS
    maps, tables, by_hand, LANDINGS, networks, AREAS = arguments
    walkable, walls = Map(maps[0], bits=2), Map(maps[1], bits=4)
    slow = {tuple(door): 2 * entry["ticks"] for entry in by_hand["closed_doors"] for door in entry["doors"]}
    # Most steps share a world. The ones with an item or a link of their own get another
    special = {*by_hand["items"], *(step for link in by_hand["links"] for step in link.get("only", []))}
    WORLDS = {step: World(walkable, walls, crossings(tables, by_hand, step) + networks, slow) for step in [None, *special]}


def measure(job):
    """Every teleport's route to one step. The plugin often has the wrong floor, so if the tag's teleport can't get there, it
    tries the others, and then further away."""
    step, spots, before, own, reach = job
    if reach is not None:
        return step, measure_to(step, spots, before, reach)
    found = {}
    for furthest in (FURTHEST, LAST_RESORT):
        for floor in (None, 0, 1, 2, 3):
            routes = measure_to(step, [spot if floor is None else (*spot[:2], floor) for spot in spots], before, furthest)
            # The slowest ones it had can be further away
            if own in routes and (before.keys() <= routes.keys() or furthest == LAST_RESORT):
                return step, routes
            found = found or routes
    return step, found


def measure_to(step, spots, before, furthest):
    world = WORLDS.get(step, WORLDS[None])
    distances = world.distances(spots, furthest)
    # You can dig before you get to the middle, but it's still the way to run
    area = [tile for spot in spots for tile in around(spot, AREAS.get(step, 0)) if not world.map.is_solid(tile)] if step in AREAS else []
    to_dig = world.distances(area, furthest) if area else distances
    routes = {}
    for teleport, landings in LANDINGS.items():
        for landing in landings:
            # Don't go through the Wilderness for a step outside it. The King Black Dragon is, so those routes are already listed
            if wilderness_level(landing) and not any(map(wilderness_level, spots)) and teleport not in before:
                continue
            route = world.route(landing, spots, distances, before.get(teleport, [None, None])[1])
            if route and area:
                route[0] = world.route(landing, spots, to_dig)[0]
            if route and (teleport not in routes or route[0] < routes[teleport][0]):
                routes[teleport] = route + risk(landing, spots)
    return routes


def choose(measured, before, teleports, own):
    """The teleports a step lists: the ones it had, the tag's own, and any others that are fast enough."""
    total = {name: route[0] + teleports[name]["ticks"] for name, route in measured.items()}
    ranked = sorted(total, key=total.get)
    fast = [name for name in ranked if total[name] <= total[ranked[0]] + WITHIN][:MOST]
    return {*before, *fast, *({own} & set(measured))}


def new_routes(measured, before, by_hand, teleports, own):
    """The routes with the new measurements, and the routes that couldn't be measured."""
    result, lost = {}, []
    for step in sorted({*before, *measured, *by_hand}):
        old, new, fixed = before.get(step, {}), measured.get(step, {}), by_hand.get(step, {})
        routes = {}
        for name in choose(new, old, teleports, own.get(step)) | set(fixed) if new else {*old, *fixed}:
            if name not in fixed and name not in new:
                lost.append((step, name))
            routes[name] = fixed.get(name) or new.get(name) or old[name]
        result[step] = routes
    return result, lost


def read_routes_by_tier():
    files = [json.loads((DATA / f"routes/{tier}.json").read_text(encoding="utf-8")) for tier in TIERS]
    return {tier: {int(step): routes for step, routes in file.items()} for tier, file in zip(TIERS, files)}


def read_routes():
    """Every tier's routes together, by step."""
    return {step: routes for tier in read_routes_by_tier().values() for step, routes in tier.items()}


def write_routes(routes):
    for tier in TIERS:
        steps = sorted(tag["id"] for tag in json.loads((ROOT / f"tags/{tier}/details.json").read_text(encoding="utf-8")))
        text = json.dumps({step: routes[step] for step in steps if step in routes})
        (DATA / f"routes/{tier}.json").write_text(text, encoding="utf-8", newline="\n")
    # This also puts each route on its own line
    run("sort_routes.mjs")


# ---- The report --------------------------------------------------------------------------------------------------------


def read_tags():
    return {tag["id"]: tag["text"] for tier in TIERS for tag in json.loads((ROOT / f"tags/{tier}/details.json").read_text(encoding="utf-8"))}


def teleport_in(text):
    """The teleport's name in a tag, without the + or the spellbook's number."""
    return re.sub(r"^\+?([1-4] )?", "", text.split(":")[0])


def report(before, after, lost, tags):
    """Lists the changes, starting with the routes that tags use."""
    changes = []
    for step, routes in after.items():
        text = tags.get(step, "")
        for name, route in routes.items():
            old = before.get(step, {}).get(name)
            if old != route:
                used = teleport_in(text) == name.replace(" tablet", "")
                changes.append((not used, old is not None, step, f"{step} {text} | {name}: {old or 'new'} -> {route}" + (" (the tag uses this)" if used else "")))
    for *_, line in sorted(changes):
        print(line)
    for step, name in lost:
        print(f"{step} {tags.get(step, '')} | {name}: the map has no way there any more, so it keeps its old time. If it's right, add it to set_by_hand.yml")
    timed = sum(before.get(step, {}).get(name, [None])[0] != route[0] for step, routes in after.items() for name, route in routes.items())
    print(f"{sum(map(len, after.values()))} routes, {len(changes)} changed: {timed} have a new time, and the rest only another direction or distance.")
    return timed


def takes(name, run, teleport, tier):
    """How long a teleport and its run take, with the Spellbook Swap if the tier isn't on that spellbook. None if it can't be cast."""
    ticks = run + teleport["ticks"]
    if teleport["uses"] != "Spell":
        return ticks
    book = next(book for book, (first, last) in RULES["spellbooks"].items() if first <= RULES["spells"][name] <= last)
    if book == RULES["spellbook"][tier]:
        return ticks
    # Spellbook Swap is on the Lunar spellbook
    return None if RULES["spellbook"][tier] == 1 else ticks + RULES["costs"]["spellbook_swap"]


def tag_time(own, routes, teleports, tier):
    """How long a tag's own teleport takes to its step, or None if it has no route. A tag says the same for a tablet as for its spell."""
    times = [takes(name, routes[name][0], teleports[name], tier) for name in (own, f"{own} tablet") if name in routes]
    return next((ticks for ticks in times if ticks is not None), None)


def report_networks(before, measured, fixed, now, teleports, tags, tier_of):
    """Lists where a network makes a teleport faster than what the tag uses now. You might not have the teleport in that tier."""
    for step, routes in measured.items():
        # The ones set by hand always win
        total, usual = ({name: ticks for name, route in found.items() if (ticks := takes(name, route[0], teleports[name], tier_of[step])) is not None}
                        for found in ({**routes, **fixed.get(step, {})}, before[step]))
        total = {name: ticks for name, ticks in total.items() if teleports[name]["uses"] not in RULES["limited_teleports"]}
        faster = {name: ticks for name, ticks in total.items() if ticks < min(now[step], usual.get(name, ticks + 1))}
        if faster:
            best = ", ".join(f"{name} {faster[name]}" for name in sorted(faster, key=faster.get)[:5])
            print(f"{step} {tags[step]} takes {now[step]} ticks | with a network: {best}")


def main():
    parser = argparse.ArgumentParser(description="Measures how far each step is from each teleport.")
    parser.add_argument("--write", action="store_true", help="save the changes")
    parser.add_argument("--check", action="store_true", help="fail if a route has a new time")
    parser.add_argument("--networks", action="store_true", help="list the steps where a glider, quetzal, mushtree, minecart or portal is faster")
    options = parser.parse_args()

    by_hand = yaml.safe_load((DATA / "set_by_hand.yml").read_text(encoding="utf-8"))
    teleports = json.loads((DATA / "teleports.json").read_text(encoding="utf-8"))
    before = read_routes()
    tags = read_tags()

    spots, areas = read_spots(clue_details(), download(HOT_COLD))
    moved = {step: [tuple(spot) for spot in places] for entry in by_hand["spots"] for step, places in entry["steps"].items()}
    spots |= moved
    areas = {step: area for step, area in areas.items() if step not in moved}
    # Sherlock's tasks have no location of their own, only his, apart from the ones in set_by_hand.yml
    sherlock = [range(first, last + 1) for first, last in [RULES["sherlock"]["tasks"], *(trip["ids"] for trip in RULES["sherlock"]["trips"])]]
    own = {step: teleport_in(text) for step, text in tags.items() if step in moved or not any(step in steps for steps in sherlock)}
    jobs = [(step, places, before.get(step, {}), own.get(step), None) for step, places in sorted(spots.items()) if places and (step in before or step in own)]

    maps = [download(f"{source}/collision-map.zip", binary=True) for source in (GPS, SHORTEST_PATH)]
    tables = [row for name in CROSSINGS for row in read_table(download(f"{GPS}/transports/{name}.tsv"))]
    landings = {name: [tuple(spot) for spot in teleport["lands"]] for name, teleport in teleports.items() if "lands" in teleport}
    networks = []
    if options.networks:
        tier_of = {step: tier for tier, steps in read_routes_by_tier().items() for step in steps}
        now = {step: ticks for step, routes in before.items() if (ticks := tag_time(own.get(step), routes, teleports, tier_of[step])) is not None}
        # Only faster ways matter, so a run can't be longer than the tag's whole time without the quickest teleport
        quickest = min(teleport["ticks"] for teleport in teleports.values())
        jobs = [(step, *job, 2 * (now[step] - quickest)) for step, *job, _ in jobs if step in now]
        networks = [trip for name in NETWORKS for trip in network_crossings(read_table(download(f"{GPS}/transports/{name}.tsv")))]
    with ProcessPoolExecutor(initializer=prepare, initargs=(maps, tables, by_hand, landings, networks, areas)) as pool:
        measured = dict(pool.map(measure, jobs, chunksize=8))

    fixed = {}
    for entry in by_hand["routes"]:
        for step, routes in entry["steps"].items():
            fixed.setdefault(step, {}).update(routes)
    if options.networks:
        return report_networks(before, measured, fixed, now, teleports, tags, tier_of)
    after, lost = new_routes(measured, before, fixed, teleports, own)
    timed = report(before, after, lost, tags)
    if options.check and timed:
        return "The map or a location changed. Run python scripts/measure_routes.py --write to update them, and check if a tag should change."
    if options.write:
        write_routes(after)
        print("Saved. Run python scripts/compare_unmaxed.py HEAD to see which unmaxed files change.")


if __name__ == "__main__":
    sys.exit(main())
