// Reads everything the generator needs. The rules come from scripts/generate_unmaxed.py on standard input, as Node can't read YAML.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { makeTags } from "./make_tags.js";
import { inventoryOf, whatToSwap, whereToPut } from "./choose_setups.js";
import { makeBank, makeSetup } from "./make_setups.js";
import { readBank } from "./file_formats.js";
import { describe } from "./teleports.js";

if (process.stdin.isTTY) {
  console.error("Run python scripts/generate_unmaxed.py instead, which passes tag_rules.yml to this.");
  process.exit(1);
}

export const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
export const rules = JSON.parse(readFileSync(0, "utf8"));
export const tiers = Object.keys(rules.steps);
export const folder = "variants/unmaxed";

const read = (path) => readFileSync(join(root, path), "utf8");
export const routes = JSON.parse(read("scripts/generator/routes.json"));
export const teleports = describe(JSON.parse(read("scripts/generator/teleports.json")), rules);

const byTier = (load) => Object.fromEntries(tiers.map((tier) => [tier, load(tier)]));
export const tags = byTier((tier) => JSON.parse(read(`tags/${tier}/details.json`)));
export const maxedBanks = byTier((tier) => read(`tags/${tier}/bank.txt`));
const setupPath = (tier) => `docs/bank/data/${tier}.yml`;
export const maxedSetups = byTier((tier) => read(setupPath(tier)));

/** Shows a mistake in the rules without the code around it. */
function orStop(run) {
  try {
    return run();
  } catch (error) {
    console.error(error.message);
    process.exit(1);
  }
}

export const inventories = Object.fromEntries(Object.keys(rules.ranking.clues).map((tier) => [tier, inventoryOf(maxedSetups[tier])]));

const nameOf = (id) => Object.keys(rules.setup_items).find((name) => rules.setup_items[name] === id);
const forVersion = (inventory, version) =>
  inventory.map((name) => (version.without.includes("Max cape") && name === nameOf(rules.items.max_cape) ? nameOf(rules.items.construction_cape) : name));

/** The swaps that would save the most in a setup, or none if it can't be better. */
export function betterSwaps(tier, version, inventory) {
  const worn = [...maxedSetups[tier].matchAll(/^ {4}\w+: (.*)$/gm)].map(([, name]) => name.trim()).filter((name) => name in rules.setup_items);
  const canDrop = inventory.filter(Boolean);
  return whatToSwap({ tags: tags[tier], tier, version, carried: [...canDrop, ...worn], canDrop, rules, teleports, routes });
}

/** What a version carries instead of maxed's items in one tier, as a chain of items that each take the last one's place. */
export function chooseSwap(tier, version) {
  if (!inventories[tier]) return [];
  const inventory = forVersion(inventories[tier], version);
  const others = Object.keys(inventories).filter((other) => other !== tier).map((other) => forVersion(inventories[other], version));
  return whereToPut({ inventory, swaps: betterSwaps(tier, version, inventory), others, tier, rules });
}

/** A version's bank tag in one tier. The item it left out of the setup is in it too, if a tag still uses it. */
function bankTagOf(tier, version) {
  const [leftOut] = version.setup_swaps[tier];
  const withExtra = (names) => makeBank(maxedBanks[tier], tier, { ...version, also_banks: { ...version.also_banks, [tier]: names } }, rules);
  const extras = version.also_banks[tier] ?? [];
  if (!leftOut) return withExtra(extras);
  const text = withExtra([...extras, leftOut]);
  const uses = make(tier, version, readBank(text, rules.carried_slots[tier])).tags.some((tag) => tag.itemIds?.includes(rules.setup_items[leftOut]));
  return uses ? text : withExtra(extras);
}

/** Generates one tier. The bank tag is the version's own, or one with something taken away. */
export const make = (tier, version, bank) =>
  makeTags({ tags: tags[tier], tier, bank, maxedBank: maxedBank(tier), version, rules, teleports, routes });
const maxedBank = (tier) => readBank(maxedBanks[tier], rules.carried_slots[tier]);

export const unmaxed = { ...rules.versions_change.unmaxed };
unmaxed.setup_swaps = byTier((tier) => chooseSwap(tier, unmaxed));

/** Unmaxed's bank tags by tier, and its setup pages by path. */
export const bankTags = byTier((tier) => orStop(() => bankTagOf(tier, unmaxed)));
export const setups = Object.fromEntries(tiers.map((tier) => [setupPath(tier), orStop(() => makeSetup(maxedSetups[tier], tier, unmaxed, rules))]));

const readBanks = (texts) => byTier((tier) => readBank(texts[tier], rules.carried_slots[tier]));
export const banks = { maxed: readBanks(maxedBanks), unmaxed: readBanks(bankTags) };
