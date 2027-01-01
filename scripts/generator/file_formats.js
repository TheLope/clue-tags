// Turns the text of a tag, bank tag, setup page or route file into data, and back. It doesn't open or save files, or know any rules.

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

/** Reads "banktags,1,easy,2677,...,layout,0,13068,...". */
export function readLayout(text) {
  const [header, layout] = text.trim().split(",layout,");
  const numbers = layout.split(",").map(Number);
  const slots = new Map();
  for (let i = 0; i < numbers.length; i += 2) slots.set(numbers[i], numbers[i + 1]);
  return { header: header.split(","), slots };
}

export function writeLayout({ header, slots }) {
  return `${header.join(",")},layout,${[...slots].flat().join(",")}`;
}

/** Every item in a bank tag, and the ones you wear or carry. */
export function readBank(text, carriedSlots) {
  const all = new Set();
  const carried = new Set();
  for (const [slot, entry] of readLayout(text).slots) {
    const item = Math.abs(entry);
    all.add(item);
    if (isCarried(slot, carriedSlots)) carried.add(item);
  }
  return { all, carried };
}

export const isCarried = (slot, { below, also }) => slot < below || also.includes(slot);

/** Reads a setup page: the names of the items you wear, and of the ones in each inventory slot. */
export function readSetup(text) {
  // Death rune/1025 is an amount
  const nameIn = (entry) => (entry === "~" ? null : entry.trim().split("/")[0]);
  const worn = [...text.matchAll(/^ {4}\w+: (.*)$/gm)].map(([, entry]) => nameIn(entry)).filter(Boolean);
  return { worn, inventory: rowsOf(text).flat().map(nameIn) };
}

const ROWS = /^( *- \[)(.*)(\])/gm;
const rowsOf = (text) => [...text.matchAll(ROWS)].map(([, , row]) => row.split(", "));

/** Changes the items in a setup page's inventory. The rest stays, such as comments. */
export const mapInventory = (text, change) => text.replace(ROWS, (_, start, row, end) => start + row.split(", ").map(change).join(", ") + end);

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
