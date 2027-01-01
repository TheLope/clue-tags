# Welcome to Clue Tags

See Documentation Website here: https://thelope.github.io/clue-tags/

Otherwise, internal links are provided below

## Clue Details

The Clue Details plugin allows us to provide custom overlays for clue scrolls

### [How To](docs/details/index.md)

### Tags

[Beginner](tags/beginner/details.json)

[Easy](tags/easy/details.json)

[Medium](tags/medium/details.json)

[Hard](tags/hard/details.json)

[Elite](tags/elite/details.json)

[Master](tags/master/details.json)

## Bank Tags

Recommended gear setups with Bank Tags for all tiers

### [How To](docs/bank/index.md)

### Tags

[Beginner](tags/beginner/bank.txt)

[Easy](tags/easy/bank.txt)

[Medium](tags/medium/bank.txt)

[Hard](tags/hard/bank.txt)

[Elite](tags/elite/bank.txt)

[Master](tags/master/bank.txt)

[Mimic](tags/mimic/bank.txt)

## [Custom Swaps](docs/swaps/index.md)

Hotkeys for the teleport menus. The numbers in the tags rely on them

## [FAQ](docs/faq.md)

How to read the tags

## [Methodology](docs/methodology.md)

Why each teleport, setup and tag was chosen

## [Credit](docs/index.md#credit)

Whose data and work the tags are built on. Add any new source there

## Site Variants

Only the maxed files are in the repository. The unmaxed ones are generated from them when the site is built, see
[the generator's README](scripts/generator/README.md). Each pull request's `check-tags` summary lists what it changes in them.

`scripts/build.sh` writes them to `variants/unmaxed/`, at the same paths as the maxed ones. It then builds the maxed site, and a
second one with those files in place of the maxed ones, published at `/clue-tags/unmaxed/`.

Build the whole site locally with [Node.js](https://nodejs.org) installed, and:

```
pip install mkdocs-material mkdocs-macros-plugin
scripts/build.sh
```

## Scripts

What each script does, and which file to change, is in [the scripts' README](scripts/README.md).

## Checks

Every pull request runs `scripts/check_tags.py`, which looks for mistakes in the Clue Details, bank tags, setups and
hotkey swaps, in both maxed and unmaxed. It also builds both sites, to catch broken links. Run the script locally with
Node.js installed, and:

```
pip install pyyaml
python scripts/check_tags.py
```

Every tag lists its `itemIds` and `widgetIds`, even if they're empty. Importing only clears a step's old highlights if the list
is there, and Clue Details leaves empty ones out when it exports. After pasting in an export, run `python scripts/format_tags.py`.

The checks are in `scripts/checks`, in a file for the tags, the bank tags and setups, and the site.
The rules, lookup tables and exceptions are in `scripts/data/tag_rules.yml`, which the generator uses too. If something it reports is deliberate, add an
exception there with a reason. It will tell you when an exception isn't needed any more.

`scripts/changelog.py` writes the site's changelog, including which tiers each change needs importing again. The site
build runs it.

`scripts/check_game_data.py` runs once a month, and compares the tags with RuneLite and the Clue Details plugin. It
finds new clue steps, and buttons or items that changed in a game update. It needs an internet connection.
