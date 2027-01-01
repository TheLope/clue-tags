---
title: Hard Bank Tags
icon: clue/hard
---

{{ bank('hard') }}

## Notes
- Wilderness friendly: **READ BELOW**
    - Ensure the following items are [locked](https://oldschool.runescape.wiki/w/Trouver_parchment): Infernal cape, Divine rune pouch and Fighter torso
    - Ensure Protect Item prayer is enabled
    - **Significant items lost in the event of a PK death**:
        - **Master scroll book**: Only keep a small amount of teleport scrolls inside you're comfortable risking (30-50 ea)
        - **Runes in the Divine rune pouch**: Locking protects the pouch, but not the runes in it
- For increased max hit of 89 and **additional risk**, substitute Ferocious gloves and Obsidian platelegs
- **Crimson kisten** (with Zeal) > Dragon claws
- Depends on Special Attack for fights
    - Restore prior to fights to meet the following:
        - 100% Special Attack for Saradomin wizard/Double agent
        - 50% Special Attack for Zamorak wizard
- **Book of the Dead**: Only used for the dig at the Shayziens' Wall (`BOTD 3: sw dig`), drop as needed
- **Naked emote** (`ALQ: -naked Panic`): Bank what you're wearing first, but bring your fight gear in your inventory, as a Double agent attacks after the emote
- **Entrana** (`LUMBER: -entrana`): Do it after your other `-` steps. You leave with the Ring of dueling to the bank at Castle Wars, as skill and diary capes aren't allowed there{% if variant == "maxed" %}. If you still have other clues at the Crafting Guild, a Skills necklace and a brown or golden apron are faster{% endif %}
- **Elemental Workshop** (`1 SEER: sw bookcase`): Search the bookcase in the house for a Battered key, then use it on the workshop's wall. It also gives you a Slashed book if you don't have one, so keep 2 slots free
- **Run energy**: When you're low, cast Vile Vigour with a Spellbook Swap. It turns prayer into run energy, and you can cast it while running
- To reduce inventory space, remove items in this order:
{%- if variant == "unmaxed" %}
    - **Ring of dueling**: Saves about 0.54 ticks per clue
    - **Hunter cape**, **Camulet**, **Pendant of Ates** or **Western banner**: Each saves about 0.6 ticks per clue
{%- else %}
    - **Ring of dueling** or **Skills necklace**: Each saves about 0.54 ticks per clue
    - **Camulet**, **Pendant of Ates** or **Western banner**: Each saves about 0.6 ticks per clue
{%- endif %}
