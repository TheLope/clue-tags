---
title: Hard Bank Tags
icon: clue/hard
---

{{ bank('hard') }}

## Notes
- Wilderness friendly: **READ BELOW**
    - Ensure the following items are [locked](https://oldschool.runescape.wiki/w/Trouver_parchment): Infernal cape, Divine rune pouch and Fighter torso
    - Ensure the **Protect Item** prayer is enabled. It saves the **Crimson kisten**, your 4th most valuable item. You always keep the top three, as long as you aren't skulled: the Torva full helm, Ultor ring and Amulet of rancour
    - **Significant items lost in the event of a PK death**:
        - **Master scroll book**: Only keep a small amount of teleport scrolls inside you're comfortable risking (30-50 ea)
        - **Runes in the Divine rune pouch**: Locking protects the pouch, but not the runes in it
        - **Blood, Aether and Death runes**: The full stacks are worth more than the Aranea boots, so only bring as many as you're comfortable risking
        - **Pharaoh's sceptre** and **Aranea boots**
    - To risk less, see *Gear* below
- Depends on Special Attack for fights
    - Always use the pool when a route goes through your house
    - Saradomin wizard/Double agent: Restore at your house first if below 50%
    - Zamorak wizard: Fight without restoring
- **Divine super combat**: Drink a dose before a fight if it isn't active
- **Vengeance**: Cast it after your last teleport, as entering your house removes it. Don't use a protection prayer until it triggers
- **Run energy**: When you're low, cast Vile Vigour with a Spellbook Swap. It turns prayer into run energy, and you can cast it while running

??? info "Fighting tips"
    - **Thrall**: Optional. Cast Spellbook Swap while running to a fight, then Resurrect Greater Ghost. You already carry everything it needs
    - **Suicide steps**: Don't use the Webweaver bow's special attack. Dying doesn't restore Special Attack, so save it for your next normal fight
        - Cast Vengeance with 1 Blighted vengeance sack before the fight, and don't use a protection prayer until it triggers

??? info "Steps with special instructions"
    | Tag | What to do |
    |-|-|
    | `ALQ: -naked Panic` | Bank what you're wearing first, but bring your fight gear in your inventory, as a Double agent attacks after the emote |
    | `LUMBER: -entrana` | Do it after your other `-` steps. Skill and diary capes aren't allowed on Entrana, so you leave with the Ring of dueling to the bank at Castle Wars{% if variant == "maxed" %}. If you still have other clues at the Crafting Guild, a Skills necklace and a brown or golden apron are faster{% endif %} |
    | `1 SEER: sw bookcase` | Search the bookcase in the house for a Battered key, then use it on the workshop's wall. It also gives you a Slashed book if you don't have one, so keep 2 slots free |
    | `+DRAK 3: Daer` | Needs the Slepe teleport on Drakan's medallion, unlocked with a [Slepey tablet](https://oldschool.runescape.wiki/w/Slepey_tablet) from Phosani's Nightmare. It lands inside the Sisterhood Sanctuary. Without it, use the Spider cave scroll and run southeast |

### Gear
- **Crimson kisten** (with Zeal) > Dragon claws
- **Lightbearer**: Faster, but not worth the risk. Wearing it between fights and swapping to the Ultor ring for them saves about 1.1 ticks per clue, but it would be your 5th most valuable item, so a PKer always takes it
- **Lower risk options**:
    - **Amulet of strength and Ferocious gloves** instead of the Amulet of rancour and Barrows gloves. The Crimson kisten is then kept without Protect Item, which saves the Ferocious gloves instead. The kisten's max hit is the same
    - **Dragon boots** instead of the Aranea boots. They have the same Strength bonus, but you'll need to cut the web in {% if variant == "unmaxed" %}`CON 9: climb dungeon`{% else %}`MAX I: climb dungeon`{% endif %}

### Free slots
{%- if variant == "unmaxed" %}
- **Need a 5th free slot?** Drop the Camulet
{%- else %}
- **Need a 5th free slot?** Drop the Ring of dueling. It's cheap, and easy to replace the next time you bank
{%- endif %}
- **Steps that need all 4 slots**: `PHAR 1: Dance`, {% if variant == "unmaxed" %}`BOX 2: se Jig`{% else %}`DUEL 2: se Jig`{% endif %}, `WATSON: Salute`, `ALP: up Bow` and `GLORY 2: Salute`. Bank anything left from an earlier step first
- Book of the Dead is only used for 1 step, so drop it as needed if you don't use thralls
- To reduce inventory space, remove items in this order:
{%- if variant == "maxed" %}
    - **Skills necklace**: Saves about 0.49 ticks per clue
    - **Ring of dueling**: Saves about 0.54 ticks per clue
{%- endif %}
    - **Death runes**: Used for Vengeance, which saves about 0.6 ticks per clue
{%- if variant == "unmaxed" %}
    - **Hunter cape**, **Camulet**, **Pendant of Ates** or **Western banner**: Each saves about 0.6 ticks per clue
{%- else %}
    - **Camulet**, **Pendant of Ates** or **Western banner**: Each saves about 0.6 ticks per clue
{%- endif %}
