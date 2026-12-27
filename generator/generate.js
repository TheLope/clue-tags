// Generates a version of the tags, such as unmaxed, from the maxed ones.
//
// This only works on data that's passed in, so the same code can run in Node and in a browser.
// rules.json has the rules, and each version has its own file, such as unmaxed.json.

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
  const blocked = (teleport) => version.without.includes(teleport?.uses);
  const notes = [];

  /** Items in the order you use them: to start the step, to teleport, for the step, then the spade. */
  const inOrder = (teleportItems, others) => {
    const start = others.filter((item) => ITEMS.startOfStep.includes(item));
    const spade = others.filter((item) => item === ITEMS.spade);
    return [...start, ...teleportItems, ...others.filter((item) => !start.includes(item) && !spade.includes(item)), ...spade];
  };

  /** A teleport item can come in several versions. Use the one that's in this setup. */
  const itemsFor = (teleport) => {
    if (teleport.uses === "House") return [ITEMS.constructionCape];
    const found = (teleport.items ?? []).find((set) => set.some((item) => bank.all.has(item))) ?? teleport.items?.[0] ?? [];
    return [...found, ...(teleport.loose ?? [])];
  };

  // The tags already show which items are worn, as they highlight the equipment tab
  const worn = new Set(
    tags.filter((tag) => tag.widgetIds?.some((w) => w.componentId === BUTTONS.equipmentTab)).flatMap((tag) => tag.itemIds ?? []),
  );

  const finish = (tag, parts, itemIds, widgetIds, color = tag.color) => {
    const result = { id: tag.id, text: format(parts), color };
    if (itemIds.length) result.itemIds = itemIds;
    if (widgetIds.length) result.widgetIds = widgetIds;
    return result;
  };

  /** The teleport still works, or an equal one does. Only the cape and the + can change. */
  function keep(tag, parts, isSwap) {
    const items = tag.itemIds ?? [];
    const rest = items.filter((item) => item !== ITEMS.maxCape);
    const widgets = tag.widgetIds ?? [];

    if (isSwap === "BOAT") {
      const cast = [BUTTONS.magicTab, BUTTONS.spellbookSwap, [BUTTONS.swapMenu, 1], BUTTONS.teleportToBoat];
      return finish(tag, parts, rest, [...cast.map(button), ...widgets]);
    }
    if (isSwap === "BANK") return finish(tag, parts, rest.includes(ITEMS.diaryCape) ? rest : inOrder([ITEMS.diaryCape], rest), widgets);
    if (isSwap) return finish(tag, parts, inOrder([ITEMS.constructionCape], rest), widgets);

    if (items.includes(ITEMS.maxCape)) {
      const house = teleports[parts.teleport]?.uses === "House" || /^(OBEL|NEX|TREE|BOX) /.test(parts.teleport);
      if (house && parts.degear) {
        // One cape to reach the house, and another to leave the Wilderness with
        const kit = KIT.order.flatMap((item) => (item === "cape" && rest.length > 1 ? [ITEMS.diaryCape] : rest.includes(item) ? [item] : []));
        return finish(tag, parts, [ITEMS.constructionCape, ...rest.filter((item) => !kitItems.has(item)), ...kit], widgets);
      }
      const cape = rest.includes(ITEMS.diaryCape) ? [] : [parts.degear ? ITEMS.diaryCape : ITEMS.constructionCape];
      const at = items.indexOf(ITEMS.maxCape);
      return finish(tag, parts, [...rest.slice(0, at), ...cape, ...rest.slice(at)], widgets);
    }

    // The item can be carried in the maxed setup, but banked in this one
    const teleport = teleports[parts.teleport];
    if (teleport?.items && !parts.degear && !parts.banks && parts.hasDirections) {
      const needed = teleport.items.flat();
      const carriedIn = (setup) => needed.some((item) => setup.carried.has(item));
      if (carriedIn(maxedBank) && !carriedIn(bank)) {
        return finish(tag, { ...parts, banks: true }, items, widgets);
      }
    }
    return finish(tag, parts, items, widgets);
  }

  /** Every teleport this version could use for a step, fastest first. */
  function options(tag, parts) {
    const entrana = tag.text.toLowerCase().includes(WILD.notWilderness);
    return Object.entries(routes[tag.id] ?? {})
      .map(([key, [run, direction, distance, risk]]) => {
        const teleport = teleports[key];
        const suicide = !entrana && Boolean(parts.degear || (risk && (risk === "suicide" || WILD.alwaysSuicide.includes(tier))));
        const items = itemsFor(teleport);
        const isCape = /cape$/.test(teleport.uses) && !["Quest point cape", "Music cape", "Achievement diary cape", "Mythical cape"].includes(teleport.uses);
        const spell = teleport.uses === "Spell";
        const swapped = spell && teleport.book !== rules.spellbook[tier];
        const inBank = teleport.uses === "House" || spell || items.some((item) => bank.all.has(item));
        const carried = teleport.uses === "House" || spell || items.some((item) => bank.carried.has(item));
        const allowed =
          !blocked(teleport) && inBank && !(isCape && !version.has.includes(teleport.uses)) &&
          // You keep four items on suicide steps, so the house, spells and the scroll book are out
          !(suicide && (spell || teleport.uses === "House" || teleport.uses === "Master scroll book"));
        const banks = !carried && !suicide;
        // If the step needs something from the bank anyway, getting the teleport too costs nothing extra
        const extraTrip = banks && !parts.words.some((word) => word.startsWith("+"));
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
    // On a close call, skip the bank trip. On a tie, use something in the inventory, as it needs no tab change
    const choice = [fastest, ...others].filter((option) => option.ticks <= fastest.ticks + rules.tie)
      .sort((a, b) => a.extraTrip - b.extraTrip || a.ticks - b.ticks || a.needsTab - b.needsTab)[0];

    let words = parts.words.filter((word) => !rules.routeWords.words.includes(word.replace("+", "")));
    const [, oldDirection, oldDistance] = routes[tag.id][parts.teleport] ?? [];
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

    const teleport = `${choice.swapped ? `${choice.teleport.book} ` : ""}${choice.teleport.tag ?? choice.key}`;
    const text = { ...parts, banks: choice.banks, teleport, degear: parts.degear || choice.suicide, words };

    const others_ = (tag.itemIds ?? []).filter((item) => !kitItems.has(item));
    let itemIds = inOrder(choice.items, others_);
    if (choice.suicide) {
      const maxedKit = parts.degear ? (tag.itemIds ?? []).filter((item) => kitItems.has(item)) : usualKit();
      itemIds.push(...KIT.order.flatMap((item) => (item === "cape" ? [ITEMS.diaryCape] : maxedKit.includes(item) ? [item] : [])));
    }

    const cast = choice.teleport.uses === "Spell"
      ? [BUTTONS.magicTab, ...(choice.swapped ? [BUTTONS.spellbookSwap, [BUTTONS.swapMenu, choice.teleport.book]] : [])]
      : choice.items.some((item) => worn.has(item)) ? [BUTTONS.equipmentTab] : [];
    const widgetIds = [...cast, ...(choice.teleport.buttons ?? [])].map(button)
      .concat((tag.widgetIds ?? []).filter((w) => w.componentId !== BUTTONS.equipmentTab));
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
    else if (blocked(teleports[parts.teleport])) made = reroute(tag, parts);
    else made = keep(tag, parts);

    if (!made) {
      notes.push({ id: tag.id, tier, from: tag.text, to: null });
      return { ...tag, text: `No route: ${tag.text}` };
    }
    const exception = version.exceptions[tag.id];
    if (exception?.replaceItem) made.itemIds = made.itemIds.map((item) => exception.replaceItem[item] ?? item);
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
