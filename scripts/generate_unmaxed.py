#!/usr/bin/env python3
"""Generates the unmaxed Clue Details, which aren't in the repository. See generator/README.md.

    python scripts/generate_unmaxed.py                    writes them
    python scripts/generate_unmaxed.py --routes           also shows each new teleport, and the next best one
    python scripts/generate_unmaxed.py --test             takes away one teleport item at a time, and looks for broken tags
    python scripts/generate_unmaxed.py --sort-routes      puts the routes in order, after changing one
    python scripts/generate_unmaxed.py --changes <commit> lists the unmaxed tags that are different from that commit

The generator is in JavaScript, so a browser can run it too. This passes it tag_rules.yml. Needs Node.js and PyYAML.
"""

import argparse
import functools
import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
FOLDER = "variants/unmaxed/tags"
# What the generated files depend on
SOURCES = ("scripts", "tags", "variants")


def run(script, *options):
    """Runs part of the generator, and stops if it finds a problem."""
    node = shutil.which("node")
    if not node:
        sys.exit("The unmaxed files are generated with Node.js, so install it first: https://nodejs.org")
    rules = yaml.safe_load((ROOT / "scripts/tag_rules.yml").read_text(encoding="utf-8"))
    result = subprocess.run([node, ROOT / "scripts/generator" / script, *options], input=json.dumps(rules), capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        sys.exit(f"The unmaxed files have a problem:\n{result.stdout}{result.stderr}")
    return result.stdout


def generate():
    return run("build.mjs")


def read_tags(folder):
    """The text of each tier's Clue Details."""
    return {path.parent.name: path.read_text(encoding="utf-8") for path in sorted(Path(folder, FOLDER).glob("*/details.json"))}


def git(*arguments):
    return subprocess.run(["git", *arguments], cwd=ROOT, capture_output=True, check=True).stdout


@functools.lru_cache(maxsize=None)
def generated(trees):
    """Commits with the same sources share the result."""
    with tempfile.TemporaryDirectory() as folder:
        for path, tree in zip(SOURCES, trees):
            with tarfile.open(fileobj=io.BytesIO(git("archive", f"--prefix={path}/", tree))) as archive:
                archive.extractall(folder, filter="data")
        # Each commit uses its own rules and generator
        subprocess.run([sys.executable, Path(folder, "scripts/generate_unmaxed.py")], capture_output=True, check=True)
        return read_tags(folder)


def at(commit):
    """The generated Clue Details at a commit from after they were taken out of the repository."""
    return generated(tuple(git("rev-parse", f"{commit}:{path}").decode().strip() for path in SOURCES))


def changes(commit):
    """A table of the unmaxed tags that are different from a commit."""
    if git("ls-tree", "-r", "--name-only", commit, f"{FOLDER}/easy/details.json"):
        old_tags = {tier: git("show", f"{commit}:{FOLDER}/{tier}/details.json").decode("utf-8") for tier in read_tags(ROOT)}
    else:
        old_tags = at(commit)
    before, after = ({tag["id"]: (tier, tag) for tier, text in tags.items() for tag in json.loads(text)} for tags in (old_tags, read_tags(ROOT)))
    rows = []
    for step in sorted(before.keys() | after.keys()):
        (tier, old), (_, new) = before.get(step, after.get(step)), after.get(step, before.get(step))
        if step in before and step in after and old == new:
            continue
        texts = [f"`{tags[step][1]['text']}`" if step in tags else "" for tags in (before, after)]
        other = [name for name, fields in (("Highlights", ("itemIds", "widgetIds")), ("Colour", ("color",))) if any(old.get(f) != new.get(f) for f in fields)]
        rows.append(f"| {tier.title()} | {step} | {' | '.join(texts)} | {', '.join(other)} |")
    table = ["| Tier | ID | Before | After | Also changed |", "| --- | --- | --- | --- | --- |", *rows]
    return "## Unmaxed Clue Details\n\nThese are generated, so they aren't in the diff.\n\n" + ("\n".join(table) if rows else "Nothing changes.")


def main():
    parser = argparse.ArgumentParser(description="Generates the unmaxed Clue Details.")
    parser.add_argument("--routes", action="store_true", help="show each new teleport")
    parser.add_argument("--test", action="store_true", help="look for edge cases")
    parser.add_argument("--sort-routes", action="store_true", help="put the routes in order, after changing one")
    parser.add_argument("--changes", metavar="COMMIT", help="list what's different from a commit")
    options = parser.parse_args()
    if options.sort_routes:
        print(run("sort_routes.mjs"), end="")
        return
    if options.test:
        print(run("test.mjs"), end="")
        return
    written = run("build.mjs", *(["--routes"] if options.routes else []))
    print(changes(options.changes) if options.changes else written.rstrip())


if __name__ == "__main__":
    main()
