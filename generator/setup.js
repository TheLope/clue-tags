// Works out what to carry for a tier: the fixed items, what the steps need, and the teleport
// items that save the most time in the slots that are left. setups.json has the lists.

import { parse } from "./generate.js";

/** How likely a step is to come up in one clue. */
function weigh(id, tier, clues) {
  const tierClues = clues[tier];
  if (!tierClues.types) return tierClues.steps / tierClues.outOf;
  const type = tierClues.types.find(([, first, last]) => id >= first && id <= last);
  return type ? 1 / (type[2] - type[1] + 1) : 0;
}

/**
 * tags      the maxed tags of the tier
 * version   a version's file, or { without: [], has: [] } for maxed
 * current   the teleport items carried now. They're kept if the best set is hardly any better
 * Returns the teleport items to carry, and how it got there.
 */
export function chooseTeleports({ tags, tier, version, setups, rules, teleports, routes, current = new Set() }) {
  const setup = setups.tiers[tier];
  const { items: ITEMS } = rules;
  const uses = new Set(Object.values(teleports).map((teleport) => teleport.uses));
  const skillCapes = ["Max cape", "Construction cape", "Fishing cape", "Strength cape"];
  const homeCape = version.without.includes("Max cape") ? "Construction cape" : "Max cape";
  const candidates = [...uses].filter((name) =>
    !["House", "Spell", "Minigame", "Revenant cave scroll"].includes(name) && !version.without.includes(name) &&
    (!skillCapes.includes(name) || name === homeCape || version.has.includes(name)));

  const teleportItems = new Set(Object.values(teleports).flatMap((teleport) => [...(teleport.items ?? []).flat(), ...(teleport.loose ?? [])]));
  const fixedItems = new Set([...setup.fixed.map((entry) => entry.item), ITEMS.maxCape, ITEMS.diaryCape, ...Object.values(setup.gear)]);
  const always = new Set([homeCape, "Achievement diary cape", ...Object.keys(setup.alwaysCarry ?? {})]);
  const stepItems = new Set();
  const steps = [];

  for (const tag of tags) {
    const parts = parse(tag.text);
    if (!parts.hasDirections || parts.degear || parts.unobtainable) continue;
    const weight = weigh(tag.id, tier, setups.clues);
    const sherlock = setups.sherlock.some(([first, last]) => tag.id >= first && tag.id <= last);
    const options = routes[tag.id];
    const name = parts.teleport.replace(/^[123] /, "");
    const cryptic = tier === "master" && tag.id >= setups.skippedCryptics[0] && tag.id <= setups.skippedCryptics[1];
    const banksForItems = parts.words.some((word) => word.startsWith("+"));

    if (!weight || sherlock || !options?.[name]) {
      // It can't be compared, so keep what the tag uses. Skipped cryptics don't need anything
      const teleport = teleports[name.startsWith("GLIDE") ? "POD" : name];
      // If the tag doesn't highlight the item, it means the one mounted in the house
      const carries = (teleport?.items ?? []).flat().some((item) => tag.itemIds?.includes(item));
      if (carries && !parts.banks && !cryptic && candidates.includes(teleport.uses)) always.add(teleport.uses);
    } else {
      let hub = Infinity;
      const byItem = {};
      for (const [key, [run, , , risk]] of Object.entries(options)) {
        const teleport = teleports[key];
        if (risk === "suicide" || version.without.includes(teleport.uses)) continue;
        const ticks = run + teleport.ticks;
        if (teleport.uses === "House") hub = Math.min(hub, ticks);
        else if (teleport.uses === "Spell") {
          const swap = teleport.book !== rules.spellbook[tier];
          // Easy is on the Standard spellbook, which has no Spellbook Swap
          if (!swap || tier !== "easy") hub = Math.min(hub, ticks + (swap ? rules.spellbookSwap : 0));
        } else if (candidates.includes(teleport.uses)) byItem[teleport.uses] = Math.min(byItem[teleport.uses] ?? Infinity, ticks);
      }
      steps.push({ weight, hub, byItem, trip: banksForItems ? 0 : rules.bankTrip });
    }

    // Things a step needs that aren't teleports, such as the sled
    if (!parts.banks && !banksForItems && !["CRAFT", "BANK"].includes(parts.teleport) && !sherlock && !cryptic) {
      for (const item of tag.itemIds ?? []) {
        if (!teleportItems.has(item) && !fixedItems.has(item) && !setups.optional.includes(item) && item !== tag.id + 1) stepItems.add(item);
      }
    }
  }

  const slots = 28 - setup.free - setup.fixed.length - stepItems.size;
  const freeToWear = (name) => {
    const slot = setups.wornSlot[name];
    return slot && !setup.gear[slot] && !(slot === "shield" && setup.twoHanded) ? slot : undefined;
  };
  // One item can be worn in each slot that has no gear
  const fits = (set) => set.size - new Set([...set].map(freeToWear).filter(Boolean)).size <= slots;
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
  const tied = current.size > 0 && fits(current) && currentCost - chosenCost <= setups.closeEnough;
  // How many ticks per clue each item saves over banking for it, or using the next best route
  const kept = tied ? current : chosen;
  const worth = [...kept].map((name) => [name, cost(new Set([...kept].filter((other) => other !== name))) - cost(kept)]).sort((a, b) => b[1] - a[1]);
  // The item left out that would save the most, if there was one more slot
  const [nextBest] = candidates.filter((name) => !kept.has(name)).map((name) => [name, cost(kept) - cost(new Set(kept).add(name))]).sort((a, b) => b[1] - a[1]);
  return { chosen: kept, nextBest, best: chosen, worth, tied, slots, always, stepItems, cost: chosenCost, currentCost, compared: steps.length };
}
