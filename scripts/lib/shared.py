"""What several scripts need: the rules, the tiers, git and downloads."""

import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
RULES = yaml.safe_load((ROOT / "scripts/data/tag_rules.yml").read_text(encoding="utf-8"))
TIERS = tuple(RULES["steps"])


def git(*arguments):
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, check=True).stdout


def download(url, binary=False):
    request = urllib.request.Request(url, headers={"User-Agent": "clue-tags-check/1.0"})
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
