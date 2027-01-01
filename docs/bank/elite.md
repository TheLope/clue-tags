---
title: Elite Bank Tags
icon: clue/elite
---

{{ bank('elite') }}

## Notes
- **Special Attack**: Use one special attack per fight, and save the other 50% for the next one
    - Use a second if the target still has about 40 HP or more after your three fast hits
{%- if variant == "unmaxed" %}
    - **Below 50%**: Just fight, as restoring takes longer than it saves
{%- else %}
    - **Below 50%**: Restore at Nardah with the Desert amulet before a guard fight
{%- endif %}
- **Saturated heart**: Use it before a fight if it isn't active
- **Master scroll book**: Set Zul-Andra as the default teleport, the same as master. No scroll is used much more than the others in elite
- **Run energy**: When you're low, cast Vile Vigour with a Spellbook Swap. It turns prayer into run energy, and you can cast it while running

??? info "Fighting tips"
    - **Lightbearer**: Leave it on for fights too. Only wear the Ring of shadows to enter the Shadow Dungeon
    - **Thrall**: Optional. Cast Spellbook Swap while running to a fight, then Resurrect Greater Ghost. You already carry everything it needs
    - **Suicide steps**: For guard fights at 50% Special Attack or more, bring Zorya's tome instead of the Webweaver bow, and use the Saturated heart before degearing
        - Cast Vengeance with 1 Blighted vengeance sack before the fight, and don't use a protection prayer until it triggers

??? info "Steps with special instructions"
    | Tag | What to do |
    |-|-|
    | `KHAZ: +dive dig` | You can only dive if you weigh less than 28 kg and don't have a pet out. The setup weighs about 32 kg, so swap the Morytania legs for the Ancestral robe bottom when you get the Medallion of the Deep. Pick up 5 rocks before you enter the cave |
    | `TB: island dig` | Use Protect from Melee, or the Cave horrors hit you for about 10 each time |
    | `1 CIV: +sun Bow` | Mains can grab a Civitas illa Fortis teleport tablet along with the outfit, to skip the Spellbook Swap |
    | Sherlock | Bring 3 Green dragon leather, 3 Mithril bars, 4 Lovakite bars or 3 Watermelon seeds |

### Free slots
- To reduce inventory space, remove items in this order:
{%- if variant == "maxed" %}
    - **Desert amulet**: Saves about 0.48 ticks per clue, and it's also how you restore Special Attack
{%- endif %}
    - **Digsite pendant**, **Quetzal whistle** or **Sled**: Each saves about 1 tick per clue
    - **Pharaoh's sceptre** or **Ring of wealth**: Each saves about 1.2 ticks per clue
