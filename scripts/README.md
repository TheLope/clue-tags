# Scripts

Everything directly in this folder is a command. Run them from the top of the repository, such as `python scripts/check_tags.py`.

| Command | What it does | When it runs |
| ------- | ------------ | ------------ |
| `check_tags.py` | Looks for mistakes in the tags, bank tags, setups and hotkey swaps | On every pull request |
| `generate_unmaxed.py` | Makes the unmaxed Clue Details, bank tags and setups from the maxed ones | When the site is built or checked |
| `compare_unmaxed.py <commit>` | Lists what's different in unmaxed from a commit | On every pull request, in the `check-tags` summary |
| `build.sh` | Builds the maxed and unmaxed sites | On every pull request, and when the site is published |
| `changelog.py` | Writes the site's changelog | When the site is built |
| `format_tags.py` | Tidies the Clue Details, and adds the empty lists that an export leaves out | By hand, after pasting in an export from the plugin |
| `update_item_data.py` | Downloads item names and icons from the OSRS Wiki, for the bank tag pages | By hand, after adding an item |
| `check_game_data.py` | Compares the tags with RuneLite and the Clue Details plugin | Once a month |
| `measure_routes.py` | Measures how far each step is from each teleport | Once a month |

| Folder | What's in it |
| ------ | ------------ |
| [`data`](data/README.md) | **What you edit:** the rules, the exceptions, and the times and routes |
| `checks` | The checks that `check_tags.py` runs |
| [`generator`](generator/README.md) | The code that makes the unmaxed files |
| `lib` | Code that several commands use, and the game's map |

They need PyYAML, and [Node.js](https://nodejs.org) for anything that generates the unmaxed files.
