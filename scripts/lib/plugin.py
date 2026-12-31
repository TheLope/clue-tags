"""The steps in the Clue Details plugin."""

import re

from lib.shared import download

PLUGIN = "https://raw.githubusercontent.com/runelite/plugin-hub/master/plugins/clue-details"
CLUES = "https://raw.githubusercontent.com/{repository}/{commit}/src/main/java/com/cluedetails/Clues.java"

# The first clue, key and challenge of each tier has no number in RuneLite's old names
FIRST_STEPS = {"CLUE_SCROLL_EASY": 2677, "CLUE_SCROLL_MEDIUM": 2801, "CLUE_SCROLL_HARD": 2722, "CLUE_SCROLL_ELITE": 12073,
               "KEY_MEDIUM": 2832, "CHALLENGE_SCROLL_MEDIUM": 2842, "CHALLENGE_SCROLL_HARD": 7269}


def clue_details():
    """The steps in the released version of the Clue Details plugin, as Java."""
    release = dict(line.split("=", 1) for line in download(PLUGIN).splitlines() if "=" in line)
    repository = re.search(r"github\.com/(.+?)(?:\.git)?$", release["repository"])[1]
    return download(CLUES.format(repository=repository, commit=release["commit"]))


def step_number(number, item):
    """A step's id, which is often only at the end of its item's name."""
    return number or FIRST_STEPS.get(item) or next(iter(re.findall(r"_(\d+)$", item)), None)
