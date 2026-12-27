// Compares the generated tags with the files in variants/, or writes them.
//
//   node generator/run.mjs            lists every difference, and exits with 1 if there are any
//   node generator/run.mjs --write    writes the generated tags over the files in variants/
//   node generator/run.mjs --routes   also shows each new teleport, and the next best one

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { generate, readBank, serialise } from "./generate.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (path) => readFileSync(join(root, path), "utf8");
const data = (name) => JSON.parse(read(`generator/${name}.json`));

const [rules, teleports, routes] = ["rules", "teleports", "routes"].map(data);
const options = new Set(process.argv.slice(2));
let different = 0;

for (const name of ["unmaxed"]) {
  const version = data(name);
  const unneeded = new Set(Object.keys(version.exceptions));
  let same = 0;
  const lists = [];
  for (const tier of ["beginner", "easy", "medium", "hard", "elite", "master"]) {
    const [bank, maxedBank] = [`${version.folder}/tags`, "tags"].map((folder) => readBank(read(`${folder}/${tier}/bank.txt`), rules.carriedSlots[tier]));
    const maxed = JSON.parse(read(`tags/${tier}/details.json`));
    const { tags, notes } = generate({ tags: maxed, tier, bank, maxedBank, version, rules, teleports, routes });
    lists.push(...notes);
    // An exception should still change something
    const plain = new Map(generate({ tags: maxed, tier, bank, maxedBank, version: { ...version, exceptions: {} }, rules, teleports, routes }).tags.map((tag) => [tag.id, tag]));
    for (const tag of tags) if (JSON.stringify(tag) !== JSON.stringify(plain.get(tag.id))) unneeded.delete(String(tag.id));

    const path = `${version.folder}/tags/${tier}/details.json`;
    if (options.has("--write")) {
      writeFileSync(join(root, path), serialise(tags));
      continue;
    }
    const current = read(path).replaceAll("\r\n", "\n");
    const expected = new Map(JSON.parse(current).map((tag) => [tag.id, tag]));
    let differs = 0;
    for (const tag of tags) {
      const old = expected.get(tag.id);
      const fields = ["text", "color", "itemIds", "widgetIds"].filter((field) => JSON.stringify(tag[field]) !== JSON.stringify(old?.[field]));
      if (!fields.length) { same += 1; continue; }
      differs += 1;
      console.log(`${tier} ${tag.id}`);
      for (const field of fields) console.log(`    ${field}: ${JSON.stringify(old?.[field])}  ->  ${JSON.stringify(tag[field])}`);
    }
    if (!differs && serialise(tags) !== current) {
      differs = 1;
      console.log(`${tier}: the tags match, but the file is laid out differently`);
    }
    different += differs;
  }
  if (options.has("--routes")) {
    for (const note of lists) {
      const next = note.next ? `, then ${note.next.teleport.name} at ${note.next.ticks}` : "";
      console.log(`${note.tier} ${note.id}: ${note.from}  ->  ${note.to ?? "no route"} (${note.ticks} ticks${next})`);
    }
  }
  for (const id of unneeded) {
    different += 1;
    console.log(`${name}.json: the exception for ${id} isn't needed any more, so remove it`);
  }
  if (!options.has("--write")) console.log(`${name}: ${same} tags are the same as ${version.folder}, and ${different} are different.`);
}
process.exit(different ? 1 : 0);
