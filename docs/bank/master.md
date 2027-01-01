---
title: Master Bank Tags
icon: clue/master
---

{{ bank('master') }}

## Notes
- Degear and suicide all wildy steps
    - **KBD lair, Death Altar and Soul Altar**: Degear, but don't suicide, as these fights aren't in the Wilderness. What to bring is in *Steps with special instructions*
- For Hot Cold steps, use the [Hot Cold Helper](https://runelite.net/plugin-hub/show/hot-cold-helper) plugin
    - Follow its *Move* hints when they're green or amber, before trying another teleport
    - Turn off its Standard, Ancient and Arceuus teleports, as those need a Spellbook Swap
    - **Ring of dueling and Icy basalt**: Only for narrowing down which wildy step it is. Check the Strange device at Ferox Enclave first, then at Weiss if it reads cold or very cold
- **Special Attack**: Restore at your house pool before a fight if you're below 50%, or below 40 Hitpoints. Otherwise only use the pool if you're already passing through your house
- **Divine super combat**: Drink a dose before a fight if it isn't active
- **Vengeance**: Cast it after your last teleport, as entering your house removes it
- **Ancient Wizards**: Turn on Protect from Melee as soon as Vengeance triggers. The melee wizard can hit 36, and it's the biggest risk of dying in master
- **Extended stamina potion**: Drink a dose when you're below about 60% run energy. If you run out, cast Vile Vigour with a Spellbook Swap, which turns prayer into run energy and can be cast while running
- **Master scroll book**: Set Zul-Andra as the default teleport, so it's the left click. If your saved triple step uses the Key master or Watson scroll, set that one instead
{%- if variant == "unmaxed" %}
- **Hunter cape**: `HUNT 2` only works 5 times per day, so you're unlikely to run out under about 50 masters a day. If you do, use the Revenant cave scroll
{%- else %}
- **Max cape Hunter teleports**: `MAX 6` and `MAX 7` share 5 teleports per day, so you're unlikely to run out under about 35 masters a day. If you do, use the Feldip hills scroll for `MAX 6` (`AKS` for Rantz) and the Revenant cave scroll for `MAX 7`
{%- endif %}

??? info "Fighting tips"
    - **Lightbearer**: Wear it between fights, and swap to the Ultor ring just before your first attack. Taking it off resets progress towards your next 10% Special Attack
    - **Obligator**: Use Smash (3 ticks, compared to 4 for the mace), then Thrust (5 ticks) to finish at about 30 HP or less
    - **Inquisitor's mace**: Equip the defender with it, and leave both on between fights. That frees a 5th slot between fights, but keep it clear before one, as the defender goes there when you equip the Crimson kisten
        - Optionally bring **Osmumten's fang** along with the mace, to finish at about 30 HP or less
    - **Thrall**: Optional. Cast Spellbook Swap while running to a fight, then Resurrect Greater Ghost. You already carry everything it needs
        - **Death Charge** works the same way and restores 15% Special Attack on the kill, but a thrall saves more time. Each Spellbook Swap only gives you one spell
    - **Suicide steps**: Don't use the Webweaver bow's special attack. Dying doesn't restore Special Attack, so save it for your next normal fight
        - Cast Vengeance with 1 Blighted vengeance sack before the fight, and don't use a protection prayer until it triggers
    - **Surge potion**: Optional. You have to make them yourself, so it's only worth it if you don't drop a teleport item for it. Drink it at 75% Special Attack or less while travelling
    - **Chugging barrel** (mains): Holds the Divine super combat, Extended stamina and Surge potions in one slot. It only works next to a bank, so drink it whenever you bank and one of them is running out

??? info "Steps with special instructions"
    | Tag | What to do |
    |-|-|
    | `GHOR: -kbd Dance`<br>`DIA E: -death Flap`<br>`DIA E: -soul Spin` | Degear, but don't suicide. Bring Zorya's tome (or the Toxic blowpipe), an Occult necklace and a Forgotten brew(1). Avoid the Webweaver bow, as the ether stays loaded if you don't die, which makes banking for the next suicide step inconsistent |
    | `LUMBER: -entrana Cheer` | Do it after your other `-` steps. Skill and diary capes aren't allowed on Entrana, so you leave with the Ring of dueling to the bank at Castle Wars{% if variant == "maxed" %}. If you still have other clues at the Crafting Guild, a Skills necklace and a brown or golden apron are faster{% endif %}.<br>For the fight, bring at least 30 dart tips and feathers, and make the Dragon darts there. Wear the Necklace of rupture, Venator ring and Book of Law with the black dragonhide |
    | `HILT: mage` | Kill the **Saradomin** mage by the rope, just east of where you land. It only counts if you're wearing an item of the same god, and the Holy blessing does |
    | `HILT: gwd Kiss` | Needs a Zamorak item. Inquisitor's armour counts, otherwise bank for one |
    | `DIA D: Zamorak` | Take the Holy blessing off first, as the Mage of Zamorak won't talk to you with a Saradomin item on |
    | `MUSIC: defender` | If you use a hilt, bank for a Dragon or Avernic defender |
    | `TB: island dig` | Use Protect from Melee, or the Cave horrors hit you for about 10 each time |
    | `+SAIL 4: gp 6 dtooth n dig`<br>`+SAIL 4: gp 6 dtooth s dig` | Wear the Morytania legs to talk to the ghost captain. A Ghostspeak amulet also works |
    | `DKS: +penguin dig` | Take off your weapon, shield and cape, or you can't wear the Clockwork suit |
    | `DIA 9: Cry` | Turn off Auto Retaliate before the emote, or you throw your Toktz-xil-ul at the Double agent |
    | `+SLAY 2: up ring` | Viggora is in one of three places, which is always the same for your account. The tag is for the Slayer Tower, and the others aren't worth doing |
    | `1 ARDY: +Wizard`<br>`1 VARR: +ZGS Angry` | Mains can grab an Ardougne or Varrock teleport tablet along with the items, to skip the Spellbook Swap |
    | Sherlock: anti-venom | Needs 20 of Zulrah's scales for a 4 dose Antidote++ |

### Gear
- **Obligator** > **Inquisitor's mace** (close alternative) > (Use Oathplate chest, Torva helm and legs if no mace) Blade of saeldor > Ghrazi rapier > Abyssal tentacle
- **Crimson kisten** > (Use Oathplate chest, Torva helm and legs if no kisten) Dragon claws
- **Hilt**: If you do not have Master or Grandmaster CAs, take a hilt in your inventory. In Clue Details, use *Replace item* to swap the defender for your hilt

### Free slots
- To reduce inventory space, remove items as needed:
{%- if variant == "unmaxed" %}
    - **Skills necklace**: Saves about 0.8 ticks per clue
{%- else %}
    - **Morytania legs**: Saves about 0.8 ticks per clue
{%- endif %}
    - **Extended stamina potion**: Saves about 1 tick per clue
    - **Death runes**: Used for Vengeance, which saves about 2 ticks per clue

### Cryptic clues
- Items assume the use of the ["3-stepping" method](https://discord.com/channels/922245627092541450/1233850882156789881/1235639466828234814). *See footer for Discord invite*
- **Combat bracelet**: Replace as needed for your cryptic clue.
-  ??? info "Fastest cryptic steps"
    | Step                   | Ticks | Slots | Items/Notes                                                              | Clue Details ID |
    | ---------------------- | ----- | ----- | ------------------------------------------------------------------------ | --------------- |
    | Key Master             | 7     | 0     | Key master teleport (Master scroll book)                                 | 564             |
    | Ghommal                | 9     | 1     | Combat bracelet                                                          | 557             |
    | Abbot Langley          | 15    | 2     | Combat bracelet & Ancient staff                                          | 547             |
    | Logosia                | 23    | 1     | Arceuus library teleport (tablet)                                        | 569             |
    | Biblia                 | 22    | 0     | Travel from Logosia                                                      | 551             |
    | Juna                   | 15    | 2     | Games necklace. Staff of balance as melee weapon, guthix blessing & book | 560             |
    | Lovada                 | 24    | 0     | Xeric's talisman                                                         | 568             |
    | Shilo Village          | 26    | 1     | Karamja gloves                                                           | 571             |
    | Shilo Village          | ~31   | 0     | Diary cape                                                               | 571             |
    | Mage of Zamorak        | 32    | 0     | Diary cape. Full Inquisitor's                                            | 575             |
    | Entrana                | 33    | 0     | Spirit tree                                                              | 548             |
    | Rogues Den             | 31    | 1     | Games necklace                                                           | 556             |
    | Rogues Den             | ~34   | 0     | Travel from Ghommal                                                      | 556             |
    | Prifddinas             | 34    | 0     | Eternal teleport crystal                                                 | 555             |
    | Biblia                 | 33    | 0     | Arceuus library teleport (tablet)                                        | 551             |
    | Viggora                | 33    | 2     | Slayer ring. Only if slayer tower. Morytania legs 4 and Ring of Shadows  | 550             |
    | Wizard Cromperty       | 26    | 2     | Purging staff & Ancestral top. Equip hand, neck, shield, head, leg slots | 544             |
    | Ewesey                 | 37    | 0     | Watson teleport (Master scroll book)                                     | 573             |
    | Sir Vyvin              | 32    | 2     | Diary cape. White Knight armour                                          | 561             |
    | Robin                  | 28    | 3     | Ectophial. Bowfa & Masori body, equip Glory and Combat bracelet          | 567             |
    | Saradomin's Encampment | 43    | 0     | Hilt. 35 ticks from crossbow                                             | 563             |
    | Varrock Museum         | 44    | 0     | Diary cape                                                               | 574             |
    | GWD crossbow           | 46    | 0     | Hilt                                                                     | 546             |
    | Demonic Ruins          | 34    | N/A   | Annakarl. Death abuse                                                    | 566             |
    - `Slots` indicates required inventory slots in addition to the recommended gear. Recommended gear assumes 1 slot being used for Combat bracelet
