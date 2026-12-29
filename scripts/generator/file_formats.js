// Reads and writes tags and bank tags. Nothing here knows any rules.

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
