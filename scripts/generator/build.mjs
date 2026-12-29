// Writes the unmaxed tags, bank tags and setup pages. Run it with python scripts/generate_unmaxed.py. With --routes, it also shows each new teleport and the next best one.
//
// It writes nothing and exits with 1 if a step can't be reached.

import { mkdirSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { banks, bankTags, folder, make, root, rules, setups, tags, tiers } from "./load.mjs";
import { serialise } from "./file_formats.js";

const made = tiers.map((tier) => ({ tier, ...make(tier, rules.versions_change.unmaxed, banks.unmaxed[tier]) }));
const notes = made.flatMap((result) => result.notes);

const unreachable = notes.filter((note) => !note.to);
for (const { tier, id, from } of unreachable) {
  console.error(`${tier} ${id}: '${from}' needs an item that unmaxed doesn't have, and scripts/generator/routes.json has no other route for it`);
}
if (unreachable.length) process.exit(1);

if (process.argv.includes("--routes")) {
  for (const { tier, id, from, to, ticks, next } of notes) {
    console.log(`${tier} ${id}: ${from}  ->  ${to} (${ticks} ticks${next ? `, then ${next.teleport.name} at ${next.ticks}` : ""})`);
  }
}
const files = { ...setups };
for (const { tier, tags: list } of made) {
  files[`tags/${tier}/details.json`] = serialise(list);
  files[`tags/${tier}/bank.txt`] = bankTags[tier];
}
for (const [path, text] of Object.entries(files)) {
  const file = join(root, folder, path);
  mkdirSync(dirname(file), { recursive: true });
  writeFileSync(file, text);
}
const changed = made.flatMap(({ tier, tags: list }) => list.filter((tag, i) => JSON.stringify(tag) !== JSON.stringify(tags[tier][i])));
console.log(`Wrote the unmaxed tags. ${changed.length} steps are different from maxed.`);
