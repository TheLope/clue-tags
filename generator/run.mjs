// Compares the generated tags with the files in variants/, or writes them.
//
//   node generator/run.mjs            lists every difference, and exits with 1 if there are any
//   node generator/run.mjs --write    writes the generated tags over the files in variants/
//   node generator/run.mjs --setups   also shows what each teleport item saves, in ticks per clue
//   node generator/run.mjs --page     updates the table of those in docs/methodology.md
//   node generator/run.mjs --routes   also shows each new teleport, and the next best one

import { readFileSync, writeFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { generate, readBank, serialise } from "./generate.js";
import { chooseTeleports } from "./setup.js";
import { potionValue } from "./energy.js";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (path) => readFileSync(join(root, path), "utf8");
const data = (name) => JSON.parse(read(`generator/${name}.json`));

const [rules, teleports, routes, setups] = ["rules", "teleports", "routes", "setups"].map(data);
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
/** The methodology page's table of what each teleport item saves, indented to go in a note. */
function worthTable() {
  const tiers = Object.keys(worth);
  const cell = (tier, item) => {
    const saves = worth[tier].worth.find(([other]) => other === item)?.[1];
    return saves === undefined ? "" : `${saves.toFixed(2)}${worth[tier].always.has(item) ? "\\*" : ""}`;
  };
  const items = [...new Set(tiers.flatMap((tier) => worth[tier].worth.map(([item]) => item)))].sort((a, b) => (a < b ? -1 : 1));
  const rows = [["Item", ...tiers.map((tier) => tier[0].toUpperCase() + tier.slice(1))], ["----", ...tiers.map(() => "----")]];
  for (const item of items) rows.push([item, ...tiers.map((tier) => cell(tier, item))]);
  return rows.map((row) => `    | ${row.join(" | ")} |`).join("\n");
}

/** Works out each setup from the tags, and compares it with the carried items in the bank tag. */
function checkSetup(name, version, folder, tier) {
  const bank = readBank(read(`${folder}tags/${tier}/bank.txt`), rules.carriedSlots[tier]);
  const tags = JSON.parse(read(`tags/${tier}/details.json`));
  const has = (teleport) => (teleport.items ?? []).flat().some((item) => bank.carried.has(item));
  const current = new Set(Object.values(teleports).filter(has).map((teleport) => teleport.uses));
  const result = chooseTeleports({ tags, tier, version, setups, rules, teleports, routes, current });
  const only = (a, b) => [...a].filter((item) => !b.has(item));
  const problems = [];
  const undecided = [];
  const disagree = (part, message) => {
    const reason = setups.undecided[`${name} ${tier} ${part}`];
    usedReasons.add(`${name} ${tier} ${part}`);
    if (reason) undecided.push(`${message}. Undecided: ${reason}`);
    else problems.push(message);
  };
  if (!result.tied) {
    disagree("teleports", `carrying ${only(result.best, current).join(", ")} instead of ${only(current, result.best).join(", ") || "nothing"} saves ${(result.currentCost - result.cost).toFixed(2)} ticks per clue`);
  }
  // A stamina potion should save more than the item that would take its slot. If it isn't carried, it should save less than the weakest item
  const energy = potionValue({ tags, tier, setups, teleports, routes });
  const carriesPotion = setups.energy.potions.some((item) => bank.carried.has(item));
  const [weakestName, weakestSaves] = result.weakest;
  const versus = `a stamina potion saves ${energy.saves.toFixed(2)} ticks per clue, and ${weakestName} saves ${weakestSaves.toFixed(2)}`;
  // Slots are only left empty if nothing is worth putting in them
  const { empty = 0 } = setups.tiers[tier];
  if (empty && result.nextBest[1] > setups.worthFilling) disagree("empty slots", `there are ${empty} empty slots, and ${result.nextBest[0]} would save ${result.nextBest[1].toFixed(2)} ticks per clue in one`);
  // With the Explorer's ring it depends on how many you do in a day, so there's no single answer
  const wrong = carriesPotion ? energy.saves < result.nextBest[1] - 1e-9 : energy.saves > weakestSaves + 1e-9;
  if (!energy.ring && !(empty && carriesPotion) && wrong) disagree("energy", versus);

  // Everything carried should have a reason
  const setup = setups.tiers[tier];
  const fixed = setup.fixed.filter((entry) => !version.withoutInTier?.[tier]?.includes(entry.name));
  const teleportItems = Object.values(teleports).filter((t) => result.chosen.has(t.uses)).flatMap((t) => (t.items ?? []).flat());
  if (undecided.length) for (const t of Object.values(teleports)) if (current.has(t.uses)) teleportItems.push(...(t.items ?? []).flat());
  const explained = new Set([...teleportItems, ...result.stepItems, ...fixed.map((entry) => entry.item), ...Object.values(setup.gear), ...(setup.runes ?? []), ...(setup.spare ?? [])]);
  for (const item of only(bank.carried, explained)) problems.push(`item ${item} is carried, but nothing explains it`);
  for (const { name: label, item } of fixed) if (!bank.carried.has(item)) problems.push(`${label} (${item}) should be carried, but isn't`);

  const swaps = only(result.best, current);
  const note = result.tied && swaps.length ? `, though ${swaps.join(", ")} would do just as well as ${only(current, result.best).join(", ")}` : "";
  console.log(`${name} ${tier} setup: ${problems.length ? "different" : `matches${undecided.length ? " apart from what's undecided" : ""}, with ${result.slots} slots for teleports and ${empty ? `${empty} empty` : `${version.free?.[tier] ?? setup.free} free`}${note}`}`);
  for (const problem of [...problems, ...undecided]) console.log(`    ${problem}`);
  if (options.has("--setups")) console.log(`    Run energy: ${versus}${energy.ring ? `, but only after the Explorer's ring's ${energy.ring} refills` : ""}`);
  if (name === "maxed") worth[tier] = result;
  if (options.has("--setups")) {
    console.log(`    ${result.compared} steps compared. The next item would be ${result.nextBest[0]}, saving ${result.nextBest[1].toFixed(2)}`);
    // Items on steps that can't be compared are kept whatever they save
    for (const [item, saves] of result.worth) console.log(`    ${saves.toFixed(2).padStart(6)}  ${item}${result.always.has(item) ? " (kept)" : ""}`);
  }
  return problems.length;
}

const worth = {};
const usedReasons = new Set(["about"]);
if (!options.has("--write")) {
  for (const tier of Object.keys(setups.tiers)) different += checkSetup("maxed", { without: [], has: [] }, "", tier);
  for (const tier of Object.keys(setups.tiers)) different += checkSetup("unmaxed", data("unmaxed"), "variants/unmaxed/", tier);

  for (const key of Object.keys(setups.undecided)) {
    if (!usedReasons.has(key)) {
      console.log(`"${key}" in setups.json isn't needed any more`);
      different++;
    }
  }

  const page = "docs/methodology.md";
  const text = read(page).replaceAll("\r\n", "\n");
  if (!text.includes(`\n${worthTable()}\n\n`)) {
    if (options.has("--page")) {
      writeFileSync(join(root, page), text.replace(/    \| Item \| (Beginner|Easy) \|.*\n(    \|.*\n)*/, () => `${worthTable()}\n`));
      console.log(`Updated the table in ${page}`);
    } else {
      console.log(`The table of what each item saves in ${page} is out of date. Run this again with --page to update it.`);
      different++;
    }
  }
}
process.exit(different ? 1 : 0);
