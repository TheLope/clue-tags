// Turns the text of a tag, bank tag or route file into data, and back. It doesn't open or save files, or know any rules.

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

/** Puts the parts back together. */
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

/** A highlighted button, from its id, or its id and which child it is if there are several. */
export const button = (entry) => {
  const [componentId, childIndex] = [entry].flat();
  return childIndex == null ? { componentId } : { componentId, childIndex };
};

/** Writes tags the way Clue Details exports them. */
export function serialise(tags) {
  const escaped = { "'": "\\u0027", "<": "\\u003c", ">": "\\u003e", "&": "\\u0026", "=": "\\u003d" };
  return `${JSON.stringify(tags, null, 4).replace(/['<>&=]/g, (character) => escaped[character])}\n`;
}

/** Writes one tier's routes, with the fastest first. If two are the same, they go in the order of teleports.json. */
export function serialiseRoutes(routes, teleports) {
  const order = Object.keys(teleports);
  const total = ([name, [run]]) => teleports[name].ticks + run;
  const steps = Object.entries(routes).map(([id, list]) => {
    const sorted = Object.entries(list).sort((a, b) => total(a) - total(b) || order.indexOf(a[0]) - order.indexOf(b[0]));
    const lines = sorted.map(([name, route]) => `    ${JSON.stringify(name)}: ${JSON.stringify(route).replaceAll(",", ", ")}`);
    return `  "${id}": ${lines.length ? `{\n${lines.join(",\n")}\n  }` : "{}"}`;
  });
  return `{\n${steps.join(",\n")}\n}\n`;
}
