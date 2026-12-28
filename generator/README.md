# Tag generator

Generates other versions of the tags from the maxed ones, by taking items away and working out what changes. The first is
unmaxed. **The site doesn't use it yet.** For now it only checks that it can recreate `variants/unmaxed` exactly, and that it
agrees with what each setup carries.

```
node generator/run.mjs             lists every difference from variants/unmaxed and the setups
node generator/run.mjs --routes    also shows each new teleport, and the next best one
node generator/run.mjs --setups    also shows what each teleport item saves, in ticks per clue
node generator/run.mjs --page      updates the table of those on the methodology page
node generator/run.mjs --write     writes the generated tags over the current ones
node generator/test.mjs            takes away one teleport item at a time, and looks for broken tags
```

## Files

| File | What it has |
| ---- | ----------- |
| `rules.json` | The rules every version shares, such as what a bank trip costs and which words describe the route |
| `unmaxed.json` | What unmaxed doesn't have, in every tier or only some, what replaces it, and the exceptions |
| `teleports.json` | Each teleport's time, and the items and buttons it highlights |
| `routes.json` | For each step, how far the run is from each teleport |
| `setups.json` | What goes in each setup: free slots, fixed items, combat gear, and how often each step comes up |
| `setup.js` | Works out which teleport items to carry |
| `energy.js` | Works out what a stamina potion saves |
| `settled.json` | Close calls that are already decided, mostly by timing them in game |
| `delays.json` | Routes that use a shortcut, door or transport with no listed time |
| `clicks.json` | Where you click first on each route, to check the directions |
| `why.mjs` | Says which rule or timing decides each step |
| `test.mjs` | Looks for edge cases that unmaxed doesn't have |
| `generate.js` | The generator. It only works on the data it's given, so a browser can run it too |

Each route in `routes.json` is `[run in ticks, way to start running, tiles away]`. Wilderness routes also say `calm` or
`suicide`, for whether hard would risk its normal gear there. Runs are measured on a map, and only to the
entrance of dungeons, islands and locked rooms. The exceptions are 746, which was timed in game, and some that the map gets
wrong: 13, 2837, 3497, 3498, 12100, 19776, 19791, 19798 and 21524. Those are estimates that agree with the order found in game, apart from
19776, which hasn't been timed. The [methodology page](../docs/methodology.md) explains how.

## How a tag is made

1. **The teleport still works:** the tag stays as it is. Only the cape changes, and the `+` if the item is now banked.
2. **Another teleport goes to the same place:** it's swapped, such as `MAX C` for `CON 3`.
3. **Neither:** the fastest teleport you still have is used, from the items in that version's bank tag. Words about the step
   stay, words about the route go, and the direction is worked out again.

## How a setup is chosen

Every tier is checked, for both maxed and unmaxed.

| Part | Where it comes from |
| ---- | ------------------- |
| Free slots, fixed items and combat gear | Listed by hand in `setups.json`. Fixed items are the clue, spade, rune pouch, runes, potion and weapon switches. Easy and medium also carry a reward casket, as they rarely bank |
| Items a step needs, such as the sled | Read from the tags |
| Teleport items | Chosen to fill the slots that are left |

A teleport item is worth the time it saves over the next best option, times how often those steps come up. An item you don't
carry costs a bank trip. That's also what an item saves on a step with no measured route. Trips to Sherlock are counted, and
Falo's steps only save the time to grab the item, as you're already at a bank. One teleport item can be worn for free in each slot that has no combat gear.

The current items stay if the best set saves less than 0.05 ticks per clue. That counts as a tie, and the output says which
items would do just as well. Everything else in the setup needs a reason, or the check fails.

A stamina potion is carried if it saves more than the weakest teleport item. `energy.js` works that out by following run energy
over 20,000 clues, with the assumptions in `setups.json`. The random numbers are seeded, so the result doesn't change between runs.

Beginner has two `empty` slots, as no step needs them free and nothing is worth putting in them. That's checked too: the check fails if
a teleport item would save more than `worthFilling`, which is about 10 seconds an hour. A potion can stay while there are empty slots.

Setups the rules disagree with are listed under `undecided` in `setups.json`, with a reason. They're reported, but don't fail the
check. One that isn't needed any more does.

## Why a step uses its teleport

`why.mjs` works out which rule or timing decides each maxed step, so a criticism of one step can be applied to every step like it:

```
node generator/why.mjs          how many steps each rule decides
node generator/why.mjs 7241     why this step, and every other step decided the same way
node generator/why.mjs doors    every step decided by one rule
```

A close call also counts as unexplained if the faster route has an unknown delay (`delays.json`) and the next one is within 5
ticks. An unknown delay can only make a route slower, so it doesn't matter on the slower side.

The test fails if no rule explains a step. Then either the tag is wrong, a rule is missing, or it needs timing in game.
The answer goes in `settled.json` with the rule it falls under, not as an exception for that step alone.

## Exceptions

Steps the rules get wrong are listed in the version's file, each with a type and a reason:

| Type | Meaning |
| ---- | ------- |
| `needed for the step` | A real exception, as the step needs something specific |
| `undecided` | The rules disagree with the current tag, and nobody has decided which is better |

The aim is to have as few as possible. An exception that isn't needed any more is reported.

## What it depends on

- **Bank tags aren't generated.** It reads this version's bank tags to see what you carry and what you can bank for. Setups are
  worked out and compared, but not written.
- **A step with no measured route** can't get a new teleport. It would say `No route`, though no unmaxed step does. The same goes for
  Sherlock's tasks, as their routes are for going back to him.
