# Generator

Generates the unmaxed Clue Details from the maxed ones, by taking items away and working out what changes. The site build and the
checks run it, so the unmaxed Clue Details aren't in the repository. To change a tag, change the maxed one, a rule or a route.

```
python scripts/generate_unmaxed.py                     writes variants/unmaxed/tags/*/details.json, which git ignores
python scripts/generate_unmaxed.py --routes            also shows each new teleport, and the next best one
python scripts/generate_unmaxed.py --test              takes away one teleport item at a time, and looks for broken tags
python scripts/generate_unmaxed.py --sort-routes       puts the routes in order, after changing one
python scripts/generate_unmaxed.py --changes <commit>  lists the unmaxed tags that are different from that commit
```

It needs [Node.js](https://nodejs.org) 20 or later and PyYAML.

## Where things are

The rules, times and routes are in [`scripts/data`](../data/README.md). This folder only has the code:

| Code | What it does |
| ---- | ------------ |
| `make_details.js` | Decides what each tag becomes. **Start here** |
| `teleports.js` | Works out what each teleport highlights, from its name and the rules |
| `file_formats.js` | Turns the text of a tag or bank tag into data, and back. It doesn't open or save files |
| `load.mjs` | Opens the rules, times, routes and maxed files, for the two below |
| `build.mjs` | Runs the generator and saves the unmaxed files |
| `test.mjs` | Looks for edge cases that unmaxed doesn't have |

The first three only work on the data they're given, so a browser can run them too.

## How a tag is made

1. **Another teleport goes to the same place:** it's swapped, such as `CON 3` for `MAX C`.
2. **The teleport still works:** the tag stays as it is. Only the cape changes, and it gets a `+` if the item is now banked.
3. **The teleport is gone:** the fastest one left takes over, from the items in unmaxed's bank tag. Words about the step stay,
   words about the way there go, and the direction is worked out again.

A step that needs something extra in unmaxed is listed under `step_needs` in [`tag_rules.yml`](../data/tag_rules.yml), such as the chef's hat for 19853. If the
step used the Max cape itself, the extra item takes its place, such as the Graceful cape for 625.

## What it depends on

- **Bank tags and setups aren't generated.** It reads `variants/unmaxed/tags/*/bank.txt` to see what you carry and what you can bank for.
- **A step with no measured route** can't get a new teleport, so the build fails and says which one. The same goes for Sherlock's
  tasks, as their routes are for going back to him. Add the route to that tier's file in `data/routes`.
- **A step that says a direction,** such as `ne dig`, stops the build too if its new route has `null` for it. Add the direction to
  that tier's file in `data/routes`.
