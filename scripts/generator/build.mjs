// Runs the generator and saves the unmaxed files. Run it with python scripts/generate_unmaxed.py. With --routes, it also shows each new teleport and the next best one.
//
// It saves nothing and exits with 1 if a step can't be reached, or if its direction could be wrong.

import { writeFileSync } from "node:fs";
import { join } from "node:path";
import { banks, folder, make, root, rules, tags, tiers } from "./load.mjs";
import { serialise } from "./file_formats.js";

const made = tiers.map((tier) => ({ tier, ...make(tier, rules.versions_change.unmaxed, banks.unmaxed[tier]) }));
const notes = made.flatMap((result) => result.notes);

const unreachable = notes.filter((note) => !note.to);
for (const { tier, id, from } of unreachable) {
  console.error(`${tier} ${id}: '${from}' needs an item that unmaxed doesn't have, and scripts/generator/routes/${tier}.json has no other route for it`);
}
const unsure = notes.filter((note) => note.noDirection);
for (const { tier, id, from, to } of unsure) {
  console.error(`${tier} ${id}: '${from}' becomes '${to}', but that direction could be wrong, as scripts/generator/routes/${tier}.json has none for the new route`);
}
if (unreachable.length || unsure.length) process.exit(1);

if (process.argv.includes("--routes")) {
  for (const { tier, id, from, to, ticks, next } of notes) {
    console.log(`${tier} ${id}: ${from}  ->  ${to} (${ticks} ticks${next ? `, then ${next.teleport.name} at ${next.ticks}` : ""})`);
  }
}
for (const { tier, tags: list } of made) writeFileSync(join(root, folder, tier, "details.json"), serialise(list));
const changed = made.flatMap(({ tier, tags: list }) => list.filter((tag, i) => JSON.stringify(tag) !== JSON.stringify(tags[tier][i])));
console.log(`Wrote the unmaxed files. ${changed.length} steps are different from maxed.`);
