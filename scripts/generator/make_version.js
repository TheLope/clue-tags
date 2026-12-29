// Makes everything for one version, such as unmaxed: its setups first, then its bank tags, then its Clue Details.
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.

import { whatToSwap, whereToPut } from "./choose_setups.js";
import { readBank, readSetup } from "./file_formats.js";
import { makeBank, makeSetup } from "./make_setups.js";
import { makeDetails } from "./make_details.js";
import { nameOf } from "./rules.js";

/**
 * version  what it changes, from versions_change in tag_rules.yml. Maxed is {}
 * data     rules, teleports and routes, and maxed's tags, bankTags and setups by tier
 * Returns its bank tags, setup pages and Clue Details by tier, and a note on each tag that got another teleport, or couldn't.
 */
export function makeVersion(version, data) {
  const made = { bankTags: {}, setups: {}, tags: {}, notes: [] };
  for (const tier of Object.keys(data.tags)) {
    const chain = chooseSwap(tier, version, data);
    made.setups[tier] = makeSetup(data.setups[tier], tier, version, chain, data.rules);
    made.bankTags[tier] = bankTagWithExtras(tier, version, chain, data);
    const { tags, notes } = detailsFor(tier, version, readBank(made.bankTags[tier], data.rules.carried_slots[tier]), data);
    made.tags[tier] = tags;
    made.notes.push(...notes);
  }
  return made;
}

/** One tier's Clue Details for a bank tag, which can be the version's own or one with something taken away. */
export function detailsFor(tier, version, bank, { tags, bankTags, rules, teleports, routes }) {
  const maxedBank = readBank(bankTags[tier], rules.carried_slots[tier]);
  return makeDetails({ tags: tags[tier], tier, bank, maxedBank, version, rules, teleports, routes });
}

/** The swaps that would save the most in a setup, or none if it can't be better. */
export function betterSwaps(tier, version, { worn, inventory }, { tags, rules, teleports, routes }) {
  return whatToSwap({ tags: tags[tier], tier, version, worn, inventory: inventory.filter(Boolean), rules, teleports, routes });
}

/** What a version carries instead of maxed's items, as a chain of items that each take the last one's place. Beginner isn't ranked, as it has slots to spare. */
function chooseSwap(tier, version, data) {
  // Temporary, until #170
  if (version.keep_setup?.[tier]) return version.keep_setup[tier];
  const { rules } = data;
  const tiers = Object.keys(rules.ranking.clues);
  if (!version.without?.length || !tiers.includes(tier)) return [];
  // With this version's cape, but before any swap
  const setupOf = (name) => readSetup(makeSetup(data.setups[name], name, version, [], rules));
  const setup = setupOf(tier);
  const others = tiers.filter((other) => other !== tier).map((other) => setupOf(other).inventory);
  return whereToPut({ inventory: setup.inventory, swaps: betterSwaps(tier, version, setup, data), others, tier, rules });
}

/** Besides also_banks, the bank tag has what the steps need, and the item that was left out of the setup if a tag still uses it. */
function bankTagWithExtras(tier, version, chain, data) {
  const { rules, bankTags } = data;
  const needs = data.tags[tier].flatMap(({ id }) => version.step_needs?.[id] ?? []).map((id) => nameOf(id, rules));
  const extras = [...(version.also_banks?.[tier] ?? []), ...needs];
  const without = makeBank(bankTags[tier], tier, version, chain, extras, rules);
  const [leftOut] = chain;
  if (!leftOut || extras.includes(leftOut)) return without;
  const text = makeBank(bankTags[tier], tier, version, chain, [...extras, leftOut], rules);
  const { tags } = detailsFor(tier, version, readBank(text, rules.carried_slots[tier]), data);
  return tags.some((tag) => tag.itemIds?.includes(rules.setup_items[leftOut])) ? text : without;
}
