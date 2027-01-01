---
title: Easy Bank Tags
icon: clue/easy
---

{{ bank('easy') }}

## Notes
- **Master scroll book**: Keep Lumberyard and Digsite scrolls in it, and set Lumberyard as the default teleport so it's the left click. If you mix tiers, leave it on Zul-Andra instead
- **Run energy**: Use the Explorer's ring when you're low. It fully restores your energy 3 times a day
- To reduce inventory space, remove items in this order:
    - **Extended stamina potion**: Only needed for about 100 or more easies in a day, at 60 per hour
{%- if variant == "unmaxed" %}
    - **Sailors' amulet**: Saves about 0.2 ticks per clue
{%- else %}
    - **Kharyrll teleport**: Saves about 0.14 ticks per clue
{%- endif %}
    - **Music cape**: Saves about 0.2 ticks per clue
    - **Disk of Returning**: Only used for the Dwarven Mine chest step (`SKIL 2: disk chest`), so bank for it instead
