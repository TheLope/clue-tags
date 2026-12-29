// Makes a version's bank tag and setup page from the maxed ones.
//
//   chain   from choose_setups.js: the first item is left out, and each one after it takes the place of the one before
//   extras  items it needs from the bank, which go in the first empty slots of the extras. The ones in also_banks_wilderness
//           go in the Wilderness items next to the setup
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.

import { isCarried, mapInventory, readLayout, readSetup, writeLayout } from "./file_formats.js";
import { hasMaxCape, homeCape, nameOf } from "./rules.js";

const ROW = 8;
const rowOf = (slot) => Math.floor(slot / ROW);

/** The parts of a bank tag with an empty row between them, as the first and last row of each. */
function sectionsOf(slots) {
  const rows = [...new Set([...slots.keys()].map(rowOf))].sort((a, b) => a - b);
  return rows.reduce((sections, row) => {
    const last = sections.at(-1);
    if (last && row === last.last + 1) last.last = row;
    else sections.push({ first: row, last: row });
    return sections;
  }, []);
}

/** A mistake in tag_rules.yml, which is shown without the code around it. */
class RulesError extends Error {
  name = "RulesError";
}

/** What each item in a chain is replaced with, by name. */
const swapsIn = (chain) => chain.slice(1).map((name, i) => [chain[i], name]);

/** Puts an item in the first empty slot from a row. The parts below it move down if that fills the empty row above them. */
function addItem(slots, item, fromRow) {
  let slot = fromRow * ROW;
  while (slots.has(slot)) slot += 1;
  const next = sectionsOf(slots).find(({ first }) => first > rowOf(slot));
  const startsNewRow = ![...slots.keys()].some((other) => rowOf(other) === rowOf(slot));
  if (!next || !startsNewRow || rowOf(slot) !== next.first - 1) return new Map(slots).set(slot, item);
  return new Map([...slots].map(([other, id]) => [other < next.first * ROW ? other : other + ROW, id])).set(slot, item);
}

/** Makes one tier's bank tag. */
export function makeBank(text, tier, version, chain, extras, rules) {
  const { header, slots } = readLayout(text);
  const { items, setup_items: ids } = rules;
  const carried = rules.carried_slots[tier];
  const fail = (problem) => {
    throw new RulesError(`${tier} bank tag: ${problem}`);
  };
  const idOf = (name) => ids[name] ?? fail(`${name} isn't in setup_items`);
  let made = new Map(slots);

  // The Construction cape is carried, and the diary cape is what you leave the Wilderness with
  if (!hasMaxCape(version)) {
    for (const [slot, item] of slots) if (item === items.max_cape) made.set(slot, isCarried(slot, carried) ? homeCape(version, rules) : items.diary_cape);
  }
  for (const [from, to] of swapsIn(chain)) {
    // Temporary, until #168: with no first item, the new one goes in the last free slot of the setup
    if (!from) {
      made.set(carried.also.find((free) => !slots.has(free)), idOf(to));
      continue;
    }
    const slot = [...slots.keys()].sort((a, b) => a - b).find((s) => isCarried(s, carried) && slots.get(s) === idOf(from));
    if (slot === undefined) fail(`${from} isn't in the setup, so ${to} can't take its place`);
    made.set(slot, idOf(to));
  }

  // A later part that starts with the clue is a kit for some steps, so the extras are the last part that doesn't
  const sections = sectionsOf(slots);
  const clue = idOf(`Clue scroll (${tier})`);
  const extrasPart = sections.filter(({ first }, i) => i === 0 || slots.get(first * ROW) !== clue).at(-1);
  const afterSetup = rowOf(Math.max(carried.below - 1, ...carried.also)) + 1;
  for (const name of extras) made = addItem(made, idOf(name), Math.max(extrasPart.first, afterSetup));
  // The Wilderness items are above the extras, so these come last
  for (const name of version.also_banks_wilderness?.[tier] ?? []) made = addItem(made, idOf(name), afterSetup);

  const unused = hasMaxCape(version) ? null : String(-items.max_cape);
  return writeLayout({ header: header.filter((entry) => entry !== unused), slots: made });
}

/** Makes one tier's setup page. */
export function makeSetup(text, tier, version, chain, rules) {
  const swaps = new Map(swapsIn(chain));
  if (!hasMaxCape(version)) swaps.set(nameOf(rules.items.max_cape, rules), nameOf(homeCape(version, rules), rules));
  // Temporary, until #168
  const fillsSlot = chain[0] === null;
  if (fillsSlot) {
    text = text.replace(/~(?=[^~]*$)/, chain[1]);
    swaps.delete(null);
  }
  const { inventory } = readSetup(text);
  const missing = [...swaps.keys()].filter((name) => !inventory.includes(name));
  if (missing.length) throw new RulesError(`${tier} setup page: ${missing.join(" and ")} isn't in the inventory, so nothing can take its place`);
  // An item that moves keeps its amount, such as Death rune/1025
  const nameIn = (entry) => entry.split("/")[0];
  const entries = new Map();
  mapInventory(text, (entry) => entries.set(nameIn(entry), entry) && entry);
  return mapInventory(text, (entry) => {
    const name = swaps.get(nameIn(entry));
    return name ? entries.get(name) ?? name : entry;
  });
}
