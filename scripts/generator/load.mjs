// Opens every file the generator needs. The rules come from scripts/generate_unmaxed.py on standard input, as Node can't read YAML.

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { makeDetails } from "./make_details.js";
import { readBank } from "./file_formats.js";
import { describe } from "./teleports.js";

if (process.stdin.isTTY) {
  console.error("Run python scripts/generate_unmaxed.py instead, which passes tag_rules.yml to this.");
  process.exit(1);
}

export const root = join(dirname(fileURLToPath(import.meta.url)), "..", "..");
export const rules = JSON.parse(readFileSync(0, "utf8"));
export const tiers = Object.keys(rules.steps);
export const folder = "variants/unmaxed/tags";

const read = (path) => readFileSync(join(root, path), "utf8");
export const teleports = describe(JSON.parse(read("scripts/generator/teleports.json")), rules);

const byTier = (load) => Object.fromEntries(tiers.map((tier) => [tier, load(tier)]));
export const routesPath = (tier) => `scripts/generator/routes/${tier}.json`;
export const routesByTier = byTier((tier) => JSON.parse(read(routesPath(tier))));
export const routes = Object.assign({}, ...Object.values(routesByTier));
const banksIn = (path) => byTier((tier) => readBank(read(`${path}/${tier}/bank.txt`), rules.carried_slots[tier]));
export const tags = byTier((tier) => JSON.parse(read(`tags/${tier}/details.json`)));
export const banks = { maxed: banksIn("tags"), unmaxed: banksIn(folder) };

/** Generates one tier. The bank tag is the version's own, or one with something taken away. */
export const make = (tier, version, bank) => makeDetails({ tags: tags[tier], tier, bank, maxedBank: banks.maxed[tier], version, rules, teleports, routes });
