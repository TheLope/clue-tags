# Tag generator

Generates the unmaxed tags, bank tags and setup pages from the maxed ones, by taking items away and working out what changes.
The site build and the checks run it, so the unmaxed files aren't in the repository. To change one, change the maxed file, a
rule or a route.

```
python scripts/generate_unmaxed.py                     writes variants/unmaxed, which git ignores
python scripts/generate_unmaxed.py --routes            also shows each new teleport, and the next best one
python scripts/generate_unmaxed.py --test              takes away one teleport item at a time, and looks for broken tags
python scripts/compare_unmaxed.py <commit>    lists what's different in unmaxed from that commit
```

It needs [Node.js](https://nodejs.org) 20 or later and PyYAML.

## Where things are

| What | Where |
| ---- | ----- |
| Every rule, id and cost, and what unmaxed does without | [`tag_rules.yml`](../tag_rules.yml), which the checks use too |
| Each teleport's time | `teleports.json` |
| How far each step is from each teleport | `routes.json` |

| Code | What it does |
| ---- | ------------ |
| `make_tags.js` | Decides what each tag becomes. **Start here** |
| `make_setups.js` | Makes the bank tags and setup pages |
| `teleports.js` | Works out what each teleport highlights, from its name and the rules |
| `file_formats.js` | Reads and writes tags and bank tags |
| `load.mjs` | Reads the files above, for the two below |
| `build.mjs` | Writes the unmaxed files |
| `test.mjs` | Looks for edge cases that unmaxed doesn't have |

The first four only work on the data they're given, so a browser can run them too.

Each route is `[run in ticks, way to start running, tiles away]`. Wilderness routes also say `risk` or `suicide`. In hard, `risk`
means you keep your normal gear on, and `suicide` means you degear first. Elite and master degear either way.

Runs are measured on a map, and only to the entrance of dungeons, islands and locked rooms. A few are estimates that agree with
the order found in game, as the map gets them wrong: 13, 2837, 3497, 3498, 12100, 19776, 19791, 19798 and 21524. The
[methodology page](../../docs/methodology.md) explains how.

## How a tag is made

1. **Another teleport goes to the same place:** it's swapped, such as `CON 3` for `MAX C`.
2. **The teleport still works:** the tag stays as it is, unless an item that only unmaxed carries is faster. Only the cape changes, and it gets a `+` if the item is now banked.
3. **The teleport is gone:** the fastest one left takes over, from the items in unmaxed's bank tag. Words about the step stay,
   words about the way there go, and the direction is worked out again.

A step that needs something extra in unmaxed is listed under `step_needs` in `tag_rules.yml`, such as the chef's hat for 19853. If the
step used the Max cape itself, the extra item takes its place, such as the Graceful cape for 625.

## How a bank tag and setup are made

Everything stays where it is in maxed, apart from what's listed for unmaxed in `tag_rules.yml`:

1. **The Construction cape** takes the Max cape's place. On suicide steps, it's the diary cape.
2. **`setup_swaps`** says which item takes whose place. Each item takes the place of the one before it, so in elite the Desert
   amulet goes where the medallion was, and the Strength cape where the amulet was. That keeps similar items together.
3. **`also_banks`** lists extra items to bank for. They fill the first empty slots after the setup, or go at the end. If
   that fills the empty row above the next part, everything below moves down a row.
   `also_banks_wilderness` is the same, but next to the Wilderness items.

It stops if an item isn't there to swap, or if its name isn't in `setup_items`.

## What it depends on

- **A step with no measured route** can't get a new teleport, so the build fails and says which one. The same goes for Sherlock's
  tasks, as their routes are for going back to him. Add the route to `routes.json`.
