// Makes a version's bank tag and setup page from the maxed ones. The rules are in versions_change in tag_rules.yml.
//
//   setup_swaps    an item is left out, the next one takes its place, the one after that takes the next one's place, and so on
//   also_banks     items it needs from the bank, which go in the first empty slots of the extras
//   also_banks_wilderness  the same, but in the Wilderness items next to the setup
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.

import { isCarried, readLayout, writeLayout } from "./file_formats.js";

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

/** What each item is replaced with, by name. */
function swapsFor(tier, version) {
  const chain = version.setup_swaps?.[tier] ?? [];
  return chain.slice(1).map((name, i) => [chain[i], name]);
}

/** Makes one tier's bank tag. */
export function makeBank(text, tier, version, rules) {
  const { header, slots } = readLayout(text);
  const { items, setup_items: ids } = rules;
  const carried = rules.carried_slots[tier];
  const fail = (problem) => {
    throw new Error(`${tier} bank tag: ${problem}`);
  };
  const idOf = (name) => ids[name] ?? fail(`${name} isn't in setup_items`);
  let made = new Map(slots);

  // The Construction cape is carried, and the diary cape is what you leave the Wilderness with
  if (version.without?.includes("Max cape")) {
    for (const [slot, item] of slots) if (item === items.max_cape) made.set(slot, isCarried(slot, carried) ? items.construction_cape : items.diary_cape);
  }
  for (const [from, to] of swapsFor(tier, version)) {
    const slot = [...slots.keys()].sort((a, b) => a - b).find((s) => isCarried(s, carried) && slots.get(s) === idOf(from));
    if (slot === undefined) fail(`${from} isn't in the setup, so ${to} can't take its place`);
    made.set(slot, idOf(to));
  }

  // Temporary, until #168
  const filler = version.fills_free_slot?.[tier];
  if (filler) made.set(carried.also.find((slot) => !slots.has(slot)) ?? fail(`there's no free slot for ${filler}`), idOf(filler));

  // A later part that starts with the clue is a kit for some steps, so the extras are the last part that doesn't
  const sections = sectionsOf(slots);
  const clue = idOf(`Clue scroll (${tier})`);
  const extras = sections.filter(({ first }, i) => i === 0 || slots.get(first * ROW) !== clue).at(-1);
  const afterSetup = rowOf(Math.max(carried.below - 1, ...carried.also)) + 1;
  const add = (names, section) => {
    const later = sections.slice(sections.indexOf(section) + 1);
    for (const name of names ?? []) {
      let slot = Math.max(section.first, afterSetup) * ROW;
      while (made.has(slot)) slot += 1;
      // The parts below it move down a row if that fills the empty row above them
      if (later.length && rowOf(slot) === later[0].first - 1) {
        const from = later[0].first * ROW;
        made = new Map([...made].map(([s, item]) => [s < from ? s : s + ROW, item]));
        for (const part of later) part.first += 1;
      }
      made.set(slot, idOf(name));
    }
  };
  add(version.also_banks?.[tier], extras);
  add(version.also_banks_wilderness?.[tier], sections[0]);

  const unused = version.without?.includes("Max cape") ? String(-items.max_cape) : null;
  return writeLayout({ header: header.filter((entry) => entry !== unused), slots: made });
}

/** Makes one tier's setup page. Only the rows of items change, so comments and the order stay. */
export function makeSetup(text, tier, version, rules) {
  const nameOf = (id) => Object.keys(rules.setup_items).find((name) => rules.setup_items[name] === id);
  const swaps = new Map(swapsFor(tier, version));
  if (version.without?.includes("Max cape")) swaps.set(nameOf(rules.items.max_cape), nameOf(rules.items.construction_cape));
  const found = new Set();
  const made = text.replace(/^( *- \[)(.*)(\])/gm, (_, start, row, end) => {
    const names = row.split(", ").map((entry) => {
      // Death rune/1025 is an amount
      const [name] = entry.split("/");
      if (swaps.has(name)) found.add(name);
      return swaps.get(name) ?? entry;
    });
    return start + names.join(", ") + end;
  });
  const missing = [...swaps.keys()].filter((name) => !found.has(name));
  if (missing.length) throw new Error(`${tier} setup page: ${missing.join(" and ")} isn't in the inventory, so nothing can take its place`);
  // Temporary, until #168
  const filler = version.fills_free_slot?.[tier];
  return filler ? made.replace(/~(?=[^~]*$)/, filler) : made;
}
