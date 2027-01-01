#!/usr/bin/env python3
"""Generates the unmaxed Clue Details, bank tags and setups, which aren't in the repository. See generator/README.md.

    python scripts/generate_unmaxed.py                    writes them
    python scripts/generate_unmaxed.py --routes           also shows each new teleport, and the next best one
    python scripts/generate_unmaxed.py --test             takes away one teleport item at a time, and looks for broken tags
    python scripts/generate_unmaxed.py --sort-routes      puts the routes in order, after changing one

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
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from lib.shared import ROOT, RULES, git

FOLDER = "variants/unmaxed"
# What the generated files depend on. Older commits still have some of the unmaxed ones in variants
SOURCES = ("scripts", "tags", "docs/bank/data", "variants")


def run(script, *options):
    """Runs part of the generator, and stops if it finds a problem."""
    node = shutil.which("node")
    if not node:
        sys.exit("The unmaxed files are generated with Node.js, so install it first: https://nodejs.org")
    result = subprocess.run([node, ROOT / "scripts/generator" / script, *options], input=json.dumps(RULES), capture_output=True, text=True, encoding="utf-8")
    if result.returncode:
        sys.exit(f"The unmaxed files have a problem:\n{result.stdout}{result.stderr}")
    return result.stdout


def generate():
    return run("build.mjs")


def read_files(folder):
    """The text of each unmaxed file, by its path in the maxed site."""
    base = Path(folder, FOLDER)
    return {path.relative_to(base).as_posix(): path.read_text(encoding="utf-8") for path in sorted(base.rglob("*")) if path.suffix in (".json", ".txt", ".yml")}


@functools.lru_cache(maxsize=None)
def generated(trees):
    """Commits with the same sources share the result. It's None if a commit's own generator fails, so one bad commit can't stop the
    changelog, or the check on the pull request that fixes it."""
    with tempfile.TemporaryDirectory() as folder:
        for path, tree in zip(SOURCES, trees):
            if not tree:
                continue
            # Without the item icons, which would take longer than the rest together
            with tarfile.open(fileobj=io.BytesIO(git("archive", f"--prefix={path}/", tree, ":!*.png"))) as archive:
                archive.extractall(folder, filter="data")
        # Each commit uses its own rules and generator
        if Path(folder, "scripts/generate_unmaxed.py").exists():
            result = subprocess.run([sys.executable, Path(folder, "scripts/generate_unmaxed.py")], capture_output=True, text=True, encoding="utf-8")
            if result.returncode:
                print(f"An earlier commit's unmaxed files can't be generated: {result.stderr.strip()}", file=sys.stderr)
                return None
        return read_files(folder)


def at(commit):
    """The unmaxed files at a commit, whether they were in the repository or generated. None if that commit can't generate them."""
    return generated(tuple(git("ls-tree", "-d", "--format=%(objectname)", commit, path).decode().strip() for path in SOURCES))


def prepare(commits):
    """Generates several commits at the same time, so at() has them ready."""
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(at, commits))


def main():
    parser = argparse.ArgumentParser(description="Generates the unmaxed files.")
    parser.add_argument("--routes", action="store_true", help="show each new teleport")
    parser.add_argument("--test", action="store_true", help="look for edge cases")
    parser.add_argument("--sort-routes", action="store_true", help="put the routes in order, after changing one")
    options = parser.parse_args()
    print(run("sort_routes.mjs") if options.sort_routes else run("test.mjs") if options.test else run("build.mjs", *(["--routes"] if options.routes else [])), end="")


if __name__ == "__main__":
    main()
