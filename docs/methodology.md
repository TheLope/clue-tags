---
icon: material/calculator-variant
---

# Methodology

How we choose the teleports, setups and tag text, and what we assume along the way.

The aim is to finish clues as fast as possible, with enough free inventory slots for emote and item steps.

## Giving feedback

The most useful feedback is a number or assumption on this page that doesn't match what you see in game:

- **Your own timing**, with the clue's name or ID, where you started and which teleport you used
- **A faster route**, and whether its item is already in the setup
- **Something we assume that isn't true**, such as a limit or requirement we missed

See the footer for a Discord invite, or open an issue or pull request on [GitHub](https://github.com/TheLope/clue-tags).

## What we assume you have

- The items and gear on that tier's [Bank Tags](bank/index.md) page
- The quests, skills and diaries needed to use them. The Achievement diary cape means every diary is done
- A house with an ornate jewellery box, fairy ring, spirit tree, portal nexus, obelisk, mounted Digsite pendant and ornate rejuvenation pool
- The boats listed in the [FAQ](faq.md#4-boats). Using all 5 needs 91 Sailing
- [Custom Swaps](swaps/index.md) hotkeys, and speedy minigame teleports

The unmaxed version only changes what the Max cape does. It still assumes everything else on this list.

## How a teleport is chosen

The fastest route wins, counted in ticks (0.6 seconds) from the first click to arriving at the step.

- **Items in the setup are free to use.** Anything else adds a bank trip.
- **Ties** go to an item in the inventory over a Spellbook Swap or worn item, as it needs no tab change. Otherwise the current tag stays.
- **Fights:** a route through the house can win a close call, as it passes the pool.
- **Time only:** we don't count clicks or attention, so a slightly slower route you know well can be just as good.

### Teleport times

Measured in game, including any menus:

| Ticks | Teleport |
| ----- | -------- |
| 4     | Jewellery, capes, tablets, spells |
| 5     | Master scroll book, Burning amulet |
| 6     | Boat with the Max cape |
| 7     | Enchanted lyre |
| 8     | Spellbook Swap, then a spell. Ancient spells take 1 more |
| 10    | Quetzal whistle |
| 10    | Bank trip (`+` steps), before the next teleport |
| 13    | House jewellery box, house spirit tree |
| 14    | House obelisk (kept set to 6), house portal nexus |
| 15    | House fairy ring, balloon from the Lumberyard |
| 16    | House Digsite pendant |
| 19    | Royal seed pod, then a glider |
| 21    | Minigame teleport: 19 with speedy teleports, plus 2 for the menu |

### Running

Most runs are measured on a map, not timed in game, so they can be a few ticks out. We time the close ones when we can.

- 2 tiles per tick, and energy never runs out
- Doors are open, unless a closed one would make the chosen route slower
- NPCs are averaged over where they wander, and monsters use the closest spawn
- No coins are carried, so routes with a fare aren't used unless the tag says to bank for it

### Suicide steps

`-` steps don't count a bank trip, as you degear at a bank first. You keep four items on death: the clue, the Enchanted symbol, a cape to teleport away with, and one weapon.

## How steps are weighted

A step that comes up more often is worth more, so savings are given per clue or over an average green log.

| Tier   | Steps per clue | Chance of each step | Clues per green log |
| ------ | -------------- | ------------------- | ------------------- |
| Easy   | 3 | All equal, 1 in 166 | 7,900 |
| Medium | 4 | All equal, 1 in 167 | 2,100 |
| Hard   | 5 | All equal, 1 in 185 | 5,500 |
| Elite  | 6 | All equal, 1 in 139 | 8,100 |
| Master | 7 | Each of the 7 step types is equal, then each step within it | 7,800 |

- **Master types differ a lot in size.** One of the 16 anagrams comes up about 8 times as often as one of the 136 Hot Cold digs.
- **Master cryptic steps** are left out of most comparisons, as they're usually skipped with a saved triple step.
- **Green logs** leave out 3rd age and gilded items. Elite and master are the OSRS Wiki's averages, and the rest are calculated from its drop rates.

That steps are equally likely is an assumption. We haven't found anything that confirms it.

## Limits and upkeep

### Minigame teleports

Minigame teleports share a 20 minute cooldown, so using one can block a better one. We use one when it beats the best alternative, even one you'd bank for, with at most 3 steps per tier.

To check that limit, we worked out how often the cooldown gets in the way when doing one tier back to back, at 60 ticks per step:

| Tier   | Steps | Chance of another during the cooldown | Clues between blocked steps |
| ------ | ----- | ------------------------------------- | --------------------------- |
| Easy   | 3 | 45% | 49 |
| Medium | 2 | 33% | 75 |
| Hard   | 3 | 42% | 35 |
| Elite  | 2 | 38% | 36 |
| Master | 3 | 22% | 98 |

??? note "What each step is worth"

    **Saves** is against the best alternative. **Net gain** also counts the times it blocks another minigame step.

    | Tier   | ID    | Step                 | Saves (ticks) | Net gain per green log |
    | ------ | ----- | -------------------- | ------------- | ---------------------- |
    | Easy   | 19824 | The Face             | 7  | 5 min |
    | Easy   | 2695  | Fish crate           | 5  | 3 min |
    | Easy   | 3496  | Tobias               | 3  | 1 min |
    | Medium | 19736 | Dominic              | 6  | 2 min |
    | Medium | 12061 | Tobias               | 3  | 1 min |
    | Hard   | 19890 | Drunken Dwarf        | 16 | 13 min |
    | Hard   | 3568  | Hamid                | 12 | 9 min |
    | Hard   | 2778  | Gerrant              | 5  | 1 min |
    | Elite  | 12157 | Dominic              | 6  | 12 min |
    | Elite  | 12086 | Island               | 4  | 7 min |
    | Master | 686   | Isle of Souls mine   | About 50 | 23 min |
    | Master | 519   | Island               | 4  | 5 min |
    | Master | 724   | Lakes                | 4  | 1 min |

    None of them lose time at 45, 60 or 80 ticks per step. The closest are Gerrant, the Mos Le'Harmless lakes and Tobias, so skip those if you'd rather keep the cooldown for something else.

### Max cape Hunter teleports

`MAX 6` and `MAX 7` share 5 teleports per day. No other teleport in the tags has a daily limit. Masters use one about every 13 clues, so there's about a 5% chance of needing a 6th at 35 masters a day.

### Boats

You can have 5 boats, so we pick the 5 that save the most. A boat for a single tier is only worth moving if the trip takes less time than it saves.

### Scrolls and charges for irons

Scrolls are treated as free when caskets give more than the tags use:

| Scroll       | Tier   | Used per clue | Received per casket |
| ------------ | ------ | ------------- | ------------------- |
| Lumberyard   | Easy   | 0.05  | 0.07 |
| Lumberyard   | Medium | 0.05  | 0.09 |
| Lumberyard   | Hard   | 0.03  | 0.15 |
| Feldip hills | Medium, unmaxed | 0.05 | 0.09 |
| Feldip hills | Elite  | 0.10  | 0.25 |
| Feldip hills | Master | 0.01 (0.03 unmaxed) | 0.31 |
| Lunar isle   | Master | 0.01  | 0.31 |

- **Key master** scrolls don't come from caskets, so they're costly for irons.
- **Jewellery charges** are treated as free, as you swap them during a normal bank visit.
- **Rings of wealth** have to be recharged at the Fountain of Rune. One trip with 27 rings lasts about 450 hard clues or 1,750 masters.
- **Tablets** take irons longer to make than they save, so tags use Spellbook Swap. Pages mention a tablet for mains where a step already banks.

## Setups

- **Free slots stay the same.** A new item has to replace one that saves less.
- **What an item is worth** is how much it saves over the next best route, times how often its steps come up.
- **Same spot in every tier** where possible, so you don't have to relearn where things are.
- **Worn teleports** are the ones with unlimited charges that are used the least.
- **Optional items** have to be used up on the step or cheap to drop, so they don't hold a slot afterwards.

## Fights

Gear is compared by the average ticks to finish a fight, using the [OSRS Wiki DPS calculator's code](https://github.com/weirdgloop/osrs-dps-calc).

- **Kill times** count from your first attack to the one that kills, so a kill in one attack is 0 ticks.
- **Special Attack** is followed over whole clues, as using it now leaves less for the next fight. It regenerates 10% every 50 ticks, or every 25 with a Lightbearer. Dying doesn't restore it.
- **A separate trip to the house pool** adds 9 ticks. This was timed as "at least 9". If you're already passing through the house, it adds 2–3.
- **Pace** is tested at 45, 60 and 80 ticks per step, including travel and fights. That's about 2 to 4 minutes per hard clue, for someone who knows the tags well.
- **Risk** matters most in hard, where some Wilderness steps are done in normal gear. Four items are protected, so anything else should be cheap.
- **Not included:** projectile travel time, walking to the target, thralls and damage taken.

## Tag text

The [FAQ](faq.md#reading-a-tag) explains how to read a tag. These are the rules for writing one:

- **Order:** the teleport first, then each thing in the order you do it.
- **Capitals:** only for someone you talk to, an emote, or a place in a teleport menu.
- **Length:** a line fits about 50 pixels, or 9–10 letters, before it runs into the item next to the clue. We only shorten it if that hides something you need, or if it runs over by about half a slot and the short form is still clear.
- **Highlights:** only the exact items in the setup, and the buttons you click in order. Menus with their own hotkeys, such as fairy rings, aren't highlighted.

Every pull request is checked by a [script](https://github.com/TheLope/clue-tags/blob/master/scripts/check_tags.py) for things like missing highlights, items missing from the bank tag, and differences between maxed and unmaxed. It can't check whether a route is the fastest.

## Where we're least sure

- **Run times**, as most are measured on a map and not timed
- **How long a step takes**, as only the travel part comes from our routes
- **Whether steps are equally likely**
- **Close calls.** Anything within 2 ticks could go either way, and changing it would barely affect your time
