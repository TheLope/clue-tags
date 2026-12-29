// Decides what a version carries instead of maxed's items, and where it goes. The rules are in ranking and groups in tag_rules.yml.
//
//   whatToSwap    leaves out the least used item for the one that saves the most
//   whereToPut    finds the layout that keeps similar items together, matches the other tiers, and moves the fewest items
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.

import { parse } from "./file_formats.js";

const COLUMNS = 4;
const within = (id, ranges) => ranges.some(([first, last]) => id >= first && id <= last);
const same = (a, b) => Math.abs(a - b) < 1e-9;

/** The items in the inventory of a setup page, by slot. An amount such as Death rune/1025 is left out. */
export const inventoryOf = (setup) =>
  [...setup.matchAll(/^ *- \[(.*)\]/gm)].flatMap(([, row]) => row.split(", ").map((entry) => (entry === "~" ? null : entry.split("/")[0])));

// ---- What to swap ----------------------------------------------------------------------------------------------------

/** How likely a step is to come up in one clue. In master, each type of step is as likely as the others. */
function chanceOf(id, { steps, out_of, types }) {
  if (!types) return steps / out_of;
  const type = types.find(({ ids }) => within(id, ids));
  return type ? 1 / type.steps : 0;
}

/**
 * tags      the maxed tags of one tier
 * carried   the names of the items in this version's inventory and gear, from setup_items
 * canDrop   the ones in the inventory
 * Returns the best swaps as { drop, add, saves }. There are several if they save the same.
 */
export function whatToSwap({ tags, tier, version, carried, canDrop, rules, teleports, routes }) {
  const { ranking, costs, items, setup_items: ids } = rules;
  const nameOf = new Map(Object.entries(ids).map(([name, id]) => [id, name]));
  const homeCape = version.without.includes("Max cape") ? items.construction_cape : items.max_cape;
  const spellbook = rules.spellbook[tier];

  // The names of each teleport item. It can have several, such as either kind of glory
  const namesOf = {};
  for (const { uses, items: sets } of Object.values(teleports)) (namesOf[uses] ??= new Set((sets ?? []).flat().map((id) => nameOf.get(id)).filter(Boolean)));
  const usesOf = (name) => Object.keys(namesOf).find((uses) => namesOf[uses].has(name));
  const allowed = (uses) => namesOf[uses]?.size && !version.without.includes(uses) &&
    (!/cape$/.test(uses) || rules.rewriting.not_skill_capes.includes(uses) || version.has.includes(uses));

  const steps = [];
  const forStep = {};
  const ownUses = (parts) => teleports[parts.teleport.startsWith("GLIDE") ? "POD" : parts.teleport.replace(/^[1-4] /, "")];

  /** A step, with the time of every teleport to it. */
  function addMeasured(tag, own, chance, trip) {
    const step = { chance, trip, withoutItem: Infinity, withItem: {} };
    for (const [key, [run, , , wilderness]] of Object.entries(routes[tag.id])) {
      const teleport = { ...teleports[key], ...teleports[key].inBook };
      const { uses } = teleport;
      const swapped = uses === "Spell" && teleport.book !== spellbook;
      if (wilderness === "suicide" || version.without.includes(uses) || (swapped && spellbook === 1)) continue;
      const ticks = run + teleport.ticks + (swapped ? costs.spellbook_swap : 0);
      // Minigames and boats are limited, so they only count for the steps whose tags use them
      const isFree = uses === "House" || uses === "Spell" || (["Minigame", "Boat"].includes(uses) && key === own);
      if (isFree) step.withoutItem = Math.min(step.withoutItem, ticks);
      else if (allowed(uses)) step.withItem[uses] = Math.min(step.withItem[uses] ?? Infinity, ticks);
    }
    steps.push(step);
  }

  for (const tag of tags) {
    const parts = parse(tag.text);
    const chance = chanceOf(tag.id, ranking.clues[tier]);
    if (!parts.hasDirections || parts.degear || parts.unobtainable || !chance || within(tag.id, ranking.saved_steps)) continue;
    const own = parts.teleport.replace(/^[1-4] /, "");
    const atBank = parts.banks || parts.words.some((word) => word.startsWith("+")) || ["CRAFT", "BANK"].includes(parts.teleport);
    const trip = atBank ? ranking.grab : costs.bank_trip + costs.put_away;
    const visits = ranking.sherlock_visits.find(({ ids: range }) => within(tag.id, [range]))?.times;

    if (visits) addMeasured(tag, own, chance * visits, costs.bank_trip);
    if (!visits && !within(tag.id, ranking.any_teleport) && routes[tag.id]?.[own]) addMeasured(tag, own, chance, trip);
    else if (!visits || own !== "HEAD") {
      // With no other measured route, the most an item can save is the trip to bank for it
      const teleport = ownUses(parts);
      const usesItem = (teleport?.items ?? []).flat().some((id) => tag.itemIds?.includes(id));
      if (usesItem && allowed(teleport.uses)) steps.push({ chance, trip, withoutItem: Infinity, withItem: { [teleport.uses]: teleport.ticks } });
    }

    // Things a step needs that aren't teleports, such as the Steel key ring
    if (atBank || (visits && tier === "master")) continue;
    for (const name of (tag.itemIds ?? []).map((id) => nameOf.get(id))) {
      if (canDrop.includes(name) && !usesOf(name)) forStep[name] = (forStep[name] ?? 0) + chance * trip;
    }
  }

  /** The average ticks per clue if you carry these teleport items. */
  const ticksWith = (set) => steps.reduce((total, { chance, withoutItem, withItem, trip }) => {
    const best = Math.min(withoutItem, ...Object.entries(withItem).map(([uses, ticks]) => ticks + (set.has(uses) ? 0 : trip)));
    return total + (best === Infinity ? 0 : chance * best);
  }, 0);

  const now = new Set(carried.map(usesOf).filter(Boolean));
  const before = ticksWith(now);
  const other = { ...forStep, ...ranking.other_items[tier] };
  const always = [homeCape, items.diary_cape].map((id) => nameOf.get(id)).concat(Object.keys(ranking.always_carried[tier] ?? {}));
  const drops = canDrop.filter((name) => !always.includes(name) && (allowed(usesOf(name)) || name in other));
  const swaps = Object.keys(namesOf).filter((uses) => allowed(uses) && !now.has(uses)).flatMap((uses) => drops.map((drop) => {
    const set = new Set(now).add(uses);
    set.delete(usesOf(drop));
    return { drop, add: [...namesOf[uses]][0], saves: before - ticksWith(set) - (other[drop] ?? 0) };
  }));
  const best = Math.max(0, ...swaps.map(({ saves }) => saves));
  const tied = same(best, 0) ? [] : swaps.filter(({ saves }) => same(saves, best));
  const without = tied.filter(({ drop }) => !(drop in (ranking.other_use[tier] ?? {})));
  return without.length ? without : tied;
}

// ---- Where to put it -------------------------------------------------------------------------------------------------

/** Whether you can get from each place to the others through ones that touch, also diagonally. */
function isTogether(places) {
  const left = new Set(places.slice(1));
  const reached = places.slice(0, 1);
  for (const place of reached) {
    for (const other of [...left]) {
      if (Math.abs(Math.floor(other / COLUMNS) - Math.floor(place / COLUMNS)) > 1 || Math.abs((other % COLUMNS) - (place % COLUMNS)) > 1) continue;
      left.delete(other);
      reached.push(other);
    }
  }
  return !left.size;
}

/**
 * inventory  this version's items by slot, before the swap
 * others     the other tiers' inventories
 * Returns the swap as a chain: the first item is left out, and each one after it takes the place of the one before.
 */
export function whereToPut({ inventory, swaps, others, tier, rules }) {
  const away = rules.away_from_group[tier] ?? {};
  const groups = Object.values(rules.groups).map((names) => names.filter((name) => !(name in away)));
  const spots = {};
  for (const other of others) other.forEach((name, slot) => name && (spots[name] ??= new Set()).add(slot));
  const canMove = inventory.filter((name) => name && name !== "Spade" && !name.startsWith("Clue scroll"));

  let best;
  const consider = (chain) => {
    const made = [...inventory];
    chain.slice(1).forEach((name, i) => (made[inventory.indexOf(chain[i])] = name));
    const moved = chain.slice(1).map((name) => [name, made.indexOf(name)]);
    const apart = groups.filter((names) => !isTogether(made.flatMap((name, slot) => (names.includes(name) ? [slot] : [])))).length;
    const elsewhere = moved.filter(([name, slot]) => spots[name] && !spots[name].has(slot)).length;
    const matching = moved.filter(([name, slot]) => spots[name]?.has(slot)).length;
    const score = [apart, elsewhere, -matching, moved.length];
    const at = best ? score.findIndex((value, i) => value !== best.score[i]) : 0;
    if (at >= 0 && (!best || score[at] < best.score[at])) best = { score, chain };
  };
  for (const { drop, add } of swaps) {
    consider([drop, add]);
    for (const first of canMove.filter((name) => name !== drop)) {
      consider([drop, first, add]);
      for (const second of canMove.filter((name) => name !== drop && name !== first)) consider([drop, first, second, add]);
    }
  }
  return best?.chain ?? [];
}
