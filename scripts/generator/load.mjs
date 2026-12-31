// Opens every file the generator needs. The rules come from scripts/generate_unmaxed.py on standard input, as Node can't read YAML.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { makeVersion } from "./make_version.js";
import { describe } from "./teleports.js";

if (process.stdin.isTTY) {
  console.error("Run python scripts/generate_unmaxed.py instead, which passes tag_rules.yml to this.");
  process.exit(1);
}

export const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
const read = (path) => readFileSync(join(root, path), "utf8");

export const rules = JSON.parse(readFileSync(0, "utf8"));
export const tiers = Object.keys(rules.steps);
export const setupPath = (tier) => `docs/bank/data/${tier}.yml`;
const byTier = (load) => Object.fromEntries(tiers.map((tier) => [tier, load(tier)]));
export const routesPath = (tier) => `scripts/generator/routes/${tier}.json`;
export const routesByTier = byTier((tier) => JSON.parse(read(routesPath(tier))));

/** The rules and measurements, and maxed's files by tier. */
export const data = {
  rules,
  teleports: describe(JSON.parse(read("scripts/generator/teleports.json")), rules),
  routes: Object.assign({}, ...Object.values(routesByTier)),
  tags: byTier((tier) => JSON.parse(read(`tags/${tier}/details.json`))),
  bankTags: byTier((tier) => read(`tags/${tier}/bank.txt`)),
  setups: byTier((tier) => read(setupPath(tier))),
};

export const unmaxed = rules.versions_change.unmaxed;

/** Everything for unmaxed. A mistake in the rules is shown without the code around it. */
export function makeUnmaxed() {
  try {
    return makeVersion(unmaxed, data);
  } catch (error) {
    if (error.name !== "RulesError") throw error;
    console.error(error.message);
    process.exit(1);
  }
}
