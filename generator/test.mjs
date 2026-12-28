// Looks for edge cases, by taking away one teleport item at a time from maxed and unmaxed.
//
//   node generator/test.mjs           exits with 1 if any generated tag is broken
//   node generator/test.mjs --list    also lists the steps that can only be reached with one item

import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";
import { format, generate, parse, readBank, serialise } from "./generate.js";
import { typeOf } from "./setup.js";
import { why } from "./why.mjs";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (path) => readFileSync(join(root, path), "utf8");
const [rules, teleports, routes, unmaxed, settled, setups] = ["rules", "teleports", "routes", "unmaxed", "settled", "setups"].map((name) => JSON.parse(read(`generator/${name}.json`)));
const TIERS = ["beginner", "easy", "medium", "hard", "elite", "master"];
const MAX_CAPE = rules.items.maxCape;
const maxed = { without: [], has: [], swaps: {}, exceptions: {} };

const problems = new Map();
const report = (problem, where) => problems.set(problem, [...(problems.get(problem) ?? []), where]);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const hasDuplicates = (list = []) => new Set(list.map((entry) => JSON.stringify(entry))).size !== list.length;

const load = (folder) => Object.fromEntries(TIERS.map((tier) => [tier, readBank(read(`${folder}tags/${tier}/bank.txt`), rules.carriedSlots[tier])]));
const tags = Object.fromEntries(TIERS.map((tier) => [tier, JSON.parse(read(`tags/${tier}/details.json`))]));
const [maxedBanks, unmaxedBanks] = [load(""), load("variants/unmaxed/")];
const make = (tier, bank, version) => generate({ tags: tags[tier], tier, bank, maxedBank: maxedBanks[tier], version, rules, teleports, routes });

for (const tier of TIERS) {
  for (const tag of tags[tier]) if (format(parse(tag.text)) !== tag.text) report("can't be read and written back", tag.text);
  if (serialise(make(tier, maxedBanks[tier], maxed).tags) !== serialise(tags[tier])) report("nothing was taken away, but tags change", tier);
}

// A direction says where to click first, so it's within one compass step of the furthest spot you can click on the route
const COMPASS_ORDER = ["n", "ne", "e", "se", "s", "sw", "w", "nw"];
const LANDMARKS = ["wall", "gate", "around", "bank", "stair", "exit"];
const clicks = JSON.parse(read("generator/clicks.json"));
for (const folder of ["tags", `${unmaxed.folder}/tags`]) {
  for (const tier of TIERS) {
    for (const { id, text } of JSON.parse(read(`${folder}/${tier}/details.json`))) {
      const [name, words = ""] = text.split(": ");
      const [word, next] = words.replace(/[-+]/g, "").split(" ");
      const wanted = clicks[id]?.[name.replace(/^\+/, "").replace(/^[1-4] /, "")];
      if (!wanted || !COMPASS_ORDER.includes(word) || LANDMARKS.includes(next)) continue;
      const apart = Math.abs(COMPASS_ORDER.indexOf(word) - COMPASS_ORDER.indexOf(wanted));
      if (Math.min(apart, 8 - apart) > 1) report("direction isn't where you click first", `${folder} ${id}: ${text}, but the route goes ${wanted}`);
    }
  }
}

for (const step of why()) {
  if (!step.rule) report("no rule explains", `${step.tier} ${step.id}: ${step.text} takes ${step.ticks} ticks, and ${step.best.key} takes ${step.best.ticks}. See why.mjs`);
}
for (const [id, { teleport, rule, reason }] of Object.entries(settled.steps)) {
  if (!(rule in settled.rules) && rule !== "minigames") report("settled by an unknown rule", `${id}: ${rule}`);
  const tag = TIERS.flatMap((tier) => tags[tier]).find((entry) => entry.id === Number(id));
  if (!tag?.text.replace("+", "").startsWith(teleport)) report("already settled, but the tag says something else", `${id}: ${tag?.text}, not ${teleport} (${reason})`);
}

// Every step that can come up should be counted once, in the right type
for (const [name, { steps, ids }] of Object.entries(setups.clues.master.types)) {
  const found = tags.master.filter((tag) => ids.some(([first, last]) => tag.id >= first && tag.id <= last) && !parse(tag.text).unobtainable);
  if (found.length !== steps) report("wrong number of steps", `master ${name}: ${found.length} tags, but setups.json says ${steps}`);
}
for (const tag of tags.master) {
  const cryptic = tag.id >= setups.skippedCryptics[0] && tag.id <= setups.skippedCryptics[1];
  if (!cryptic && !typeOf(tag.id, setups.clues.master.types)) report("step without a type", `master ${tag.id}: ${tag.text}`);
}

const isKnown = (name, version) => {
  const plain = name.replace(/^[1-4] /, "");
  return plain in teleports || `${plain} tablet` in teleports || /^(BOAT|BANK|GLIDE)/.test(plain) || Object.values(version.swaps).includes(plain);
};

const notItems = ["House", "Spell", "Minigame", "Boat", "Max cape", "Construction cape"];
const uses = [...new Set(Object.values(teleports).map((teleport) => teleport.uses))].filter((name) => !notItems.includes(name));
// The sword also cuts webs, so some steps need it whichever way you get there. Falo can ask for the hilt, and the scroll book has
// its own Revenant cave teleports
const alsoForSteps = ["Wilderness sword", "Ghommal's hilt", "Revenant cave scroll"];
const onlyWay = new Map();
let changed = 0;

for (const [name, banks, base] of [["maxed", maxedBanks, maxed], ["unmaxed", unmaxedBanks, unmaxed]]) {
  for (const item of uses) {
    const gone = new Set(Object.values(teleports).filter((teleport) => teleport.uses === item).flatMap((teleport) => (teleport.items ?? []).flat()));
    const version = { ...base, without: [...base.without, item], has: base.has.filter((other) => other !== item) };
    for (const tier of TIERS) {
      const without = (items) => new Set([...items].filter((id) => !gone.has(id)));
      const bank = { all: without(banks[tier].all), carried: without(banks[tier].carried) };
      make(tier, bank, version).tags.forEach((tag, i) => {
        const before = tags[tier][i];
        const where = `${name} without ${item}, ${tier} ${tag.id}: ${before.text}  ->  ${tag.text}`;
        if (tag.text.startsWith("No route")) return onlyWay.set(tag.id, `${tier} ${tag.id}: ${before.text}`);
        const items = tag.itemIds ?? [];
        if (before.text.includes(": ") && !parse(before.text).unobtainable && !alsoForSteps.includes(item) && items.some((id) => gone.has(id))) report("highlights an item that was taken away", where);
        if (same(tag, before)) return;
        changed += 1;
        const [parts, old] = [parse(tag.text), parse(before.text)];
        if (format(parts) !== tag.text || /undefined|null| {2}|:\s*$/.test(tag.text)) report("broken text", where);
        if (hasDuplicates(items) || hasDuplicates(tag.widgetIds)) report("highlights something twice", where);
        if (version.without.includes("Max cape") && items.includes(MAX_CAPE)) report("highlights the Max cape in unmaxed", where);
        if (old.degear && !parts.degear) report("doesn't degear any more", where);
        if (parts.degear && !/entrana|naked/i.test(tag.text) && tag.color !== rules.wilderness.colour) report("risky, but not red", where);
        if (parts.banks && !old.banks && parts.words.some((word) => word.startsWith("+"))) report("has two + signs", where);
        if (/^[1-4] /.test(parts.teleport) && rules.spellbook[tier] === 1) report("needs Spellbook Swap, which isn't on this spellbook", where);
        if (parts.teleport !== old.teleport && !isKnown(parts.teleport, version)) report("unknown teleport", where);
      });
    }
  }
}

for (const [problem, list] of problems) {
  console.log(`${problem}: ${list.length}`);
  for (const where of list.slice(0, 10)) console.log(`    ${where}`);
}
console.log(`Took away ${uses.length} items one at a time, which changed ${changed} tags: ${problems.size ? `${problems.size} kinds of problem` : "no problems"}.`);
console.log(`${onlyWay.size} steps have no other measured route when their item is gone.`);
if (process.argv.includes("--list")) for (const step of onlyWay.values()) console.log(`    ${step}`);
process.exit(problems.size ? 1 : 0);
