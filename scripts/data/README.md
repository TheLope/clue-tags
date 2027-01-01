# Data

Everything the checks and the generator go by. These are the files to edit when a rule, a time or a route changes.

| File | What's in it |
| ---- | ------------ |
| `tag_rules.yml` | Every rule, id, cost and exception, and what unmaxed does without. The checks and the generator both use it |
| `teleports.json` | Each teleport's time, and where it lands |
| `routes` | How far each step is from each teleport, with a file per tier. `measure_routes.py` writes them |
| `set_by_hand.yml` | What the maps get wrong or don't have |

## The routes

The files in `routes` have one route per line, under the step it goes to. The fastest is first, counting the teleport and the run, so
it's normally the one the maxed tag uses. Minigames and boats are listed for every step too, but they're limited, so the generator
only uses one if the maxed tag does. Teleports that land in the same place, such as `SKIL 5` and `BOX I`, each have their own
line. `--test` fails if those are different, or if the order is wrong.

Each route is `[run in ticks, way to start running, tiles away]`. Wilderness routes also say `risk` or `suicide`. In hard, `risk`
means you keep your normal gear on, and `suicide` means you degear first. Elite and master degear either way.

`null` means there's no direction or distance, such as when you land next to the step, or need a boat. The time is always there.

Runs are measured on a map, and some only to the entrance of a dungeon, island or locked room. The ones that were timed in game or
needed another source are in `set_by_hand.yml`, each with the reason. The [methodology page](../../docs/methodology.md) explains how.

## Where the data comes from

The maps and crossings are from the [Shortest Path](https://github.com/Skretzo/shortest-path) plugin (Copyright 2021, Runemoro, Skretzo and the
Shortest Path contributors) and the [GPS](https://github.com/PauloAguiar/runelite-gps-plugin) plugin that builds on it, both under the BSD 2-Clause
licence. Step locations are from [Clue Details](https://github.com/Zoinkwiz/clue-details), and the Hot Cold ones from
[RuneLite](https://github.com/runelite/runelite). If you add a source, credit it here and on the [home page](../../docs/index.md#credit).

## Updating the times and routes

```
python scripts/measure_routes.py          lists the routes that would change, starting with the ones tags use
python scripts/measure_routes.py --write  also saves them in routes
python scripts/measure_routes.py --networks  lists the steps where a glider, quetzal, mushtree, minecart or portal is faster
```

It takes about 2 minutes, and measures every route again on the newest maps from the [GPS](https://github.com/PauloAguiar/runelite-gps-plugin)
and [Shortest Path](https://github.com/Skretzo/shortest-path) plugins, with the step locations from Clue Details. `lib/game_map.py` finds the
way. It runs once a month, and fails if a route has a new time, so you know to look. Run it yourself after a game update that changes how you get
around. Networks aren't used by themselves, as a tag has to say which stop to pick.

| What changed | What to do |
| ------------ | ---------- |
| A maxed tag or setup | Usually nothing. The checks fail if a route or direction that unmaxed needs is missing |
| A new clue step, or the map | Run it |
| A new teleport | Add it to `teleports.json`, with its time and where it `lands`, then run it |
| A door, shortcut or boat is slower than the map says | Add its time to `crossings` in `set_by_hand.yml`, then run it |
| A door, ladder or cart is missing from the map | Add it to `links`, or measure to the way in with `spots`, both in `set_by_hand.yml` |
| The map gets one route wrong, or can't do it | Add it to `routes` in `set_by_hand.yml` with the reason, then run it |

`set_by_hand.yml` always wins over the map, so measuring again can't undo what was timed in game.

To time one in game, count in ticks of 0.6 seconds:

- **A teleport** is from the first click until you land, including any menus.
- **A run** is from landing until you arrive at the step. The direction is where you click first, not where the step is.

Then run `python scripts/compare_unmaxed.py HEAD` to see which unmaxed files change. Maxed tags aren't generated, so compare those by hand.

## When the monthly checks find something

`check_game_data.py` and `measure_routes.py --check` run on the 1st of each month. If one fails, it opens an issue with what it found, or
adds a comment if that issue is still open. Nothing on the site changes until someone fixes it, then closes the issue.

| What it found | What to do |
| ------------- | ---------- |
| A new or removed clue step | Add or remove its tag, and change the number in `steps` in `tag_rules.yml` |
| A button with another id | Change it in `tag_rules.yml`, and in the tags that highlight it |
| An item, emote, dig or setup that doesn't match | Fix the tag, bank tag or setup page it names |
| A route with a new time | Run `measure_routes.py --write`. Unmaxed updates itself. `generate_unmaxed.py --test` says if a maxed tag should change |
| It couldn't download something, or stopped with an error | Run it again. If it still fails, a source has moved or changed |
