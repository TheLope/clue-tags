# Tag generator

Generates other versions of the tags from the maxed ones, by taking items away and working out what changes. The first is
unmaxed. **The site doesn't use it yet.** For now it only checks that it can recreate `variants/unmaxed` exactly.

```
node generator/run.mjs             lists every difference from variants/unmaxed
node generator/run.mjs --routes    also shows each new teleport, and the next best one
node generator/run.mjs --write     writes the generated tags over the current ones
```

## Files

| File | What it has |
| ---- | ----------- |
| `rules.json` | The rules every version shares, such as what a bank trip costs and which words describe the route |
| `unmaxed.json` | What unmaxed doesn't have, what replaces it, and the exceptions |
| `teleports.json` | Each teleport's time, and the items and buttons it highlights |
| `routes.json` | For each step, how far the run is from each teleport |
| `generate.js` | The generator. It only works on the data it's given, so a browser can run it too |

Each route in `routes.json` is `[run in ticks, way to start running, tiles away]`. Wilderness routes also say `calm` or
`suicide`, for whether hard would risk its normal gear there. Runs are measured on a map, apart from 746, which was timed in
game. The [methodology page](../docs/methodology.md) explains how.

## How a tag is made

1. **The teleport still works:** the tag stays as it is. Only the cape changes, and the `+` if the item is now banked.
2. **Another teleport goes to the same place:** it's swapped, such as `MAX C` for `CON 3`.
3. **Neither:** the fastest teleport you still have is used, from the items in that version's bank tag. Words about the step
   stay, words about the route go, and the direction is worked out again.

## Exceptions

Steps the rules get wrong are listed in the version's file, each with a type and a reason:

| Type | Meaning |
| ---- | ------- |
| `needed for the step` | A real exception, as the step needs something specific |
| `undecided` | The rules disagree with the current tag, and nobody has decided which is better |

The aim is to have as few as possible. An exception that isn't needed any more is reported.

## What it depends on

- **Setups and bank tags aren't generated.** It reads this version's bank tags to see what you carry and what you can bank for.
- **A step with no measured route** can't get a new teleport. It would say `No route`, though no unmaxed step does.
