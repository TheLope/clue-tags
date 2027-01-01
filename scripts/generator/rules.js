// Questions about tag_rules.yml that several parts ask.

export const within = (id, ranges) => ranges.some(([first, last]) => id >= first && id <= last);

export const isLimited = (uses, rules) => rules.limited_teleports.includes(uses);

/** An item's name on the setup pages. */
export const nameOf = (id, rules) => Object.keys(rules.setup_items).find((name) => rules.setup_items[name] === id);

export const hasMaxCape = (version) => !version.without?.includes("Max cape");

/** The cape that takes you home. */
export const homeCape = (version, rules) => (hasMaxCape(version) ? rules.items.max_cape : rules.items.construction_cape);

/** Whether a step's routes go to Sherlock. */
export const isForSherlock = (id, { sherlock }) => within(id, [sherlock.tasks, ...sherlock.trips.map(({ ids }) => ids)]);

export const isSkillCape = (uses, rules) => /cape$/.test(uses) && !rules.rewriting.not_skill_capes.includes(uses);

/** Whether a version can have a teleport item. Skill capes have to be listed. */
export const canHave = (uses, version, rules) =>
  !version.without?.includes(uses) && (!isSkillCape(uses, rules) || Boolean(version.has?.includes(uses)));

/** Whether you have the runes for a teleport, if it's a spell. hasItem says whether you carry an item with that name. */
export const canCast = (key, { uses }, hasItem, rules) =>
  uses !== "Spell" || Object.entries(rules.spell_runes).every(([rune, spells]) => !spells.includes(key) || hasItem(rune));
