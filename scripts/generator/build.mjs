// Runs the generator and saves the unmaxed files. Run it with python scripts/generate_unmaxed.py. With --routes, it also shows each new teleport and the next best one.
//
// It saves nothing and exits with 1 if a step can't be reached, or if its direction could be wrong.

import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { serialise } from "./file_formats.js";
import { data, makeUnmaxed, root, setupPath, tiers } from "./load.mjs";

const made = makeUnmaxed();

const unreachable = made.notes.filter((note) => !note.to);
for (const { tier, id, from } of unreachable) {
  console.error(`${tier} ${id}: '${from}' needs an item that unmaxed doesn't have, and scripts/generator/routes/${tier}.json has no other route for it`);
}
const unsure = made.notes.filter((note) => note.noDirection);
for (const { tier, id, from, to } of unsure) {
  console.error(`${tier} ${id}: '${from}' becomes '${to}', but that direction could be wrong, as scripts/generator/routes/${tier}.json has none for the new route`);
}
if (unreachable.length || unsure.length) process.exit(1);

if (process.argv.includes("--routes")) {
  for (const { tier, id, from, to, ticks, next } of made.notes) {
    console.log(`${tier} ${id}: ${from}  ->  ${to} (${ticks} ticks${next ? `, then ${next.teleport.name} at ${next.ticks}` : ""})`);
  }
}

const files = tiers.flatMap((tier) => [
  [`tags/${tier}/details.json`, serialise(made.tags[tier])],
  [`tags/${tier}/bank.txt`, made.bankTags[tier]],
  [setupPath(tier), made.setups[tier]],
]);
for (const [path, text] of files) {
  const file = join(root, "variants/unmaxed", path);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, text);
}

const changed = tiers.flatMap((tier) => made.tags[tier].filter((tag, i) => JSON.stringify(tag) !== JSON.stringify(data.tags[tier][i])));
console.log(`Wrote the unmaxed files. ${changed.length} steps are different from maxed.`);
