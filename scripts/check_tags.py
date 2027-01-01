#!/usr/bin/env python3
"""Checks every tag, bank tag, setup and hotkey swap for mistakes.

Run from anywhere:

    python scripts/check_tags.py

Exits with 1 if anything needs fixing. The lookup tables and the allowed
exceptions are in data/tag_rules.yml. The checks are in the
checks folder. Needs PyYAML.
"""

import sys
from collections import defaultdict

import generate_unmaxed
from lib.shared import RULES, TIERS
from checks.common import ROOT, VARIANTS, carried_items, load_bank, load_tags, problems, used_exceptions, worn_items
from checks.clue_details import (
    check_colours, check_file_format, check_format, check_highlights, check_limits, check_step_needs, check_style, check_teleports,
    check_variants,
)
from checks.bank_tags import (
    check_banking, check_gaps, check_groups, check_item_lists, check_setup_items, check_setups, check_wilderness_items, check_withdraw_order,
)
from checks.site import check_item_data, check_methodology, check_notes, check_quotes, check_swaps, check_wiki_files


def main():
    generate_unmaxed.generate()
    all_tags = {(v, t): load_tags(v, t) for v in VARIANTS for t in TIERS}
    faq = (ROOT / "docs/faq.md").read_text(encoding="utf-8-sig")
    for (variant, tier), tags in all_tags.items():
        where = f"{variant} {tier}"
        check_format(where, tags)
        check_file_format(variant, tier, tags)
        check_style(where, tags)
        check_highlights(where, variant, tags)
        check_limits(where, tier, tags, faq)
        check_colours(where, tier, tags)
        check_step_needs(where, variant, tags)
        bank = load_bank(variant, tier)
        check_teleports(where, tags, bank, worn_items(variant, tier))
        if tier != "beginner":
            check_banking(where, tier, tags, bank)
            if RULES["carried_slots"][tier]["below"] < 48 and tier not in RULES["skip_layout_checks"]:
                check_wilderness_items(variant, tier, tags, bank)
    for tier in TIERS:
        banks = {variant: load_bank(variant, tier) for variant in VARIANTS}
        carried = {variant: carried_items(tier, bank) for variant, bank in banks.items()}
        check_variants(tier, all_tags["maxed", tier], all_tags["unmaxed", tier], carried)
        check_item_lists(tier, banks["maxed"])
        if tier in RULES["bank_tag_parts"] and tier not in RULES["skip_layout_checks"]:
            check_gaps(tier, banks)
    for variant in VARIANTS:
        check_setups(variant)
        for tier in (*TIERS, "mimic"):
            check_setup_items(variant, tier)
            if tier in RULES["withdraw_order"] and tier not in RULES["skip_layout_checks"]:
                check_withdraw_order(variant, tier)
                check_groups(variant, tier)
    check_methodology(all_tags)
    check_swaps(all_tags)
    check_item_data()
    check_wiki_files()
    check_quotes(all_tags)
    check_notes(all_tags)

    for rule, steps in RULES["exceptions"].items():
        for step in steps or {}:
            if (rule, step) not in used_exceptions:
                problems.append(("unused-exception", "scripts/data/tag_rules.yml", step, f"'{rule}' doesn't need an exception for {step} any more, so remove it"))

    checked = sum(len(tags) for tags in all_tags.values())
    if not problems:
        print(f"All {checked} tags passed.")
        return 0
    by_rule = defaultdict(list)
    for rule, where, step, message in problems:
        by_rule[rule].append(f"  {where}, {step}: {message}")
    for rule, lines in by_rule.items():
        print(f"\n{rule} ({len(lines)})")
        print("\n".join(lines))
    print(f"\n{len(problems)} problems in {checked} tags. If one is deliberate, add it to the exceptions in scripts/data/tag_rules.yml with a reason.")
    return 1


if __name__ == "__main__":
    sys.exit(main())
