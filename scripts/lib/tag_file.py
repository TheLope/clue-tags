"""How a details.json file is written: the way Clue Details exports it, but with both lists on every tag."""

import json

# In this order. Clue Details only clears a step's old highlights if the list is there, so an empty one has to stay
FIELDS = ["id", "text", "color", "itemIds", "widgetIds"]
LISTS = ("itemIds", "widgetIds")


def complete(tag):
    """The tag with its fields in order, and an empty list for each kind of highlight it doesn't have."""
    tag = {**{field: [] for field in LISTS}, **tag}
    return {field: tag[field] for field in [*FIELDS, *(field for field in tag if field not in FIELDS)] if field in tag}


def serialise(tags):
    text = json.dumps(tags, indent=4)
    for character in "'<>&=":
        text = text.replace(character, f"\\u{ord(character):04x}")
    return text + "\n"
