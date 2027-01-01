// Generates a version of the Clue Details, such as unmaxed, from the maxed ones.
//
// Each tag goes one of three ways, in makeDetails() at the bottom:
//   samePlace  another teleport goes to the same spot, such as CON 3 for MAX C
//   keep       the teleport still works, though its item might be banked now
//   reroute    the teleport is gone, so the fastest one left takes over
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.

import { button, format, parse } from "./file_formats.js";
import { canCast, canHave, hasMaxCape, homeCape as homeCapeOf, isForSherlock, isLimited, isSkillCape } from "./rules.js";
import { inBook, keyOf as keyIn, timeOf } from "./teleports.js";

const COMPASS = /^(ne|nw|se|sw|n|e|s|w)$/;
const NO_ITEM = ["House", "Spell"];
const hasPlus = (words) => words.some((word) => word.startsWith("+"));

/** Puts a + on the first word that isn't a direction. */
function addPlus(words) {
  const at = words.findIndex((word) => !COMPASS.test(word));
  return words.map((word, i) => (i === at ? `+${word}` : word));
}

/**
 * tags       the maxed tags of one tier
 * tier       its name
 * bank       this version's bank tag, from readBank
 * maxedBank  the maxed one
 * version    what this version changes, from versions_change in tag_rules.yml. Maxed is {}
 * rules      tag_rules.yml
 * teleports  from describe in teleports.js
 * routes     every tier in routes, together
 * Returns the new tags, a note on each one that got another teleport, or couldn't, and betterTeleport to compare a tag with.
 */
export function makeDetails({ tags, tier, bank, maxedBank, version, rules, teleports, routes }) {
  const { items, widgets, costs, rewriting } = rules;
  const { without = [], same_place = {}, step_needs = {} } = version;
  const isMissing = (teleport) => without.includes(teleport?.uses);
  const noMaxCape = !hasMaxCape(version);
  const noDiaryCape = without.includes("Achievement diary cape");
  const spellbook = rules.spellbook[tier];
  const notes = [];

  // The cape that takes you home, and the one you leave the Wilderness with
  const homeCape = homeCapeOf(version, rules);
  const leaveCape = noMaxCape && !noDiaryCape ? items.diary_cape : homeCape;

  // What you take on a suicide step, in order. "cape" is the one you leave with
  const kitOrder = rules.suicide_kit.flatMap((group) => (group.includes(items.max_cape) ? ["cape"] : group));
  const inKit = new Set(rules.suicide_kit.flat());
  const packKit = (kit, cape) => kitOrder.flatMap((item) => (item === "cape" ? cape : kit.includes(item) ? [item] : []));

  // The tags show which items are worn, as they highlight the equipment tab
  const notWorn = [items.max_cape, items.spade, ...rules.start_items];
  const worn = new Set(tags.filter((tag) => tag.widgetIds?.some((w) => w.componentId === widgets.equipment_tab)).flatMap((tag) => tag.itemIds ?? []).filter((item) => !notWorn.includes(item)));

  // The Kandarin headgear is for going back to Sherlock, so it isn't shown if you don't have it
  const hidden = Object.values(teleports).filter(isMissing).flatMap((teleport) => (teleport.items ?? []).flat()).filter((item) => rules.start_items.includes(item));

  // ---- Reading a tag -------------------------------------------------------------------------------------------------

  const keyOf = (tag, parts) => keyIn(tag, parts.teleport, teleports);
  const teleportOf = (tag, parts) => inBook(teleports[keyOf(tag, parts)], parts.degear);
  const allItems = (teleport) => [...(teleport?.items ?? []).flat(), ...(teleport?.loose ?? [])];

  /** Whether the step itself needs something from the bank. With a + at the front, that covers its items too. */
  function stepBanks(tag, parts) {
    const notForStep = new Set([...inKit, ...rules.start_items, items.spade, ...allItems(teleportOf(tag, parts))]);
    return hasPlus(parts.words) || (parts.banks && (tag.itemIds ?? []).some((item) => !notForStep.has(item) && bank.all.has(item) && !bank.carried.has(item)));
  }

  // ---- Writing a tag -------------------------------------------------------------------------------------------------

  function write(tag, parts, itemIds, widgetIds, color = tag.color) {
    const made = { id: tag.id, text: format(parts), color };
    const shown = [...new Set(itemIds)].filter((item) => !hidden.includes(item));
    if (shown.length) made.itemIds = shown;
    if (widgetIds.length) made.widgetIds = widgetIds;
    return made;
  }

  /** Items in the order you use them: to start the step, to teleport, for the step, then the spade. */
  function inOrder(teleportItems, others) {
    const start = others.filter((item) => rules.start_items.includes(item));
    const spade = others.filter((item) => item === items.spade);
    return [...start, ...teleportItems, ...others.filter((item) => !start.includes(item) && !spade.includes(item)), ...spade];
  }

  // ---- Another teleport goes to the same place -----------------------------------------------------------------------

  /** Returns nothing if there isn't one. */
  function samePlace(tag, parts) {
    const [, boat] = parts.teleport.match(/^MAX K (.+)$/) ?? [];
    const other = same_place[boat ? "MAX K" : parts.teleport];
    if (!other) return undefined;
    const rest = (tag.itemIds ?? []).filter((item) => item !== items.max_cape);
    const buttons = tag.widgetIds ?? [];

    if (boat) {
      const cast = [widgets.magic_tab, widgets.spellbook_swap, [widgets.swap_menu, 1], rules.spells.BOAT];
      return write(tag, { ...parts, teleport: `${other} ${boat}` }, rest, [...cast.map(button), ...buttons]);
    }
    if (parts.teleport !== "CRAFT") return write(tag, { ...parts, teleport: other }, inOrder([items.construction_cape], rest), buttons);
    // Any bank will do if the step only needs banked items. If it doesn't need any, it's in the Crafting Guild
    const forStep = rest.filter((item) => ![items.spade, items.diary_cape, ...rules.start_items].includes(item));
    if (!forStep.length) return undefined;
    return write(tag, { ...parts, teleport: other }, inOrder(noDiaryCape ? [] : [items.diary_cape], rest.filter((item) => item !== items.diary_cape)), buttons);
  }

  // ---- The teleport still works --------------------------------------------------------------------------------------

  function keep(tag, parts) {
    const itemIds = tag.itemIds ?? [];
    const buttons = tag.widgetIds ?? [];
    parts = bankForStep(tag, parts);
    if (newItemIsFaster(tag, parts)) return reroute(tag, parts);
    if (noMaxCape && itemIds.includes(items.max_cape)) return write(tag, parts, replaceMaxCape(parts, itemIds), buttons);

    const teleport = teleports[keyOf(tag, parts)];
    const nowBanked = teleport?.items && !parts.degear && !parts.banks && parts.hasDirections && carriedOnlyInMaxed(teleport.items.flat());
    if (!nowBanked) return write(tag, parts, itemIds, buttons);
    return worthBankingFor(tag, parts, teleport) ? write(tag, { ...parts, banks: true }, itemIds, buttons) : reroute(tag, parts);
  }

  /** This version can carry something maxed doesn't, such as the Sailors' amulet in easy. Maxed has the capes' teleports too. */
  function newItemIsFaster(tag, parts) {
    if (parts.degear || !parts.hasDirections) return false;
    const found = options(tag, parts);
    const now = found.find((option) => option.key === keyOf(tag, parts));
    const isNew = ({ teleport, itemIds }) => teleport.uses !== "House" && !isSkillCape(teleport.uses, rules) &&
      itemIds.some((item) => bank.carried.has(item)) && !itemIds.some((item) => maxedBank.carried.has(item));
    const best = found.find((option) => !option.suicide && isNew(option));
    return Boolean(now && best) && best === fastest(found) && best.ticks < now.ticks;
  }

  const carriedOnlyInMaxed = (wanted) => wanted.some((item) => maxedBank.carried.has(item)) && !wanted.some((item) => bank.carried.has(item));

  /** The maxed setup can carry something a step needs that this one has to bank for. */
  function bankForStep(tag, parts) {
    if (parts.degear || parts.banks || !parts.hasDirections || hasPlus(parts.words)) return parts;
    const notForStep = new Set([...inKit, ...rules.start_items, ...(teleports[keyOf(tag, parts)]?.items ?? []).flat()]);
    const banked = (tag.itemIds ?? []).some((item) => !notForStep.has(item) && bank.all.has(item) && carriedOnlyInMaxed([item]));
    return banked ? { ...parts, words: addPlus(parts.words) } : parts;
  }

  /** Puts this version's cape where the Max cape was. */
  function replaceMaxCape(parts, itemIds) {
    const rest = itemIds.filter((item) => item !== items.max_cape);
    const fromHouse = teleports[parts.teleport]?.uses === "House" || /^(OBEL|NEX|TREE|BOX) /.test(parts.teleport);
    if (fromHouse && parts.degear) {
      // One cape to reach the house, and another to leave the Wilderness with
      return [items.construction_cape, ...rest.filter((item) => !inKit.has(item)), ...packKit(rest, rest.length > 1 ? [leaveCape] : [])];
    }
    const cape = rest.includes(items.diary_cape) ? [] : [parts.degear ? leaveCape : homeCape];
    const at = itemIds.indexOf(items.max_cape);
    return [...rest.slice(0, at), ...cape, ...rest.slice(at)];
  }

  /** With the bank trip, something you carry can be faster now. */
  function worthBankingFor(tag, parts, teleport) {
    if (!teleport.items.flat().some((item) => bank.all.has(item))) return false;
    const found = options(tag, parts);
    const now = found.find((option) => option.key === keyOf(tag, parts));
    const cost = now?.ticks + (stepBanks(tag, parts) ? 0 : costs.put_away);
    return !now || !found.some((option) => option !== now && !option.extraTrip && option.ticks < cost);
  }

  // ---- The teleport is gone ------------------------------------------------------------------------------------------

  /** Every teleport this version could use for a step, fastest first. Limited ones only count if the tag uses them, or they're of the kind asked for. */
  function options(tag, parts, kind) {
    if (parts.teleport !== "HEAD" && !routes[tag.id]?.[keyOf(tag, parts)] && isForSherlock(tag.id, rules)) return [];
    const notWilderness = rewriting.not_wilderness.some((word) => tag.text.toLowerCase().includes(word));
    const alwaysSuicide = rewriting.always_suicide.includes(tier);
    const forStep = stepBanks(tag, parts);

    return Object.entries(routes[tag.id] ?? {}).flatMap(([key, [run, direction, distance, wilderness]]) => {
      const suicide = !notWilderness && Boolean(parts.degear || wilderness === "suicide" || (wilderness && alwaysSuicide));
      const teleport = inBook(teleports[key], suicide);
      const isAllowed = isLimited(teleport.uses, rules) && (key === keyOf(tag, parts) || teleport.uses === kind);
      const needsItem = !NO_ITEM.includes(teleport.uses) && !isAllowed;
      const itemIds = itemsFor(teleport);
      const time = timeOf(teleport, run, spellbook, costs);

      if (!time || !canCast(key, teleport, (name) => bank.carried.has(rules.setup_items[name]), rules)) return [];
      if (!canHave(teleport.uses, version, rules) || (needsItem && !itemIds.some((item) => bank.all.has(item)))) return [];
      // You keep four items on suicide steps, so the house, spells and the scroll book are out
      if (suicide && (!needsItem || teleport.uses === "Master scroll book")) return [];

      // You degear at a bank, so you can take anything from it
      const banks = needsItem && !suicide && !parts.degear && !itemIds.some((item) => bank.carried.has(item));
      // If the step needs something from the bank anyway, getting the teleport too costs nothing extra
      const extraTrip = banks && !forStep;
      // The same goes for a tablet, which skips the Spellbook Swap
      const tablet = time.swapped && forStep && Object.values(rules.swap_tablets).some((spells) => spells.includes(key));
      const ticks = time.ticks + (extraTrip ? costs.bank_trip : 0) + (tablet ? costs.tablet - teleport.ticks - costs.spellbook_swap : 0);
      const needsTab = teleport.uses === "Spell" || teleport.uses === "Minigame" || itemIds.some((item) => worn.has(item));
      return [{ key, teleport, itemIds, direction, distance, suicide, swapped: time.swapped, banks, extraTrip, needsTab, ticks }];
    }).sort((a, b) => a.ticks - b.ticks);
  }

  /** A teleport item can come in several versions. Use the one that's in this setup. */
  function itemsFor(teleport) {
    if (teleport.uses === "House") return [homeCape];
    const found = (teleport.items ?? []).find((set) => set.some((item) => bank.all.has(item))) ?? teleport.items?.[0] ?? [];
    return [...found, ...(teleport.loose ?? [])];
  }

  const cost = (option) => option.ticks + (option.extraTrip && !option.teleport.usedUp ? costs.put_away : 0);
  /** What passing the house pool is worth. In most tiers, nothing. */
  const pool = (option) => (option.teleport.uses === "House" && costs.house_pool[tier]) || 0;
  /** The faster one wins, even by a tick. On an exact tie, use something in the inventory, as it needs no tab change. */
  function compare(a, b) {
    return cost(a) - pool(a) - (cost(b) - pool(b)) || pool(b) - pool(a) || a.extraTrip - b.extraTrip || a.needsTab - b.needsTab;
  }
  const fastest = (found) => [...found].sort(compare)[0];

  /** Returns nothing if there's no other way. */
  function reroute(tag, parts) {
    const found = options(tag, parts);
    const choice = fastest(found);
    if (!choice) return undefined;
    const { teleport, suicide, banks, swapped } = choice;
    const text = {
      ...parts,
      banks,
      teleport: `${swapped ? `${teleport.book} ` : ""}${teleport.tag ?? choice.key}`,
      degear: parts.degear || suicide,
      words: rewriteWords(tag, parts, choice),
    };

    // The old teleport's items and buttons go, unless the new one uses them too
    const old = teleportOf(tag, parts);
    const wasSpell = old?.uses === "Spell" ? openingTab({ teleport: old, swapped: /^[1-4] /.test(parts.teleport) }) : [];
    const oldButtons = [...wasSpell, ...(old?.buttons ?? [])].map((entry) => JSON.stringify(button(entry)));
    const forStep = (tag.itemIds ?? []).filter((item) => !inKit.has(item) && !allItems(old).includes(item) && !choice.itemIds.includes(item));
    const itemIds = inOrder(choice.itemIds, forStep);
    if (suicide) {
      const kit = parts.degear ? (tag.itemIds ?? []).filter((item) => inKit.has(item)) : usualKit();
      itemIds.push(...packKit(kit, /cape$/.test(teleport.uses) ? [] : [leaveCape]));
    }
    const buttons = [...openingTab(choice), ...(teleport.buttons ?? [])].map(button)
      .concat((tag.widgetIds ?? []).filter((w) => w.componentId !== widgets.equipment_tab && !oldButtons.includes(JSON.stringify(w))));

    notes.push({ id: tag.id, tier, from: tag.text, to: format(text), ticks: choice.ticks, next: found.find((option) => option !== choice), noDirection: needsDirection(tag, parts, choice) });
    return write(tag, text, itemIds, buttons, suicide ? rules.wilderness_colour : tag.color);
  }

  /** What to click before the teleport's own button. */
  function openingTab({ teleport, itemIds, swapped }) {
    if (teleport.uses === "Spell") return [widgets.magic_tab, ...(swapped ? [widgets.spellbook_swap, [widgets.swap_menu, teleport.book]] : [])];
    return itemIds.some((item) => worn.has(item)) ? [widgets.equipment_tab] : [];
  }

  /** Whether both teleports land in the same place. If the new route has no direction or distance, there's no way to tell. */
  function sameLanding(tag, parts, { direction, distance }) {
    const [, oldDirection, oldDistance] = routes[tag.id][keyOf(tag, parts)] ?? [];
    return (direction !== null || distance !== null) && oldDirection === direction && oldDistance === distance;
  }

  /** Whether the tag gives a direction that could now be wrong, as the new route doesn't have one. */
  function needsDirection(tag, parts, choice) {
    return !choice.direction && parts.words.some((word) => COMPASS.test(word)) && !sameLanding(tag, parts, choice);
  }

  /** Words about the step stay, words about the way there go, and the direction is worked out again. */
  function rewriteWords(tag, parts, choice) {
    let words = parts.words.filter((word) => !rewriting.route_words.includes(word.replace("+", "")));
    // If it's all the tag says, it's the step
    if (!words.length) words = parts.words;

    const [, , oldDistance] = routes[tag.id][keyOf(tag, parts)] ?? [];
    const landsElsewhere = !sameLanding(tag, parts, choice);
    if (landsElsewhere && words.some((word) => COMPASS.test(word))) {
      words = words.map((word) => (COMPASS.test(word) ? choice.direction ?? word : word));
    } else if (landsElsewhere && choice.direction && (oldDistance ?? 0) <= rewriting.close_by && choice.distance > rewriting.far_away) {
      words = [choice.direction, ...words];
    }

    // One bank trip covers everything, so a tag only has one +
    if (choice.banks) return words.map((word) => word.replace("+", ""));
    return stepBanks(tag, parts) && !hasPlus(words) ? addPlus(words) : words;
  }

  /** What most suicide steps in this tier take. */
  function usualKit() {
    const count = new Map();
    for (const tag of tags) {
      const kit = (tag.itemIds ?? []).filter((item) => inKit.has(item));
      if (parse(tag.text).degear && kit.includes(items.webweaver_bow)) count.set(kit.join(), (count.get(kit.join()) ?? 0) + 1);
    }
    return [...count].sort((a, b) => b[1] - a[1])[0][0].split(",").map(Number);
  }

  // ---- Every tag -----------------------------------------------------------------------------------------------------

  /** Adds what only this version needs for a step. If maxed used the Max cape for it, this goes in its place. */
  function addStepNeeds(tag, made) {
    const needs = step_needs[tag.id];
    if (!needs) return made;
    if (tag.itemIds?.includes(items.max_cape)) return { ...made, itemIds: made.itemIds.map((item) => (item === homeCape ? needs[0] : item)) };
    const text = made.text.includes("+") ? made.text : made.text.replace(": ", ": +");
    return { ...made, text, itemIds: [...(made.itemIds ?? []), ...needs] };
  }

  const result = tags.map((tag) => {
    const parts = parse(tag.text);
    const made = samePlace(tag, bankForStep(tag, parts)) ?? (isMissing(teleportOf(tag, parts)) ? reroute(tag, parts) : keep(tag, parts));
    if (made) return addStepNeeds(tag, made);
    notes.push({ id: tag.id, tier, from: tag.text, to: null });
    return { ...tag, text: `No route: ${tag.text}` };
  });
  /**
   * The teleport that should replace the tag's own one, if there is one. Sherlock's steps aren't compared, as their
   * routes go to him and not to the task.
   */
  function betterTeleport(tag) {
    const parts = parse(tag.text);
    if (!parts.hasDirections || parts.unobtainable || isForSherlock(tag.id, rules)) return undefined;
    const found = options(tag, parts).filter((option) => parts.degear || !option.suicide);
    const now = found.find(({ key }) => key === keyOf(tag, parts));
    const best = fastest(found);
    return now && compare(best, now) < 0 ? { now, best, saves: cost(now) - cost(best) } : undefined;
  }

  /** How many ticks each minigame or boat saves on a step, against the best teleport of any other kind. It's Infinity if there isn't one. */
  function savings(tag, kind) {
    const parts = parse(tag.text);
    if (!parts.hasDirections || parts.unobtainable || isForSherlock(tag.id, rules)) return [];
    const found = options(tag, parts, kind);
    // A step with no measured route for its own teleport can't be compared
    if (!found.some(({ key }) => key === keyOf(tag, parts))) return [];
    const best = Math.min(...found.filter(({ teleport }) => teleport.uses !== kind).map(cost));
    return found.filter(({ teleport }) => teleport.uses === kind).map((option) => ({ key: option.key, saves: best - option.ticks }));
  }

  return { tags: result, notes, betterTeleport, savings };
}
