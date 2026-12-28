// Generates a version of the tags, such as unmaxed, from the maxed ones.
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.
// rules.json has the rules, and each version has its own file, such as unmaxed.json.

const STANDARD = 1;
const isCape = (name) => /cape$/.test(name);
const COMPASS = /^(ne|nw|se|sw|n|e|s|w)$/;

/** Splits "+GAME 2: +rope dig" into its parts. */
export function parse(text) {
  const [, unobtainable, banks, teleport, rest] = text.match(/^(Unobtainable: )?(\+?)([^:]*?)(?:: (.*))?$/);
  const words = (rest ?? "").split(" ").filter(Boolean);
  return {
    unobtainable: Boolean(unobtainable),
    banks: Boolean(banks),
    teleport,
    hasDirections: rest !== undefined,
    // Only the first word has the -, and it goes back on at the end
    degear: rest?.startsWith("-") ?? false,
    words: words.map((word, i) => (i === 0 ? word.replace(/^-/, "") : word)),
  };
}

export function format({ unobtainable, banks, teleport, hasDirections, degear, words }) {
  const tag = `${unobtainable ? "Unobtainable: " : ""}${banks ? "+" : ""}${teleport}`;
  return hasDirections ? `${tag}: ${degear ? "-" : ""}${words.join(" ")}` : tag;
}

/** Reads a bank tag: every item in it, and the ones you wear or carry. */
export function readBank(text, slots) {
  const layout = text.trim().split(",layout,")[1].split(",").map(Number);
  const all = new Set();
  const carried = new Set();
  for (let i = 0; i < layout.length; i += 2) {
    const [slot, item] = [layout[i], Math.abs(layout[i + 1])];
    all.add(item);
    if (slot < slots.below || slots.also.includes(slot)) carried.add(item);
  }
  return { all, carried };
}

const button = (entry) =>
  Array.isArray(entry) ? { componentId: entry[0], childIndex: entry[1] } : { componentId: entry };

/**
 * tags       the maxed tags of one tier
 * tier       its name
 * bank       this version's bank tag, from readBank
 * maxedBank  the maxed one
 * version    the version's file, such as unmaxed.json
 * Returns the new tags, and a note on each one that isn't a copy.
 */
export function generate({ tags, tier, bank, maxedBank, version, rules, teleports, routes }) {
  const { items: ITEMS, buttons: BUTTONS, suicideKit: KIT, wilderness: WILD } = rules;
  const kitItems = new Set([...KIT.order.filter(Number), ITEMS.maxCape, ITEMS.diaryCape]);
  const without = [...version.without, ...(version.withoutInTier?.[tier] ?? [])];
  const blocked = (teleport) => without.includes(teleport?.uses);
  const noMaxCape = version.without.includes("Max cape");
  const homeCape = noMaxCape ? ITEMS.constructionCape : ITEMS.maxCape;
  // The cape you leave the Wilderness with
  const leaveCape = !noMaxCape ? ITEMS.maxCape : version.without.includes("Achievement diary cape") ? ITEMS.constructionCape : ITEMS.diaryCape;
  const notes = [];

  /** The teleport a tag uses, by its name in teleports.json. A tablet has the same name in a tag as the spell. */
  const keyOf = (tag, parts) => {
    if (parts.teleport.startsWith("GLIDE")) return "POD";
    const tablet = `${parts.teleport} tablet`;
    return (teleports[tablet]?.items ?? []).flat().some((item) => tag.itemIds?.includes(item)) ? tablet : parts.teleport;
  };

  /** Revenant cave teleports are in the Master scroll book, unless it's a suicide step. */
  const inBook = (teleport, suicide) => (teleport?.inBook && !suicide ? { ...teleport, ...teleport.inBook } : teleport);

  /** Items in the order you use them: to start the step, to teleport, for the step, then the spade. */
  const inOrder = (teleportItems, others) => {
    const start = others.filter((item) => ITEMS.startOfStep.includes(item));
    const spade = others.filter((item) => item === ITEMS.spade);
    return [...start, ...teleportItems, ...others.filter((item) => !start.includes(item) && !spade.includes(item)), ...spade];
  };

  /** A teleport item can come in several versions. Use the one that's in this setup. */
  const itemsFor = (teleport) => {
    if (teleport.uses === "House") return [homeCape];
    const found = (teleport.items ?? []).find((set) => set.some((item) => bank.all.has(item))) ?? teleport.items?.[0] ?? [];
    return [...found, ...(teleport.loose ?? [])];
  };

  // The tags already show which items are worn, as they highlight the equipment tab
  const worn = new Set(
    tags.filter((tag) => tag.widgetIds?.some((w) => w.componentId === BUTTONS.equipmentTab)).flatMap((tag) => tag.itemIds ?? []),
  );

  const goneFromStart = Object.values(teleports).filter(blocked).flatMap((teleport) => (teleport.items ?? []).flat()).filter((item) => ITEMS.startOfStep.includes(item));

  const finish = (tag, parts, allItems, widgetIds, color = tag.color) => {
    // The headgear is for going back to Sherlock, so it isn't shown if you don't have it
    const itemIds = [...new Set(allItems)].filter((item) => !goneFromStart.includes(item));
    const result = { id: tag.id, text: format(parts), color };
    if (itemIds.length) result.itemIds = itemIds;
    if (widgetIds.length) result.widgetIds = widgetIds;
    return result;
  };

  /** The maxed setup can carry something a step needs that this one has to bank for. */
  function bankForStep(tag, parts) {
    const teleportItems = (teleports[keyOf(tag, parts)]?.items ?? []).flat();
    const banked = (tag.itemIds ?? []).some((item) => maxedBank.carried.has(item) && !bank.carried.has(item) && bank.all.has(item) &&
      !kitItems.has(item) && !teleportItems.includes(item) && !ITEMS.startOfStep.includes(item));
    if (!banked || parts.degear || parts.banks || !parts.hasDirections || parts.words.some((word) => word.startsWith("+"))) return parts;
    const at = parts.words.findIndex((word) => !COMPASS.test(word));
    return { ...parts, words: parts.words.map((word, i) => (i === at ? `+${word}` : word)) };
  }

  /** The teleport still works, or an equal one does. Only the cape and the + can change. */
  function keep(tag, parts, isSwap) {
    const items = tag.itemIds ?? [];
    const rest = items.filter((item) => item !== ITEMS.maxCape);
    const widgets = tag.widgetIds ?? [];

    if (isSwap === "BOAT") {
      const cast = [BUTTONS.magicTab, BUTTONS.spellbookSwap, [BUTTONS.swapMenu, 1], BUTTONS.teleportToBoat];
      return finish(tag, parts, rest, [...cast.map(button), ...widgets]);
    }
    if (isSwap === "BANK") {
      const cape = blocked({ uses: "Achievement diary cape" }) ? [] : [ITEMS.diaryCape];
      return finish(tag, parts, inOrder(cape, rest.filter((item) => item !== ITEMS.diaryCape)), widgets);
    }
    if (isSwap) return finish(tag, parts, inOrder([ITEMS.constructionCape], rest), widgets);

    parts = bankForStep(tag, parts);
    if (noMaxCape && items.includes(ITEMS.maxCape)) {
      const house = teleports[parts.teleport]?.uses === "House" || /^(OBEL|NEX|TREE|BOX) /.test(parts.teleport);
      if (house && parts.degear) {
        // One cape to reach the house, and another to leave the Wilderness with
        const kit = KIT.order.flatMap((item) => (item === "cape" && rest.length > 1 ? [leaveCape] : rest.includes(item) ? [item] : []));
        return finish(tag, parts, [ITEMS.constructionCape, ...rest.filter((item) => !kitItems.has(item)), ...kit], widgets);
      }
      const cape = rest.includes(ITEMS.diaryCape) ? [] : [parts.degear ? leaveCape : homeCape];
      const at = items.indexOf(ITEMS.maxCape);
      return finish(tag, parts, [...rest.slice(0, at), ...cape, ...rest.slice(at)], widgets);
    }

    // The item can be carried in the maxed setup, but banked in this one
    const teleport = teleports[keyOf(tag, parts)];
    if (teleport?.items && !parts.degear && !parts.banks && parts.hasDirections) {
      const needed = teleport.items.flat();
      const carriedIn = (setup) => needed.some((item) => setup.carried.has(item));
      if (carriedIn(maxedBank) && !carriedIn(bank)) {
        // It isn't in this version's bank tag at all
        if (!needed.some((item) => bank.all.has(item))) return reroute(tag, parts);
        // With the bank trip, something you carry can be faster now
        const [now, ...others] = [...options(tag, parts)].sort((a, b) => (b.key === keyOf(tag, parts)) - (a.key === keyOf(tag, parts)));
        const cost = now?.ticks + (stepBanks(tag, parts) ? 0 : rules.putAway);
        if (now?.key === keyOf(tag, parts) && others.some((option) => !option.extraTrip && option.ticks < cost)) return reroute(tag, parts);
        return finish(tag, { ...parts, banks: true }, items, widgets);
      }
    }
    return finish(tag, parts, items, widgets);
  }

  /** Whether the step itself needs something from the bank. With a + at the front, that covers its items too. */
  const stepBanks = (tag, parts) => {
    const old = inBook(teleports[keyOf(tag, parts)], parts.degear) ?? {};
    const notForStep = new Set([...kitItems, ...ITEMS.startOfStep, ITEMS.spade, ...(old.items ?? []).flat(), ...(old.loose ?? [])]);
    return parts.words.some((word) => word.startsWith("+")) ||
      (parts.banks && (tag.itemIds ?? []).some((item) => !notForStep.has(item) && bank.all.has(item) && !bank.carried.has(item)));
  };

  /** Every teleport this version could use for a step, fastest first. */
  function options(tag, parts) {
    // Sherlock's steps have routes for going back to him, so they don't help with reaching the task
    if (parts.teleport !== "HEAD" && !routes[tag.id]?.[keyOf(tag, parts)] && rules.sherlockTasks.steps.some(([first, last]) => tag.id >= first && tag.id <= last)) return [];
    const notWilderness = WILD.notWilderness.some((word) => tag.text.toLowerCase().includes(word));
    return Object.entries(routes[tag.id] ?? {})
      .map(([key, [run, direction, distance, risk]]) => {
        const suicide = !notWilderness && Boolean(parts.degear || (risk && (risk === "suicide" || WILD.alwaysSuicide.includes(tier))));
        const teleport = inBook(teleports[key], suicide);
        const items = itemsFor(teleport);
        const isSkillCape = isCape(teleport.uses) && !["Quest point cape", "Music cape", "Achievement diary cape", "Mythical cape"].includes(teleport.uses);
        const spell = teleport.uses === "Spell";
        const swapped = spell && teleport.book !== rules.spellbook[tier];
        const inBank = teleport.uses === "House" || spell || items.some((item) => bank.all.has(item));
        const carried = teleport.uses === "House" || spell || items.some((item) => bank.carried.has(item));
        const allowed =
          !blocked(teleport) && inBank && !(swapped && rules.spellbook[tier] === STANDARD) && !(isSkillCape && !version.has.includes(teleport.uses)) &&
          // You keep four items on suicide steps, so the house, spells and the scroll book are out
          !(suicide && (spell || teleport.uses === "House" || teleport.uses === "Master scroll book"));
        const banks = !carried && !suicide;
        // If the step needs something from the bank anyway, getting the teleport too costs nothing extra
        const extraTrip = banks && !stepBanks(tag, parts);
        const ticks = run + teleport.ticks + (swapped ? rules.spellbookSwap : 0) + (extraTrip ? rules.bankTrip : 0);
        const needsTab = spell || teleport.uses === "Minigame" || items.some((item) => worn.has(item));
        return { key, teleport, items, direction, distance, suicide, swapped, banks, extraTrip, needsTab, ticks, allowed };
      })
      .filter((option) => option.allowed)
      .sort((a, b) => a.ticks - b.ticks);
  }

  /** The teleport is gone, so use the fastest one left and work out the rest of the tag again. */
  function reroute(tag, parts) {
    const exception = version.exceptions[tag.id];
    const found = options(tag, parts);
    const [fastest, ...others] = exception?.teleport ? found.filter((option) => option.key === exception.teleport) : found;
    if (!fastest) return null;
    // The faster one wins, even by a tick. Banking only for a teleport item costs a tick to put it back later, and houses load
    // slower than measured, though the pool makes up for that in master. On an exact tie, use something in the inventory, as it needs no tab change
    const score = (option) => option.ticks + (option.extraTrip ? rules.putAway : 0) + (option.teleport.uses === "House" && tier !== "master" ? rules.houseLoses : 0);
    const choice = [fastest, ...others].sort((a, b) => score(a) - score(b) || a.extraTrip - b.extraTrip || a.needsTab - b.needsTab)[0];

    let words = parts.words.filter((word) => !rules.routeWords.words.includes(word.replace("+", "")));
    // If it's all the tag says, it's the step
    if (!words.length) words = parts.words;
    const [, oldDirection, oldDistance] = routes[tag.id][keyOf(tag, parts)] ?? [];
    const sameLanding = oldDirection === choice.direction && oldDistance === choice.distance;
    if (sameLanding || exception?.keepWords) {
      // The directions still work
    } else if (words.some((word) => COMPASS.test(word))) {
      words = words.map((word) => (COMPASS.test(word) ? choice.direction ?? word : word));
    } else if (choice.direction && (oldDistance ?? 0) <= rules.directions.closeBy && choice.distance > rules.directions.farAway) {
      words = [choice.direction, ...words];
    }
    // One bank trip covers everything
    if (choice.banks) words = words.map((word) => word.replace("+", ""));
    else if (stepBanks(tag, parts) && !words.some((word) => word.startsWith("+"))) {
      const at = words.findIndex((word) => !COMPASS.test(word));
      words = words.map((word, i) => (i === at ? `+${word}` : word));
    }

    const teleport = `${choice.swapped ? `${choice.teleport.book} ` : ""}${choice.teleport.tag ?? choice.key}`;
    const text = { ...parts, banks: choice.banks, teleport, degear: parts.degear || choice.suicide, words };

    // The old teleport's items and buttons go, unless the new one uses them too
    const old = inBook(teleports[keyOf(tag, parts)], parts.degear) ?? {};
    const oldItems = [...(old.items ?? []).flat(), ...(old.loose ?? [])];
    const oldButtons = (old.buttons ?? []).map((entry) => JSON.stringify(button(entry)));
    const others_ = (tag.itemIds ?? []).filter((item) => !kitItems.has(item) && !oldItems.includes(item) && !choice.items.includes(item));
    const itemIds = inOrder(choice.items, others_);
    if (choice.suicide) {
      const maxedKit = parts.degear ? (tag.itemIds ?? []).filter((item) => kitItems.has(item)) : usualKit();
      itemIds.push(...KIT.order.flatMap((item) => (item === "cape" ? (isCape(choice.teleport.uses) ? [] : [leaveCape]) : maxedKit.includes(item) ? [item] : [])));
    }

    const cast = choice.teleport.uses === "Spell"
      ? [BUTTONS.magicTab, ...(choice.swapped ? [BUTTONS.spellbookSwap, [BUTTONS.swapMenu, choice.teleport.book]] : [])]
      : choice.items.some((item) => worn.has(item)) ? [BUTTONS.equipmentTab] : [];
    const widgetIds = [...cast, ...(choice.teleport.buttons ?? [])].map(button)
      .concat((tag.widgetIds ?? []).filter((w) => w.componentId !== BUTTONS.equipmentTab && !oldButtons.includes(JSON.stringify(w))));
    notes.push({ id: tag.id, tier, from: tag.text, to: format(text), ticks: choice.ticks, next: found.find((option) => option !== choice) });
    return finish(tag, text, itemIds, widgetIds, choice.suicide ? WILD.colour : tag.color);
  }

  /** What most suicide steps in this tier take. */
  function usualKit() {
    const count = new Map();
    for (const tag of tags) {
      const kit = (tag.itemIds ?? []).filter((item) => kitItems.has(item));
      if (parse(tag.text).degear && kit.includes(KIT.bow)) count.set(kit.join(), (count.get(kit.join()) ?? 0) + 1);
    }
    return [...count].sort((a, b) => b[1] - a[1])[0][0].split(",").map(Number);
  }

  const result = tags.map((tag) => {
    const parts = parse(tag.text);
    const boat = parts.teleport.match(/^MAX K (.+)$/);
    const usesItems = (tag.itemIds ?? []).some((item) => ![ITEMS.spade, ITEMS.maxCape, ITEMS.diaryCape, ...ITEMS.startOfStep].includes(item));
    let made;
    if (boat && version.swaps["MAX K"]) made = keep(tag, { ...parts, teleport: `${version.swaps["MAX K"]} ${boat[1]}` }, "BOAT");
    // Any bank will do if the step only needs banked items
    else if (parts.teleport === "CRAFT" && version.swaps.CRAFT && usesItems) made = keep(tag, { ...parts, teleport: version.swaps.CRAFT }, "BANK");
    else if (parts.teleport !== "CRAFT" && version.swaps[parts.teleport]) made = keep(tag, { ...parts, teleport: version.swaps[parts.teleport] }, "CON");
    else if (blocked(inBook(teleports[keyOf(tag, parts)], parts.degear))) made = reroute(tag, parts);
    else made = keep(tag, parts);

    if (!made) {
      notes.push({ id: tag.id, tier, from: tag.text, to: null });
      return { ...tag, text: `No route: ${tag.text}` };
    }
    const exception = version.exceptions[tag.id];
    if (exception?.replaceItem) made.itemIds = made.itemIds.map((item) => exception.replaceItem[item] ?? item);
    if (exception?.bankForItem) {
      made.itemIds = [...(made.itemIds ?? []), exception.bankForItem];
      // One + covers everything
      if (!made.text.includes("+")) made.text = made.text.replace(": ", ": +");
    }
    if (exception?.tag) Object.assign(made, exception.tag);
    return made;
  });
  return { tags: result, notes };
}

/** Writes tags the way Clue Details exports them. */
export function serialise(tags) {
  const escaped = { "'": "\\u0027", "<": "\\u003c", ">": "\\u003e", "&": "\\u0026", "=": "\\u003d" };
  return `${JSON.stringify(tags, null, 4).replace(/['<>&=]/g, (character) => escaped[character])}\n`;
}
