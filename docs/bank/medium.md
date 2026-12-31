---
title: Medium Bank Tags
icon: clue/medium
---

{{ bank('medium') }}

## Notes
- **Run energy**: Drink the Extended stamina potion when you're below about 60%. If it runs out, cast Vile Vigour with a Spellbook Swap. It turns prayer into run energy, and you can cast it while running
- To reduce inventory space, remove items in this order:
{%- if variant == "unmaxed" %}
    - **Kharyrll teleport**: Saves about 0.36 ticks per clue
    - **Hunter cape**: Saves about 0.39 ticks per clue
    - **Quest point cape**: Saves about 0.43 ticks per clue
{%- else %}
    - **Steel key ring**: Only used for the Desert Mining Camp step (`MAX D: camp`), so bank for it instead
    - **Skills necklace**: Saves about 0.29 ticks per clue
    - **Kharyrll teleport**: Saves about 0.36 ticks per clue
{%- endif %}
