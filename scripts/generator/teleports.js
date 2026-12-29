// What each teleport highlights and how long it takes, from its name, teleports.json and tag_rules.yml.

const STANDARD = 1;

/** The key of a tag's teleport in teleports.json. A tablet says the same as its spell, the
 * pendant and talisman in the house the same as the ones you carry, and 1 to 4 in front is for Spellbook Swap. */
export function keyOf(tag, teleport, teleports) {
  const name = teleport.replace(/^[1-4] /, "");
  const other = ["tablet", "house"].map((kind) => `${name} ${kind}`).find((key) => (teleports[key]?.items ?? []).flat().some((item) => tag.itemIds?.includes(item)));
  return other ?? name;
}

/** Revenant cave teleports are in the Master scroll book, unless it's a suicide step. */
export const inBook = (teleport, suicide) => (teleport?.inBook && !suicide ? { ...teleport, ...teleport.inBook } : teleport);

/** Whether it's a spell from another spellbook, and the ticks to the step. Returns nothing if this spellbook can't cast it. */
export function timeOf(teleport, run, spellbook, costs) {
  const swapped = teleport.uses === "Spell" && teleport.book !== spellbook;
  // Spellbook Swap is on the Lunar spellbook
  if (swapped && spellbook === STANDARD) return undefined;
  return { swapped, ticks: run + teleport.ticks + (swapped ? costs.spellbook_swap : 0) };
}

/**
 * Adds to each teleport:
 *   items    sets of item ids. Any one set will do, such as either kind of glory
 *   buttons  what to click, after opening the tab
 *   loose    the scroll itself, for when the Master scroll book stays behind
 *   book     the number of a spell's spellbook
 *   tag      its name in a tag, if that isn't its key
 *   inBook   the same teleport from the Master scroll book, for the Revenant cave scroll
 */
export function describe(times, rules) {
  const { items } = rules;
  const capes = { "Max cape": items.max_cape, "Construction cape": items.construction_cape };
  const everyCharge = (item) => Object.values(rules.charged).find((charges) => charges.includes(item)) ?? [item];
  const insteadOfSpell = (name) => Object.entries({ ...rules.swap_tablets, ...rules.spell_items }).filter(([, spells]) => spells.includes(name)).map(([item]) => [Number(item)]);
  const spellbook = (spell) => Number(Object.keys(rules.spellbooks).find((book) => rules.spellbooks[book][0] <= spell && spell <= rules.spellbooks[book][1]));
  const fromBook = ({ row, item }) => ({ uses: "Master scroll book", items: [[items.scroll_book]], buttons: [row], loose: [item] });
  const jewelleryBox = (letter) => {
    const [section, letters] = Object.entries(rules.jewellery_box).find(([, found]) => found.includes(letter));
    // Each section lists its teleports from child 5
    return [Number(section), 5 + letters.indexOf(letter)];
  };

  function highlights(key, { uses, ticksInBook }) {
    const [group, ...rest] = key.split(" ");
    const place = rest.join(" ");
    // An item that goes to the same place as a spell, such as "CATH tablet" or "FISH cape"
    // The Digsite pendant and Xeric's talisman in the house, which the Max cape gets you to
    if (rest.at(-1) === "house") return { tag: key.replace(/ house$/, ""), items: [[items.max_cape]] };
    if (/^(tablet|cape)$/.test(rest.at(-1))) return { tag: key.replace(/ \w+$/, ""), items: insteadOfSpell(key.replace(/ \w+$/, "")) };
    if (uses === "Spell") return { buttons: [rules.spells[key]], book: spellbook(rules.spells[key]) };
    if (uses === "Master scroll book") return fromBook(rules.scrolls[key]);
    if (group === "BOX") return { buttons: [jewelleryBox(place)] };
    if (["House", "Minigame", "Boat"].includes(uses)) return {};
    const named = [key, key.split(" ").slice(0, 2).join(" "), group].find((name) => name in rules.teleport_items);
    const found = { items: capes[uses] ? [[capes[uses]]] : named ? rules.teleport_items[named].map(everyCharge) : insteadOfSpell(key) };
    if (rules.maps[group]?.[place]) found.buttons = [rules.maps[group][place]];
    if (ticksInBook) found.inBook = { ticks: ticksInBook, ...fromBook(rules.scrolls[group]) };
    return found;
  }

  return Object.fromEntries(Object.entries(times).map(([key, time]) => [key, { ...time, ...highlights(key, time) }]));
}
