"""What several scripts need: the rules, the tiers, and reading bank tags, git and downloads."""

import subprocess
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]


def load_rules():
    """Reads tag_rules.yml. Its items can be a name from setup_items, which becomes the id here."""
    rules = yaml.safe_load((ROOT / "scripts/data/tag_rules.yml").read_text(encoding="utf-8"))
    for key, item in rules["items"].items():
        if isinstance(item, str):
            if item not in rules["setup_items"]:
                sys.exit(f"tag_rules.yml: {item} is in items, but isn't in setup_items")
            rules["items"][key] = rules["setup_items"][item]
    return rules


RULES = load_rules()
TIERS = tuple(RULES["steps"])
# Sent with every download, so the sites we use can see who is asking and reach us if something goes wrong
HEADERS = {"User-Agent": "clue-tags (https://github.com/TheLope/clue-tags)"}


def git(*arguments):
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, check=True).stdout


def download(url, binary=False):
    request = urllib.request.Request(url, headers=HEADERS)
    # GitHub is sometimes too busy for a moment, so try again before giving up
    for wait in (5, 15, 30, None):
        try:
            with urllib.request.urlopen(request, timeout=60) as response:
                content = response.read()
                return content if binary else content.decode("utf-8")
        except urllib.error.URLError as error:
            busy = not isinstance(error, urllib.error.HTTPError) or error.code == 429 or error.code >= 500
            if wait is None or not busy:
                raise
            print(f"{url}: {error}. Trying again in {wait} seconds.")
            time.sleep(wait)


def read_bank(text):
    """A bank tag's header, and its slots and items in order. Raises ValueError if a slot has no item."""
    header, layout = text.strip().split(",layout,")
    numbers = [int(number) for number in layout.split(",")]
    return header.split(","), list(zip(numbers[::2], numbers[1::2], strict=True))
