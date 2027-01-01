# Generator

Generates the unmaxed Clue Details, bank tags and setup pages from the maxed ones, by taking items away and working out what changes.
The site build and the checks run it, so the unmaxed files aren't in the repository. To change one, change the maxed file, a
rule or a route.

```
python scripts/generate_unmaxed.py           writes variants/unmaxed, which git ignores
python scripts/generate_unmaxed.py --routes  also shows each new teleport, and the next best one
python scripts/generate_unmaxed.py --test    looks for broken tags and setups, see below
python scripts/generate_unmaxed.py --sort-routes  puts the routes in order, after changing one
python scripts/compare_unmaxed.py <commit>   lists what's different in unmaxed from that commit
```

It needs [Node.js](https://nodejs.org) 20 or later and PyYAML.

## Where things are

The rules, times and routes are in [`scripts/data`](../data/README.md). This folder only has the code:

| Code | What it does |
| ---- | ------------ |
| `make_version.js` | Makes everything for one version, by using the parts below in order. **Start here** |
| `choose_setups.js` | Decides what a setup carries, and where it goes |
| `make_setups.js` | Makes the bank tags and setup pages |
| `make_details.js` | Decides what each tag becomes |
| `teleports.js` | What each teleport highlights, and how long it takes |
| `rules.js` | Questions about the rules that several parts ask, such as which capes a version has |
| `file_formats.js` | Turns the text of a tag, bank tag or setup page into data, and back. It doesn't open or save files |
| `load.mjs` | Opens the rules, times, routes and maxed files, for the two below |
| `build.mjs` | Runs the generator and saves the unmaxed files |
| `test.mjs` | Looks for edge cases that unmaxed doesn't have, and for setups that could be better |

The `.js` files only work on the data they're given, so a browser can run them too. The `.mjs` files need Node.js.

## How a tag is made

1. **Another teleport goes to the same place:** it's swapped, such as `CON 3` for `MAX C`.
2. **The teleport still works:** the tag stays as it is, unless an item that only unmaxed carries is faster. Only the cape changes,
   and it gets a `+` if the item is now banked.
3. **The teleport is gone:** the fastest one left takes over, from the items in unmaxed's bank tag. Words about the step stay,
   words about the way there go, and the direction is worked out again.

A step that needs something extra in unmaxed is listed under `step_needs` in [`tag_rules.yml`](../data/tag_rules.yml), such as the chef's hat for 19853. If the
step used the Max cape itself, the extra item takes its place, such as the Graceful cape for 625.

## How a bank tag and setup are made

Everything stays where it is in maxed, apart from these changes:

1. **The Construction cape** takes the Max cape's place. On suicide steps, it's the diary cape.
2. **The least used item** is left out, for the one that saves the most ticks per clue. `ranking` in `tag_rules.yml` has how often
   each step comes up. If items save the same, the ones listed under `other_use` stay. `always_carried` items stay whatever they
   save, each with a reason.
3. **The new item goes** where similar items stay together, from `groups`. If there are several ways, it's the one that moves
   the fewest items out of a spot they have in other tiers, then the one that moves the fewest items at all. That can take a chain: another item takes the empty slot, so the new
   one can go next to its group.
4. **Items to bank for** fill the first empty slots of the extras, or go at the end: the capes in `also_banks`, the items in
   `step_needs`, and the item that was left out if a tag still uses it. If that fills the empty row above the next part,
   everything below moves down a row. `also_banks_wilderness` is the same, but next to the Wilderness items.

Beginner only gets the Construction cape, as it has slots to spare.

## When it stops

- **A step with no measured route** can't get a new teleport, so the build fails and says which one. The same goes for Sherlock's
  tasks, as their routes are for going back to him. Add the route to that tier's file in `data/routes`.
- **A step that says a direction,** such as `ne dig`, stops the build too if its new route has `null` for it. Add the direction to
  that tier's file in `data/routes`.
- **A name that isn't in `setup_items`** stops the build too.

`--test` also fails in these cases, so the checks on a pull request do:

- **A tag would break without an item.** It takes away one teleport item at a time and looks for mistakes, such as a tag that still
  highlights it. That finds problems before a setup changes.
- **Another teleport looks faster** than the one a maxed tag uses, or just as fast without a tab change. If the tag is right, add the
  step to `slower_on_purpose` in `tag_rules.yml` with the reason. A step with no measured
  route can't be compared. **Sherlock's steps are left out,** as the Clue Details plugin only has where he stands
  and not where the task is, so their routes go to him.
- **A minigame teleport saves less than its cooldown costs,** or a step without one would save more than that. With `--list`, it shows
  the numbers for each tier. They depend on `pace` in `tag_rules.yml`. It also says if another
  dock would save more than one of the boats, but that doesn't fail, as it depends on which tiers you do and moving a boat takes time.
- **A setup could be better,** maxed or unmaxed, because another item would save more.
- **A skill cape would give a faster route,** but isn't in the bank tag.
