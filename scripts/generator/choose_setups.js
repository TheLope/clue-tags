// Decides what a version carries instead of maxed's items, and where it goes. The rules are in ranking and groups in tag_rules.yml.
//
//   whatToSwap    leaves out the least used item for the one that saves the most
//   whereToPut    finds the layout that keeps similar items together, matches the other tiers, and moves the fewest items
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.

import { parse } from "./file_formats.js";
import { canCast, canHave, homeCape, isLimited, nameOf, within } from "./rules.js";
import { inBook, keyOf, timeOf } from "./teleports.js";

const COLUMNS = 4;
const same = (a, b) => Math.abs(a - b) < 1e-9;
const sum = (numbers) => numbers.reduce((total, number) => total + number, 0);

// ---- What to swap ----------------------------------------------------------------------------------------------------

/** How likely a step is to come up in one clue, and whether you can do it anywhere. In master, each type of step is as likely as the others. */
export function howCommon(id, { steps, out_of, types }) {
  if (!types) return { chance: steps / out_of };
  const type = types.find(({ ids }) => within(id, ids));
  return type ? { chance: 1 / type.steps, anywhere: type.anywhere } : { chance: 0 };
}

/** The names of each teleport item on the setup pages. It can have several, such as either kind of glory. */
function namesByUse(teleports, rules) {
  const names = {};
  for (const { uses, items = [] } of Object.values(teleports)) {
    names[uses] ??= new Set(items.flat().map((id) => nameOf(id, rules)).filter(Boolean));
  }
  return names;
}

/** The time to a step with each teleport item, and the fastest one that doesn't need an item. */
function timesTo(tag, own, tier, version, { rules, teleports, routes, inventory }) {
  const times = { withoutItem: Infinity, withItem: {} };
  for (const [key, [run, , , wilderness]] of Object.entries(routes[tag.id])) {
    const teleport = inBook(teleports[key], false);
    const { uses } = teleport;
    const time = timeOf(teleport, run, rules.spellbook[tier], rules.costs);
    if (wilderness === "suicide" || !time || !canCast(key, teleport, (name) => inventory.includes(name), rules)) continue;
    if (["House", "Spell"].includes(uses) || (isLimited(uses, rules) && key === own)) times.withoutItem = Math.min(times.withoutItem, time.ticks);
    else if (!isLimited(uses, rules) && canHave(uses, version, rules)) times.withItem[uses] = Math.min(times.withItem[uses] ?? Infinity, time.ticks);
  }
  return times;
}

/** Every step that counts, with its chance, the time of each teleport, and what a trip to the bank costs there. */
function stepsOf(tags, tier, version, data) {
  const { rules, teleports, routes } = data;
  const { ranking, costs, sherlock } = rules;
  return tags.flatMap((tag) => {
    const parts = parse(tag.text);
    const { chance, anywhere } = howCommon(tag.id, ranking.clues[tier]);
    if (!parts.hasDirections || parts.degear || parts.unobtainable || !chance || within(tag.id, [sherlock.tasks])) return [];
    const own = keyOf(tag, parts.teleport, teleports);
    // If you're taking something out for the step anyway, more items come along for free. That doesn't help with Falo, as you
    // only find out what he wants once you're there
    const banksForStep = parts.banks || parts.words.some((word) => word.startsWith("+"));
    const atBank = ["CRAFT", "BANK"].includes(parts.teleport);
    const fullTrip = costs.bank_trip + costs.put_away;
    const trip = banksForStep ? (anywhere ? fullTrip : 0) : atBank ? ranking.grab : fullTrip;
    const visits = sherlock.trips.find(({ ids }) => within(tag.id, [ids]))?.times;

    const steps = [];
    if (visits) steps.push({ chance: chance * visits, trip: costs.bank_trip, ...timesTo(tag, own, tier, version, data) });
    if (!visits && !anywhere && routes[tag.id]?.[own]) steps.push({ chance, trip, ...timesTo(tag, own, tier, version, data) });
    else if (!visits || own !== "HEAD") {
      // With no other measured route, the most an item can save is the trip to bank for it
      const teleport = teleports[own];
      const usesItem = (teleport?.items ?? []).flat().some((id) => tag.itemIds?.includes(id));
      if (usesItem && canHave(teleport.uses, version, rules)) steps.push({ chance, trip, withoutItem: Infinity, withItem: { [teleport.uses]: teleport.ticks } });
    }
    // What the step itself needs. Most of Sherlock's tasks in master need a bank anyway, and counting the few that don't changes no setup
    const isBanking = banksForStep || atBank || (visits && tier === "master");
    const named = (ids = []) => (isBanking ? [] : ids.map((id) => nameOf(id, rules)));
    // forStep leaves out the item you teleport with, unless the step needs it as well
    steps.push({ chance, trip, needs: named(tag.itemIds), forStep: named(rules.step_needs[tag.id]) });
    return steps;
  });
}

/** The average ticks per clue if you carry these teleport items. */
const ticksWith = (carried, steps) => sum(steps.filter((step) => step.withItem).map(({ chance, withoutItem, withItem, trip }) => {
  const best = Math.min(withoutItem, ...Object.entries(withItem).map(([uses, ticks]) => ticks + (carried.has(uses) ? 0 : trip)));
  return best === Infinity ? 0 : chance * best;
}));

/**
 * tags       the maxed tags of one tier
 * worn       the names of the items in this version's gear, from setup_items
 * inventory  the ones in the inventory
 * Returns the best swaps as { drop, add, saves }. There are several if they save the same.
 */
export function whatToSwap({ tags, tier, version, worn, inventory, rules, teleports, routes }) {
  const { ranking, items } = rules;
  const names = namesByUse(teleports, rules);
  const useOf = (name) => Object.keys(names).find((uses) => names[uses].has(name));
  const canCarry = (uses) => Boolean(names[uses]?.size) && canHave(uses, version, rules);
  const steps = stepsOf(tags, tier, version, { rules, teleports, routes, inventory });

  /** What an item saves apart from its teleports: a listed amount, or the trips to bank for the steps that need it. */
  const listed = ranking.other_items[tier] ?? {};
  const tripsFor = (name, list) => sum(steps.filter((step) => step[list]?.includes(name)).map(({ chance, trip }) => chance * trip));
  const otherWorth = (name) => listed[name] ?? tripsFor(name, useOf(name) ? "forStep" : "needs");

  const carried = new Set([...worn, ...inventory].map(useOf).filter(Boolean));
  const stays = [nameOf(homeCape(version, rules), rules), nameOf(items.diary_cape, rules), ...Object.keys(ranking.always_carried[tier] ?? {})];
  const drops = inventory.filter((name) => !stays.includes(name) && (canCarry(useOf(name)) || otherWorth(name) > 0));
  const notWorthIt = ranking.not_worth_adding[tier] ?? {};
  const adds = Object.keys(names).filter((uses) => canCarry(uses) && !carried.has(uses) && ![...names[uses]].some((name) => name in notWorthIt));

  const before = ticksWith(carried, steps);
  const swaps = adds.flatMap((uses) => drops.map((drop) => {
    const after = new Set(carried).add(uses);
    after.delete(useOf(drop));
    return { drop, add: [...names[uses]][0], saves: before - ticksWith(after, steps) - otherWorth(drop) };
  }));
  const most = Math.max(0, ...swaps.map(({ saves }) => saves));
  if (same(most, 0)) return [];
  const tied = swaps.filter(({ saves }) => same(saves, most));
  const noOtherUse = tied.filter(({ drop }) => !(drop in (ranking.other_use[tier] ?? {})));
  return noOtherUse.length ? noOtherUse : tied;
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

  /** How good a layout is. The first number counts most, and lower is better. */
  const scoreOf = (chain) => {
    const made = [...inventory];
    chain.slice(1).forEach((name, i) => (made[inventory.indexOf(chain[i])] = name));
    const moved = chain.slice(1).map((name) => ({ slot: made.indexOf(name), usual: spots[name] }));
    const slotsOf = (names) => made.flatMap((name, slot) => (names.includes(name) ? [slot] : []));
    return [
      groups.filter((names) => !isTogether(slotsOf(names))).length,
      moved.filter(({ slot, usual }) => usual && !usual.has(slot)).length,
      -moved.filter(({ slot, usual }) => usual?.has(slot)).length,
      moved.length,
    ];
  };
  const isLower = (score, other) => {
    const at = score.findIndex((value, i) => value !== other[i]);
    return at >= 0 && score[at] < other[at];
  };

  let best;
  const consider = (chain) => {
    const score = scoreOf(chain);
    if (!best || isLower(score, best.score)) best = { chain, score };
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
