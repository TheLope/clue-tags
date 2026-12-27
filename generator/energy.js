// Works out what an Extended stamina potion saves, by following run energy over many clues in a row.
// setups.json has the assumptions. The random numbers are seeded, so the answer is always the same.

import { parse } from "./generate.js";

const FULL = 10000;

function random(seed) {
  return () => {
    seed = (seed + 0x6d2b79f5) | 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

/** Returns the ticks per clue spent on the house pool: { without, potion, saves }. */
export function potionValue({ tags, tier, setups, teleports, routes }) {
  const { energy, clues } = setups;
  const { pace, weight, prayer = 0, poolTrips = 0, ring = 0 } = energy.tiers[tier];
  const perClue = clues[tier].steps;

  // Group the steps by type, as each type is as likely as the others in master
  const groups = new Map();
  for (const tag of tags) {
    const parts = parse(tag.text);
    if (!parts.hasDirections || parts.unobtainable) continue;
    const type = clues[tier].types ? clues[tier].types.find(([, first, last]) => tag.id >= first && tag.id <= last)?.[0] : "All";
    if (!type || setups.savedSherlock.some(([first, last]) => tag.id >= first && tag.id <= last)) continue;
    const name = parts.teleport.replace(/^[123] /, "");
    if (!groups.has(type)) groups.set(type, []);
    groups.get(type).push({ run: routes[tag.id]?.[name]?.[0], house: teleports[name]?.uses === "House", dies: parts.degear && !/entrana/i.test(tag.text) });
  }
  const types = [...groups.values()];
  for (const steps of types) {
    // Runs that weren't measured are taken as average for their type
    const known = steps.filter((step) => step.run !== undefined);
    const average = known.length ? known.reduce((total, step) => total + step.run, 0) / known.length : energy.unknownRun;
    for (const step of steps) step.run ??= average;
  }

  const agility = energy.agility;
  const drain = Math.floor(60 + (67 * Math.min(64, Math.max(0, weight))) / 64) * (1 - agility / 300);
  const recover = Math.floor(agility / 10) + 15;
  const simulate = (potion) => {
    const next = random(7);
    let [left, points, boost, cost] = [FULL, prayer * FULL, 0, 0];
    const refill = () => { left = FULL; points = prayer * FULL; };
    for (let i = 0; i < energy.simulate * perClue; i++) {
      const steps = types[Math.floor(next() * types.length)];
      const step = steps[Math.floor(next() * steps.length)];
      if (next() < poolTrips / perClue) refill();
      if (step.house && (left < energy.drinkBelow * FULL || points < (prayer * FULL) / 2)) {
        refill();
        cost += energy.passingPool;
      }
      if (potion && boost <= 0 && left < energy.drinkBelow * FULL) {
        left += 0.4 * FULL;
        boost = 400;
      }
      const uses = step.run * drain * (boost > 0 ? 0.3 : 1);
      if (left < uses && points >= 0.2 * FULL) {
        const cast = Math.min(points, FULL - left);
        left += cast;
        points -= cast;
      }
      if (left < uses && left < FULL) {
        refill();
        cost += energy.separatePool;
      }
      left = Math.min(FULL, Math.max(0, left - uses) + Math.max(0, pace - step.run) * recover);
      boost -= pace;
      if (step.dies) refill();
    }
    return cost / energy.simulate;
  };
  const [without, potion] = [simulate(false), simulate(true)];
  return { without, potion, saves: without - potion, ring };
}
