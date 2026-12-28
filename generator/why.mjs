// Why each step uses the teleport it does, so a change to one step can be applied to every step like it.
//   node generator/why.mjs            how many steps each rule decides, and any that no rule explains
//   node generator/why.mjs 7241       why this step, and every other step decided the same way
//   node generator/why.mjs bank       every step decided by one rule
import { readFileSync } from "node:fs";
import { dirname, join } from "node:path";
import { fileURLToPath } from "node:url";

const root = join(dirname(fileURLToPath(import.meta.url)), "..");
const read = (path) => readFileSync(join(root, path), "utf8");
const data = (name) => JSON.parse(read(`generator/${name}.json`));
const [rules, teleports, routes, settled] = ["rules", "teleports", "routes", "settled"].map(data);

const RULES = {
  fastest: "Faster than everything else",
  tie: "Exactly as fast as another, so the inventory wins over a tab change",
  bank: `Banking for another teleport doesn't win once you count ${rules.putAway} tick to put it back`,
  house: `Another route is up to ${rules.houseLoses} ticks faster, but goes through the house, which loads slower than measured`,
  cryptic: "A master cryptic, which is usually skipped with a saved triple step",
  minigames: "The tier already has its 3 minigame steps",
  only: "The only measured route",
  banking: "You bank at the Crafting Guild first, and carry on from there",
  sherlock: "A Sherlock task, where the measured routes are for going back to him. Compared by hand",
  unmeasured: "This route isn't on the map, so it was compared by hand",
  ...settled.rules,
};
const MINIGAME = 21;
// Routes with a shortcut, door or transport the map has no time for. They can only be slower than measured
const delays = data("delays");
const CLOSE = 5;
const EQUIPMENT_TAB = rules.buttons.equipmentTab;
const notBlocked = (teleport) => !["Construction cape", "Hunter cape", "Fishing cape", "Strength cape", "Crafting cape"].includes(teleport.uses);

function bankTag(tier) {
  const layout = read(`tags/${tier}/bank.txt`).trim().split(",layout,")[1].split(",").map(Number);
  const slots = rules.carriedSlots[tier];
  const all = new Set(), carried = new Set();
  for (let i = 0; i < layout.length; i += 2) {
    const item = Math.abs(layout[i + 1]);
    all.add(item);
    if (layout[i] < slots.below || slots.also.includes(layout[i])) carried.add(item);
  }
  return { all, carried };
}

function explain(tag, tier, bank, minigames, worn) {
  const text = tag.text;
  const degear = / -/.test(text) || /: -/.test(text);
  const name = text.split(":")[0].replace(/^\+/, "").replace(/^[1-4] /, "");
  const measured = routes[tag.id] ?? {};
  const found = Object.entries(measured).flatMap(([key, [run, , , risk]]) => {
    const teleport = teleports[key];
    if (!teleport || !notBlocked(teleport)) return [];
    // A tablet for a spell you can cast is only an option for mains
    const isTagged = teleport.items?.flat().some((item) => tag.itemIds?.includes(item));
    if (key.endsWith(" tablet") && !isTagged && !/ -/.test(text) && key.slice(0, -7) in teleports) return [];
    const items = (teleport.items ?? []).flat();
    const minigame = teleport.uses === "Minigame", spell = teleport.uses === "Spell", house = teleport.uses === "House";
    const current = key === name;
    // Suicide steps can only use an item you're happy to lose, or the house obelisk
    if (!current && degear && (spell || (house && !key.startsWith("OBEL")) || minigame || teleport.uses === "Master scroll book")) return [];
    // Other steps can't land somewhere that needs a suicide. Hard does the safer ones in its normal gear
    if (!current && !degear && risk && (risk === "suicide" || rules.wilderness.alwaysSuicide.includes(tier))) return [];
    const swapped = spell && teleport.book !== rules.spellbook[tier];
    if (swapped && rules.spellbook[tier] === 1) return [];
    const carried = spell || house || minigame || items.some((item) => bank.carried.has(item));
    // The tag's own teleport only needs a trip if it says so. It can be in the scroll book, or carried for the saved triple step
    const extraTrip = current ? text.startsWith("+") : !carried && !degear;
    const tab = spell || minigame || items.some((item) => worn.has(item));
    return [{ key, minigame, house, extraTrip, tab, ticks: run + (minigame ? MINIGAME : teleport.ticks) + (swapped ? rules.spellbookSwap : 0) + (extraTrip ? rules.bankTrip : 0) }];
  }).sort((a, b) => a.ticks - b.ticks);
  const now = found.find((option) => option.key === name || option.key === `${name} tablet`);
  const others = found.filter((option) => option !== now);
  const best = others[0];
  const result = (rule) => ({ id: tag.id, tier, text, rule, ticks: now?.ticks, best, reason: settled.steps[tag.id]?.reason });

  if (settled.steps[tag.id]) return result(settled.steps[tag.id].rule);
  if (rules.sherlockTasks.steps.some(([first, last]) => tag.id >= first && tag.id <= last)) return result("sherlock");
  if (!now) return result("unmeasured");
  if (name === "CRAFT" && degear) return result("banking");
  if (!best) return result("only");
  if (/\+/.test(text.split(":")[1])) for (const option of others) if (option.extraTrip) { option.ticks -= rules.bankTrip; option.extraTrip = false; }
  others.sort((a, b) => a.ticks - b.ticks);
  // The faster one wins, even by a tick. Only an exact tie looks at what else it needs
  const score = (option) => option.ticks + (option.extraTrip ? rules.putAway : 0) + (option.house && tier !== "master" ? rules.houseLoses : 0);
  const needs = (option) => (option.extraTrip ? 2 : 0) + (option.tab ? 1 : 0);
  const better = others.filter((option) => score(option) < score(now) || (score(option) === score(now) && needs(option) < needs(now)));
  if (better.length) {
    if (tier === "master" && tag.id >= 543 && tag.id <= 575) return result("cryptic");
    const free = better.filter((option) => !option.minigame);
    if (!free.length && minigames >= 3) return result("minigames");
    return { ...result(undefined), best: free[0] ?? better[0] };
  }
  // A close call can't be trusted if the faster side has a delay the map doesn't know
  const unknown = delays[tag.id] ?? {};
  const rival = unknown[now.key] && others.find((option) => !option.minigame && !unknown[option.key] && score(option) - score(now) < CLOSE);
  if (rival) return { ...result(undefined), best: rival, suspect: unknown[now.key] };
  const raw = others.filter((option) => option.ticks < now.ticks);
  if (raw.length) return result(raw.some((option) => option.house) ? "house" : "bank");
  return result(others[0].ticks === now.ticks ? "tie" : "fastest");
}

export function why() {
  return ["beginner", "easy", "medium", "hard", "elite", "master"].flatMap((tier) => {
    const tags = JSON.parse(read(`tags/${tier}/details.json`)).filter((tag) => tag.text.includes(":") && !tag.text.startsWith("Unobtainable"));
    const bank = bankTag(tier);
    if (tier === "beginner") bank.carried = bank.all;
    const minigames = tags.filter((tag) => /^(MTA|NMZ|RATS|SOUL|TB)\b/.test(tag.text)).length;
    // Worn teleports highlight the equipment tab
    const worn = new Set(tags.filter((tag) => (tag.widgetIds ?? []).some(({ componentId }) => componentId === EQUIPMENT_TAB))
      .flatMap((tag) => tag.itemIds ?? []).filter((item) => ![rules.items.spade, rules.items.maxCape, ...rules.items.startOfStep].includes(item)));
    return tags.map((tag) => explain(tag, tier, bank, minigames, worn));
  });
}

if (process.argv[1] && fileURLToPath(import.meta.url).replaceAll("\\", "/").toLowerCase() === process.argv[1].replaceAll("\\", "/").toLowerCase().replace(/^(?![a-z]:|\/)/, `${process.cwd().replaceAll("\\", "/").toLowerCase()}/`)) {
  const steps = why();
  const line = (step) => `  ${step.tier} ${step.id}: ${step.text}${step.ticks === undefined ? "" : ` (${step.ticks} ticks`}${step.ticks !== undefined && step.best ? `, next is ${step.best.key} at ${step.best.ticks})` : step.ticks === undefined ? "" : ")"}${step.reason ? `. ${step.reason}` : ""}`;
  const wanted = process.argv[2];
  if (!wanted) {
    for (const [rule, about] of Object.entries(RULES)) console.log(`${String(steps.filter((step) => step.rule === rule).length).padStart(5)}  ${rule}: ${about}`);
    const unexplained = steps.filter((step) => !step.rule);
    console.log(`\n${unexplained.length} steps that no rule explains`);
    unexplained.forEach((step) => console.log(line(step)));
  } else {
    const step = steps.find(({ id }) => id === Number(wanted));
    const rule = step ? step.rule : wanted;
    if (step) console.log(`${line(step).trim()}\nRule: ${rule}. ${RULES[rule] ?? "Nothing explains it"}\n\nEvery step with the same rule:`);
    steps.filter((other) => other.rule === rule).forEach((other) => console.log(line(other)));
  }
}
