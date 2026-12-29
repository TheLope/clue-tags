"""What several scripts need: the rules, the tiers, and reading bank tags and git."""

import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_rules():
    """Reads tag_rules.yml. Its items can be a name from setup_items, which becomes the id here."""
    rules = yaml.safe_load((ROOT / "scripts/tag_rules.yml").read_text(encoding="utf-8"))
    for key, item in rules["items"].items():
        if isinstance(item, str):
            if item not in rules["setup_items"]:
                sys.exit(f"tag_rules.yml: {item} is in items, but isn't in setup_items")
            rules["items"][key] = rules["setup_items"][item]
    return rules


RULES = load_rules()
TIERS = tuple(RULES["steps"])


def git(*arguments):
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, check=True).stdout


def read_bank(text):
    """A bank tag's header, and its slots and items in order. Raises ValueError if a slot has no item."""
    header, layout = text.strip().split(",layout,")
    numbers = [int(number) for number in layout.split(",")]
    return header.split(","), list(zip(numbers[::2], numbers[1::2], strict=True))
