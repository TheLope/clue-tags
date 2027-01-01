// Looks for edge cases, by taking away one teleport item at a time from maxed and unmaxed. Run it with python scripts/generate_unmaxed.py --test.
//
// It exits with 1 if any generated tag is broken. With --list, it also lists the steps that can only be reached with one item,
// and the ones that would need a direction.

import { readFileSync } from "node:fs";
import { join } from "node:path";
import { howCommon } from "./choose_setups.js";
import { format, parse, readBank, readSetup, serialise, serialiseRoutes } from "./file_formats.js";
import { data, makeUnmaxed, root, routesByTier, routesPath, rules, tiers, unmaxed } from "./load.mjs";
import { betterSwaps, makeVersion, detailsFor } from "./make_version.js";
import { canCast, nameOf } from "./rules.js";
import { keyOf } from "./teleports.js";

const { tags, teleports } = data;
const versions = { maxed: {}, unmaxed };
const files = { maxed: data, unmaxed: makeUnmaxed() };
const problems = new Map();
const report = (problem, where) => problems.set(problem, [...(problems.get(problem) ?? []), where]);
const same = (a, b) => JSON.stringify(a) === JSON.stringify(b);
const hasDuplicates = (list = []) => new Set(list.map((entry) => JSON.stringify(entry))).size !== list.length;

// Each tier's routes should be in its own file, with the fastest first, and the same for teleports that land in the same place
for (const tier of tiers) {
  const routes = routesByTier[tier];
  const steps = new Set(tags[tier].map(({ id }) => String(id)));
  for (const id of Object.keys(routes)) if (!steps.has(id)) report("isn't a step in that tier", `${id} in ${routesPath(tier)}`);
  if (readFileSync(join(root, routesPath(tier)), "utf8").replaceAll("\r\n", "\n") !== serialiseRoutes(routes, teleports)) {
    report("isn't in order. Run python scripts/generate_unmaxed.py --sort-routes", routesPath(tier));
  }
  for (const [id, list] of Object.entries(routes)) {
    const first = {};
    for (const [name, route] of Object.entries(list)) {
      const { lands } = teleports[name];
      if (!lands) continue;
      const other = (first[JSON.stringify(lands)] ??= name);
      if (!same(list[other], route)) report("lands in the same place, but has another route", `${tier} ${id}: ${other} and ${name}`);
    }
  }
}

// Taking nothing away shouldn't change anything
const nothingChanged = makeVersion({}, data);
for (const tier of tiers) {
  for (const tag of tags[tier]) if (format(parse(tag.text)) !== tag.text) report("can't be read and written back", tag.text);
  if (serialise(nothingChanged.tags[tier]) !== serialise(tags[tier])) report("nothing was taken away, but tags change", tier);
  if (nothingChanged.bankTags[tier] !== data.bankTags[tier].trim()) report("nothing was taken away, but the bank tag changes", tier);
  if (nothingChanged.setups[tier] !== data.setups[tier]) report("nothing was taken away, but the setup changes", tier);
}

// Both setups should carry the items that save the most
for (const [name, version] of Object.entries({ maxed: { has: ["Max cape"] }, unmaxed })) {
  for (const tier of Object.keys(rules.ranking.clues)) {
    if (version.keep_setup?.[tier]) continue;
    const [swap] = betterSwaps(tier, version, readSetup(files[name].setups[tier]), data);
    if (swap) report("another item would save more", `${name} ${tier}: ${swap.add} instead of ${swap.drop} saves ${swap.saves.toFixed(2)} ticks per clue`);
  }
}
for (const [tier, items] of Object.entries(rules.ranking.not_worth_adding)) {
  // Each item that's left out as it saves too little should still save something
  const without = { ...data, rules: { ...rules, ranking: { ...rules.ranking, not_worth_adding: {} } } };
  const swaps = Object.entries({ maxed: { has: ["Max cape"] }, unmaxed }).flatMap(([name, version]) => betterSwaps(tier, version, readSetup(files[name].setups[tier]), without));
  for (const item of Object.keys(items)) if (!swaps.some(({ add }) => add === item)) report("is in not_worth_adding, but wouldn't save anything", `${tier}: ${item}`);
}

// Every spell a tag uses should have its runes in the setup
for (const [name, { tags: made, setups }] of Object.entries({ maxed: data, unmaxed: files.unmaxed })) {
  for (const tier of tiers) {
    const { inventory } = readSetup(setups[tier]);
    for (const tag of made[tier]) {
      const key = keyOf(tag, parse(tag.text).teleport ?? "", teleports);
      if (teleports[key] && !canCast(key, teleports[key], (rune) => inventory.includes(rune), rules)) report("uses a spell without its runes", `${name} ${tier} ${tag.id}: ${tag.text}`);
    }
  }
}

const detailsForMaxed = (tier) => detailsFor(tier, { has: ["Max cape"] }, readBank(data.bankTags[tier], rules.carried_slots[tier]), data);
const kindOf = (tag) => teleports[parse(tag.text).teleport]?.uses;

// Every maxed tag should use the fastest teleport, unless slower_on_purpose says why not
for (const tier of tiers) {
  const { betterTeleport } = detailsForMaxed(tier);
  for (const tag of tags[tier]) {
    const better = betterTeleport(tag);
    const isListed = tag.id in rules.slower_on_purpose;
    if (better && !isListed) report("another teleport looks faster", `${tier} ${tag.id}: ${tag.text} takes ${better.now.ticks} ticks, and ${better.best.key} takes ${better.best.ticks}`);
    if (!better && isListed) report("is in slower_on_purpose, but nothing looks faster", `${tier} ${tag.id}: ${tag.text}`);
  }
}

// The same with items that aren't in the tier's bank tag yet. They have to save a bit more to be added
for (const tier of tiers) {
  const { all, carried } = readBank(data.bankTags[tier], rules.carried_slots[tier]);
  const isNew = ({ items = [] }) => !items.flat().some((item) => all.has(item));
  const newItems = new Set(Object.values(teleports).filter(isNew).flatMap(({ items = [] }) => items.flat()));
  const { betterTeleport } = detailsFor(tier, { has: ["Max cape"] }, { all: new Set([...all, ...newItems]), carried }, data);
  for (const tag of tags[tier]) {
    const better = betterTeleport(tag);
    if (!better || tag.id in rules.slower_on_purpose || better.saves < rules.costs.new_item) continue;
    if (better.best.itemIds.some((item) => newItems.has(item))) report("an item that isn't in the bank tag looks faster", `${tier} ${tag.id}: ${tag.text} would save ${better.saves} ticks with ${better.best.key}`);
  }
}

/** What using the cooldown costs: the ticks these steps would save on average while you wait for it. */
function cooldownCosts(steps, tier) {
  const wait = rules.minigame_cooldown / rules.pace[tier];
  const total = (amount) => steps.reduce((sum, step) => sum + amount(step), 0);
  return (wait * total(({ chance, saves }) => chance * saves)) / (1 + wait * total(({ chance }) => chance));
}

// Minigame teleports share a cooldown, so a step only uses one if it saves more than that costs
for (const tier of tiers) {
  const { savings } = detailsForMaxed(tier);
  const clues = rules.ranking.clues[tier] ?? { steps: 2, out_of: rules.steps[tier] };
  const perClue = clues.types?.length + 1 || clues.steps;  // Master's cryptics aren't one of the types
  const steps = tags[tier].map((tag) => ({
    tag,
    isUsed: kindOf(tag) === "Minigame",
    saves: Math.max(0, ...savings(tag, "Minigame").map(({ saves }) => saves)),
    chance: howCommon(tag.id, clues).chance / perClue,
  })).filter(({ isUsed, saves }) => isUsed || saves > 0).sort((a, b) => b.saves - a.saves);
  const worthIt = [];
  for (const step of steps) {
    const where = `${tier} ${step.tag.id}: ${step.tag.text} saves ${step.saves} ticks`;
    if (step.saves === Infinity) report("needs another route, to see what its minigame teleport saves", where);
    const costs = cooldownCosts(worthIt, tier);
    const isWorthIt = step.saves > costs;
    if (isWorthIt) worthIt.push(step);
    if (step.isUsed !== isWorthIt) report(isWorthIt ? "should use a minigame teleport" : "shouldn't use a minigame teleport", `${where}, and the cooldown costs ${costs.toFixed(1)}`);
  }
  if (process.argv.includes("--list") && steps.length) console.log(`${tier}: the minigame cooldown costs ${cooldownCosts(worthIt, tier).toFixed(1)} ticks. ${steps.map(({ tag, saves, isUsed }) => `${tag.id} saves ${saves}${isUsed ? "" : " (not used)"}`).join(", ")}`);
}

/** How many ticks per clue each dock saves in these tiers, if you do as many of each. A dock that no tag uses is compared with the tags. */
function docksFor(group) {
  const [used, others] = [{}, {}];
  for (const tier of group) {
    const { savings } = detailsForMaxed(tier);
    for (const tag of tags[tier]) {
      const { chance } = howCommon(tag.id, rules.ranking.clues[tier]);
      const own = parse(tag.text).teleport;
      const found = savings(tag, "Boat");
      const now = found.find(({ key }) => key === own)?.saves ?? 0;
      if (now) used[own] = (used[own] ?? 0) + chance * now;
      for (const { key, saves } of found) if (saves > now) others[key] = (others[key] ?? 0) + chance * (saves - now);
    }
  }
  return { used, others };
}

// Master has its own five boats. This doesn't fail, as it depends on how many clues of each tier you do, and moving a boat takes time
const betterDocks = [["easy", "medium", "hard", "elite"], ["master"]].flatMap((group) => {
  const { used, others } = docksFor(group);
  const [worst, least] = Object.entries(used).sort(([, a], [, b]) => a - b)[0];
  const better = Object.entries(others).filter(([key, saves]) => !(key in used) && saves > least);
  return better.map(([key, saves]) => `${key} would save ${saves.toFixed(2)} ticks per clue, and ${worst} saves ${least.toFixed(2)}`);
});

// A skill cape that isn't in a bank tag shouldn't give a faster route
const capes = new Set(Object.values(teleports).filter(({ uses }) => unmaxed.has.includes(uses)).flatMap(({ items = [] }) => items.flat()));
for (const tier of tiers) {
  const { all, carried } = readBank(files.unmaxed.bankTags[tier], rules.carried_slots[tier]);
  if (unmaxed.missing_capes?.includes(tier)) continue;
  for (const cape of [...capes].filter((item) => !all.has(item))) {
    const better = detailsFor(tier, unmaxed, { all: new Set(all).add(cape), carried }, data).tags.filter((tag) => tag.itemIds?.includes(cape));
    for (const tag of better) report("a cape should be in also_banks", `${tier} ${tag.id}: ${tag.text} with the ${nameOf(cape, rules)}`);
  }
}

const isKnown = (name, version) => {
  const plain = name.replace(/^[1-4] /, "");
  return plain in teleports || `${plain} tablet` in teleports || /^(BOAT|BANK|GLIDE)/.test(plain) || Object.values(version.same_place ?? {}).includes(plain);
};

/** Everything that can be wrong with a tag that changed. */
function check(tag, before, tier, version, where) {
  const items = tag.itemIds ?? [];
  const [parts, old] = [parse(tag.text), parse(before.text)];
  if (format(parts) !== tag.text || /undefined|null| {2}|:\s*$/.test(tag.text)) report("broken text", where);
  if (hasDuplicates(items) || hasDuplicates(tag.widgetIds)) report("highlights something twice", where);
  if (version.without.includes("Max cape") && items.includes(rules.items.max_cape)) report("highlights the Max cape without having it", where);
  if (old.degear && !parts.degear) report("doesn't degear any more", where);
  if (parts.degear && !rules.rewriting.not_wilderness.some((word) => tag.text.toLowerCase().includes(word)) && tag.color !== rules.wilderness_colour) report("risky, but not red", where);
  if (parts.banks && !old.banks && parts.words.some((word) => word.startsWith("+"))) report("has two + signs", where);
  if (/^[1-4] /.test(parts.teleport) && rules.spellbook[tier] === 1) report("needs Spellbook Swap, which isn't on this spellbook", where);
  if (parts.teleport !== old.teleport && !isKnown(parts.teleport, version)) report("unknown teleport", where);
}

const notItems = ["House", "Spell", ...rules.limited_teleports, "Max cape", "Construction cape"];
const uses = [...new Set(Object.values(teleports).map((teleport) => teleport.uses))].filter((name) => !notItems.includes(name));
// The sword also cuts webs, so some steps need it whichever way you get there. Falo can ask for the hilt, the ring shows the
// Shadow Dungeon, and the scroll book has its own Revenant cave teleports
const alsoForSteps = ["Wilderness sword", "Ghommal's hilt", "Revenant cave scroll", "Ring of shadows"];
const onlyWay = new Map();
const noDirection = new Map();
let changed = 0;

for (const [name, base] of Object.entries(versions)) {
  for (const item of uses) {
    const version = { ...base, without: [...(base.without ?? []), item], has: (base.has ?? []).filter((other) => other !== item) };
    const gone = new Set(Object.values(teleports).filter((teleport) => teleport.uses === item).flatMap((teleport) => (teleport.items ?? []).flat()));
    const left = (items) => new Set([...items].filter((id) => !gone.has(id)));
    for (const tier of tiers) {
      const { all, carried } = readBank(files[name].bankTags[tier], rules.carried_slots[tier]);
      const made = detailsFor(tier, version, { all: left(all), carried: left(carried) }, data);
      for (const note of made.notes.filter((each) => each.noDirection)) noDirection.set(note.id, `${tier} ${note.id}: ${note.from}  ->  ${note.to}`);
      made.tags.forEach((tag, i) => {
        const before = tags[tier][i];
        const where = `${name} without ${item}, ${tier} ${tag.id}: ${before.text}  ->  ${tag.text}`;
        if (tag.text.startsWith("No route")) return onlyWay.set(tag.id, `${tier} ${tag.id}: ${before.text}`);
        const reachable = before.text.includes(": ") && !parse(before.text).unobtainable;
        if (reachable && !alsoForSteps.includes(item) && tag.itemIds?.some((id) => gone.has(id) && !rules.step_needs[tag.id]?.includes(id) && !rules.optional_items[id]?.steps.includes(tag.id))) report("highlights an item that was taken away", where);
        if (same(tag, before)) return;
        changed += 1;
        check(tag, before, tier, version, where);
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
console.log(`${noDirection.size} steps would need a direction that their routes don't have when their item is gone.`);
console.log(betterDocks.length ? `Better docks: ${betterDocks.join(". ")}.` : "No other dock would save more than the boats in the tags.");
if (process.argv.includes("--list")) for (const step of [...onlyWay.values(), ...noDirection.values()]) console.log(`    ${step}`);
process.exit(problems.size ? 1 : 0);
