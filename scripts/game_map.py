"""The game's map: where you can walk, and how far it is. Only measure_routes.py uses it.

The maps come from two RuneLite plugins, GPS and Shortest Path. A place is always (x, y, floor).
"""

import functools
import heapq
import io
import math
import re
import zipfile
from collections import defaultdict

WAYS = ("e", "ne", "n", "nw", "w", "sw", "s", "se")


class Map:
    """Where you can walk, from the collision map of a RuneLite plugin. Each tile says if you can go north and east from it."""

    def __init__(self, archive, bits):
        self.bits = bits
        with zipfile.ZipFile(io.BytesIO(archive)) as regions:
            self.regions = {tuple(map(int, name.split("_"))): regions.read(name) for name in regions.namelist() if re.fullmatch(r"\d+_\d+", name)}

    def bit(self, x, y, plane, which):
        region = self.regions.get((x >> 6, y >> 6))
        if region is None:
            return False
        index = ((plane * 64 + (y & 63)) * 64 + (x & 63)) * self.bits + which
        return index >> 3 < len(region) and bool(region[index >> 3] >> (index & 7) & 1)

    def north(self, x, y, plane):
        return self.bit(x, y, plane, 0)

    def east(self, x, y, plane):
        return self.bit(x, y, plane, 1)

    @functools.lru_cache(maxsize=None)
    def steps(self, tile):
        """The tiles you can walk to."""
        x, y, p = tile
        north, south, east, west = self.north(x, y, p), self.north(x, y - 1, p), self.east(x, y, p), self.east(x - 1, y, p)
        found = []
        if north:
            found.append((x, y + 1, p))
        if south:
            found.append((x, y - 1, p))
        if east:
            found.append((x + 1, y, p))
        if west:
            found.append((x - 1, y, p))
        if north and east and self.east(x, y + 1, p) and self.north(x + 1, y, p):
            found.append((x + 1, y + 1, p))
        if north and west and self.east(x - 1, y + 1, p) and self.north(x - 1, y, p):
            found.append((x - 1, y + 1, p))
        if south and east and self.east(x, y - 1, p) and self.north(x + 1, y - 1, p):
            found.append((x + 1, y - 1, p))
        if south and west and self.east(x - 1, y - 1, p) and self.north(x - 1, y - 1, p):
            found.append((x - 1, y - 1, p))
        return found

    def is_solid(self, tile):
        return not self.steps(tile)


def around(tile, radius):
    x, y, plane = tile
    return [(x + a, y + b, plane) for a in range(-radius, radius + 1) for b in range(-radius, radius + 1)]


class World:
    def __init__(self, walkable, walls, transports, slow=None):
        """transports are (from, to, tiles). slow is how many extra tiles it takes to step on a tile, such as for a closed door."""
        self.map, self.walls, self.slow = walkable, walls, slow or {}
        self.into = defaultdict(list)
        for start, end, tiles in transports:
            self.into[end].append((start, tiles))

    def has_wall(self, a, b):
        (x, y, p), (u, v, _) = a, b
        if v != y:
            return self.walls.bit(x, min(y, v), p, 2)
        return self.walls.bit(min(x, u), y, p, 3)

    def where_to_stand(self, spot):
        """On the spot, or next to it if something is in the way, but not on the other side of a wall."""
        if not self.map.is_solid(spot):
            return [spot]
        seen, edge = {spot}, [spot]
        for _ in range(3):
            free, blocked = [], []
            for tile in edge:
                x, y, p = tile
                for beside in ((x, y + 1, p), (x, y - 1, p), (x + 1, y, p), (x - 1, y, p)):
                    if beside in seen or self.has_wall(tile, beside):
                        continue
                    seen.add(beside)
                    (blocked if self.map.is_solid(beside) else free).append(beside)
            if free:
                return free
            edge = blocked
        return next((free for radius in (1, 2, 3) if (free := [tile for tile in around(spot, radius) if not self.map.is_solid(tile)])), [])

    def distances(self, spots, furthest):
        """How many tiles it is to the closest spot, from everywhere around it."""
        found = {tile: 0 for spot in spots for tile in self.where_to_stand(spot)}
        queue = [(0, tile) for tile in found]
        heapq.heapify(queue)
        while queue:
            distance, tile = heapq.heappop(queue)
            if distance > found[tile]:
                continue
            for other, tiles in [(step, 1 + self.slow.get(step, 0)) for step in self.map.steps(tile)] + self.into.get(tile, []):
                total = distance + tiles
                if total <= furthest and total < found.get(other, math.inf):
                    found[other] = total
                    heapq.heappush(queue, (total, other))
        return found

    def first_way(self, start, distances, target, before):
        """Which way to start running. If several are as good, it's the one from before, or the closest to where the step is."""
        length = min(10, max(4, distances[start] // 2))
        seen, edge = {start: 0}, [start]
        for taken in range(1, length + 1):
            edge = [step for tile in edge for step in self.map.steps(tile) if step not in seen and not seen.update({step: taken})]
        lost = {}
        for tile, taken in seen.items():
            if tile in distances and taken >= length - 2 and max(abs(tile[0] - start[0]), abs(tile[1] - start[1])) >= length * 0.6:
                way = compass(start, tile)
                lost[way] = min(lost.get(way, math.inf), distances[tile] + taken - distances[start])
        if not lost:
            return before
        good = [way for way in lost if lost[way] <= min(lost.values()) + 2]
        if before in good:
            return before
        towards = WAYS.index(compass(start, target)) if target else None

        def apart(way):
            if towards is None:
                return 0
            turn = (WAYS.index(way) - towards) % 8
            return min(turn, 8 - turn)

        return min(good, key=lambda way: (apart(way), lost[way]))

    def route(self, landing, spots, distances, before=None):
        """[ticks, way to start running, tiles away], like in generator/routes. before is the way it had until now."""
        start, extra = landing, 0
        if self.map.is_solid(landing):
            # You land on something solid, such as a fairy ring, so step off it first
            options = next((o for radius in (1, 2) if (o := [t for t in around(landing, radius) if not self.map.is_solid(t)])), [])
            options = [tile for tile in options if tile in distances]
            if not options:
                return None
            start, extra = min(options, key=lambda tile: (distances[tile], tile)), 1
        if start not in distances:
            return None
        closest = min(spots, key=lambda spot: math.dist(spot[:2], landing[:2]))
        away = math.dist(closest[:2], landing[:2])
        # Anything further is in a dungeon, which is somewhere else on the map
        near = away < 400
        way = self.first_way(start, distances, closest if near else None, before) if distances[start] >= 6 else None
        return [(distances[start] + extra + 1) // 2, way, round(away) if near else None]


def compass(a, b):
    return WAYS[round(math.degrees(math.atan2(b[1] - a[1], b[0] - a[0])) % 360 / 45) % 8]
