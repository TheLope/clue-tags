// Works out what to carry for a tier: the fixed items, what the steps need, and the teleport
// items that save the most time in the slots that are left. setups.json has the lists.

import { parse } from "./generate.js";

/** Teleports that don't need an item in the inventory. */
const NO_ITEM = ["Minigame", "Boat"];

const STANDARD = 1;

const within = (id, ranges) => ranges.some(([first, last]) => id >= first && id <= last);

/** The type of a master step, such as Emote. Undefined for cryptics, which are skipped. */
export const typeOf = (id, types) => Object.keys(types).find((name) => within(id, types[name].ids));

/** How likely a step is to come up in one clue. */
function weigh(id, tier, clues) {
  const tierClues = clues[tier];
  if (!tierClues.types) return tierClues.steps / tierClues.outOf;
  const type = typeOf(id, tierClues.types);
  return type ? 1 / tierClues.types[type].steps : 0;
}

/**
 * tags      the maxed tags of the tier
 * version   a version's file, or { without: [], has: [] } for maxed
 * current   the teleport items carried now. They're kept if the best set isn't any better
 * Returns the teleport items to carry, and how it got there.
 */
export function chooseTeleports({ tags, tier, version, setups, rules, teleports, routes, current = new Set() }) {
  const setup = setups.tiers[tier];
  const { items: ITEMS } = rules;
  const uses = new Set(Object.values(teleports).map((teleport) => teleport.uses));
  const skillCapes = ["Max cape", "Construction cape", "Fishing cape", "Strength cape", "Hunter cape"];
  const without = [...version.without, ...(version.withoutInTier?.[tier] ?? [])];
  const homeCape = version.without.includes("Max cape") ? "Construction cape" : "Max cape";
  const candidates = [...uses].filter((name) =>
    !["House", "Spell", "Revenant cave scroll", ...NO_ITEM].includes(name) && !without.includes(name) &&
    (!skillCapes.includes(name) || name === homeCape || version.has.includes(name)));

  const teleportItems = new Set(Object.values(teleports).flatMap((teleport) => [...(teleport.items ?? []).flat(), ...(teleport.loose ?? [])]));
  const fixed = setup.fixed.filter((entry) => !without.includes(entry.name));
  const fixedItems = new Set([...fixed.map((entry) => entry.item), ITEMS.maxCape, ITEMS.diaryCape, ...Object.values(setup.gear)]);
  const always = new Set([homeCape, "Achievement diary cape", ...Object.keys(setup.alwaysCarry ?? {})]);
  const stepItems = new Set();
  const steps = [];
  const atBank = (parts) => ["CRAFT", "BANK"].includes(parts.teleport);

  /** Adds a step with the time of every teleport to it. */
  const compare = (id, weight, trip, own) => {
    let hub = Infinity;
    const byItem = {};
    for (const [key, [run, , , risk]] of Object.entries(routes[id])) {
      const teleport = { ...teleports[key], ...teleports[key].inBook };
      if (risk === "suicide" || version.without.includes(teleport.uses)) continue;
      const ticks = run + teleport.ticks;
      // Minigames and boats are limited, so they only count for the steps whose tags use them
      if (NO_ITEM.includes(teleport.uses)) {
        if (key === own) hub = Math.min(hub, ticks);
      } else if (teleport.uses === "House") hub = Math.min(hub, ticks);
      else if (teleport.uses === "Spell") {
        const swap = teleport.book !== rules.spellbook[tier];
        // Beginner and easy are on the Standard spellbook, which has no Spellbook Swap
        if (!swap || rules.spellbook[tier] !== STANDARD) hub = Math.min(hub, ticks + (swap ? rules.spellbookSwap : 0));
      } else if (candidates.includes(teleport.uses)) byItem[teleport.uses] = Math.min(byItem[teleport.uses] ?? Infinity, ticks);
    }
    steps.push({ weight, hub, byItem, trip });
  };

  for (const tag of tags) {
    const parts = parse(tag.text);
    if (!parts.hasDirections || parts.degear || parts.unobtainable) continue;
    const weight = weigh(tag.id, tier, setups.clues);
    const name = parts.teleport.replace(/^[123] /, "");
    const saved = within(tag.id, setups.savedSherlock) || (tier === "master" && within(tag.id, [setups.skippedCryptics]));
    const banksForItems = parts.words.some((word) => word.startsWith("+"));
    const trip = banksForItems || parts.banks || atBank(parts) ? setups.grab : rules.bankTrip + rules.putAway;
    const visits = setups.sherlockVisits.steps.find(([first, last]) => tag.id >= first && tag.id <= last)?.[2];

    if (weight && !saved) {
      if (visits) compare(tag.id, weight * visits, rules.bankTrip);
      // The routes of Sherlock's own steps are for going back to him, not for where the task is
      const onlySherlock = visits && name === "HEAD";
      const falo = tier === "master" && within(tag.id, setups.falo);
      if (!onlySherlock && !visits && !falo && routes[tag.id]?.[name]) compare(tag.id, weight, trip, name);
      else if (!onlySherlock) {
        // It can't be compared, so the most its item can save is the trip to bank for it
        const teleport = teleports[name.startsWith("GLIDE") ? "POD" : name];
        // If the tag doesn't highlight the item, it means the one mounted in the house
        const carries = (teleport?.items ?? []).flat().some((item) => tag.itemIds?.includes(item));
        if (carries && candidates.includes(teleport.uses)) steps.push({ weight, hub: Infinity, byItem: { [teleport.uses]: teleport.ticks }, trip });
      }
    }

    // Things a step needs that aren't teleports, such as the sled
    if (trip !== setups.grab && !saved && !(visits && tier === "master")) {
      for (const item of tag.itemIds ?? []) {
        if (without.some((name) => setups.stepItems[name] === item)) continue;
        if (!teleportItems.has(item) && !fixedItems.has(item) && !setups.optional.includes(item) && item !== tag.id + 1) stepItems.add(item);
      }
    }
  }

  const slots = 28 - (version.free?.[tier] ?? setup.free) - (setup.empty ?? 0) - fixed.length - stepItems.size;
  const freeToWear = (name) => {
    const slot = setups.wornSlot[name];
    return slot && !setup.gear[slot] && !(slot === "shield" && setup.twoHanded) ? slot : undefined;
  };
  // One item can be worn in each slot that has no gear
  const inInventory = (set) => set.size - new Set([...set].map(freeToWear).filter(Boolean)).size;
  const fits = (set) => inInventory(set) <= slots;
  const cost = (set) => steps.reduce((total, { weight, hub, byItem, trip }) => {
    let best = hub;
    for (const name in byItem) best = Math.min(best, byItem[name] + (set.has(name) ? 0 : trip));
    return total + weight * (best === Infinity ? 0 : best);
  }, 0);

  // Start with nothing. Add or swap whichever item saves the most, until nothing helps
  let chosen = new Set(always);
  let chosenCost = cost(chosen);
  for (;;) {
    let best = null;
    for (const add of candidates) {
      if (chosen.has(add)) continue;
      for (const drop of [null, ...[...chosen].filter((name) => !always.has(name))]) {
        const next = new Set(chosen).add(add);
        next.delete(drop);
        if (!fits(next)) continue;
        const nextCost = cost(next);
        if (nextCost < (best?.cost ?? chosenCost) - 1e-9) best = { set: next, cost: nextCost };
      }
    }
    if (!best) break;
    chosen = best.set;
    chosenCost = best.cost;
  }

  const currentCost = cost(current);
  const tied = current.size > 0 && fits(current) && currentCost - chosenCost <= setups.closeEnough + 1e-9;
  // How many ticks per clue each item saves over banking for it, or using the next best route
  const kept = tied ? current : chosen;
  const worth = [...kept].map((name) => [name, cost(new Set([...kept].filter((other) => other !== name))) - cost(kept)]).sort((a, b) => b[1] - a[1]);
  // The item left out that would save the most, if there was one more slot
  const [nextBest] = candidates.filter((name) => !kept.has(name)).map((name) => [name, cost(kept) - cost(new Set(kept).add(name))]).sort((a, b) => b[1] - a[1]);
  // What giving up one inventory slot would cost. Dropping something that's worn doesn't free one
  const weakest = worth.findLast(([name]) => !always.has(name) && inInventory(new Set([...kept].filter((other) => other !== name))) < inInventory(kept));
  return { chosen: kept, nextBest, weakest, best: chosen, worth, tied, slots, always, stepItems, cost: chosenCost, currentCost, compared: steps.length };
}
