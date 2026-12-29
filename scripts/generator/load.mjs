// Reads everything the generator needs. The rules come from scripts/generate_unmaxed.py on standard input, as Node can't read YAML.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { makeTags } from "./make_tags.js";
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
const unmaxed = rules.versions_change.unmaxed;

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

/** Unmaxed's bank tags by tier, and its setup pages by path. */
export const bankTags = byTier((tier) => orStop(() => makeBank(maxedBanks[tier], tier, unmaxed, rules)));
export const setups = Object.fromEntries(tiers.map((tier) => [setupPath(tier), orStop(() => makeSetup(maxedSetups[tier], tier, unmaxed, rules))]));

const readBanks = (texts) => byTier((tier) => readBank(texts[tier], rules.carried_slots[tier]));
export const banks = { maxed: readBanks(maxedBanks), unmaxed: readBanks(bankTags) };

/** Generates one tier. The bank tag is the version's own, or one with something taken away. */
export const make = (tier, version, bank) => makeTags({ tags: tags[tier], tier, bank, maxedBank: banks.maxed[tier], version, rules, teleports, routes });
