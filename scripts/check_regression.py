"""
scripts/check_regression.py — SchemeSaarthi M1.2 Regression Test Runner

Compares fresh pipeline extraction output against the confirmed-correct
golden baseline in data/baseline/ for:
  1. eligibility_rules (field, operator, value, raw_question for unmapped)
  2. branch_field and branches structure (for branching schemes like HW-001)
  3. benefits (type, amount, amount_tiers)

Usage:
    py scripts/check_regression.py
    py scripts/check_regression.py --ids HW-001 BE-001
    py scripts/check_regression.py --verbose
"""

import argparse
import json
import logging
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

# Fix Windows console encoding
if sys.stdout and hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

# Ensure parent directory is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(BASE_DIR))

from extractor import extract_sections
from pipeline import build_output_record, _rule_to_dict
from rule_structurer import structure_eligibility
from scraper import resolve_and_fetch

BASELINE_DIR = BASE_DIR / "data" / "baseline"
SEED_CSV = BASE_DIR / "schemes_seed.csv"

# Quiet noisy loggers during test run unless requested
logging.basicConfig(level=logging.WARNING, format="%(message)s")
log = logging.getLogger("check_regression")


# ── Comparison Helpers ────────────────────────────────────────────────────────
def _normalize_value(val: Any) -> Any:
    """Normalize values for stable comparison."""
    if isinstance(val, list):
        try:
            return sorted(val)
        except TypeError:
            return val
    return val


def compare_single_rule(base_r: Dict, actual_r: Dict, path: str = "rule") -> List[str]:
    """Compare a single rule object or branch rule object."""
    diffs = []

    # Check for branch rule
    base_bf = base_r.get("branch_field")
    act_bf = actual_r.get("branch_field")
    if base_bf or act_bf:
        if base_bf != act_bf:
            diffs.append(f"{path}.branch_field mismatch: expected '{base_bf}', got '{act_bf}'")
            return diffs

        base_branches = base_r.get("branches", {})
        act_branches = actual_r.get("branches", {})

        if set(base_branches.keys()) != set(act_branches.keys()):
            diffs.append(
                f"{path}.branches keys mismatch: expected {list(base_branches.keys())}, got {list(act_branches.keys())}"
            )
            return diffs

        for b_name in base_branches:
            b_base_rules = base_branches[b_name]
            b_act_rules = act_branches[b_name]
            diffs.extend(compare_rules(b_base_rules, b_act_rules, path=f"{path}.branches['{b_name}']"))
        return diffs

    # Standard rule comparison
    if base_r.get("field") != actual_r.get("field"):
        diffs.append(f"{path}.field mismatch: expected '{base_r.get('field')}', got '{actual_r.get('field')}'")

    if base_r.get("operator") != actual_r.get("operator"):
        diffs.append(f"{path}.operator mismatch: expected '{base_r.get('operator')}', got '{actual_r.get('operator')}'")

    base_val = _normalize_value(base_r.get("value"))
    act_val = _normalize_value(actual_r.get("value"))
    if base_val != act_val:
        diffs.append(f"{path}.value mismatch: expected {base_val}, got {act_val}")

    if base_r.get("field") == "unmapped":
        if base_r.get("raw_question") != actual_r.get("raw_question"):
            diffs.append(
                f"{path}.raw_question mismatch: expected '{base_r.get('raw_question')}', got '{actual_r.get('raw_question')}'"
            )

    return diffs


def compare_rules(base_rules: List[Dict], act_rules: List[Dict], path: str = "eligibility_rules") -> List[str]:
    """Compare two lists of eligibility rules."""
    diffs = []
    if len(base_rules) != len(act_rules):
        diffs.append(f"{path} count mismatch: expected {len(base_rules)} rules, got {len(act_rules)}")

    for i in range(min(len(base_rules), len(act_rules))):
        r_diffs = compare_single_rule(base_rules[i], act_rules[i], path=f"{path}[{i}]")
        diffs.extend(r_diffs)

    return diffs


def compare_benefits(base_b: Dict, act_b: Dict) -> List[str]:
    """Compare benefits dictionaries."""
    diffs = []
    if base_b.get("type") != act_b.get("type"):
        diffs.append(f"benefits.type mismatch: expected '{base_b.get('type')}', got '{act_b.get('type')}'")

    if base_b.get("amount") != act_b.get("amount"):
        diffs.append(f"benefits.amount mismatch: expected '{base_b.get('amount')}', got '{act_b.get('amount')}'")

    base_tiers = base_b.get("amount_tiers", [])
    act_tiers = act_b.get("amount_tiers", [])
    if len(base_tiers) != len(act_tiers):
        diffs.append(f"benefits.amount_tiers count mismatch: expected {len(base_tiers)}, got {len(act_tiers)}")
    else:
        for i, (bt, at) in enumerate(zip(base_tiers, act_tiers)):
            if bt.get("label") != at.get("label"):
                diffs.append(f"benefits.amount_tiers[{i}].label mismatch: expected '{bt.get('label')}', got '{at.get('label')}'")
            if bt.get("max") != at.get("max"):
                diffs.append(f"benefits.amount_tiers[{i}].max mismatch: expected {bt.get('max')}, got {at.get('max')}")
            if bt.get("min") != at.get("min"):
                diffs.append(f"benefits.amount_tiers[{i}].min mismatch: expected {bt.get('min')}, got {at.get('min')}")

    return diffs


# ── Run Regression Test ──────────────────────────────────────────────────────
def run_regression_test(target_ids: Optional[List[str]] = None, verbose: bool = False) -> bool:
    if not BASELINE_DIR.exists():
        print(f"ERROR: Baseline directory {BASELINE_DIR} does not exist.")
        return False

    baseline_files = sorted(BASELINE_DIR.glob("*.json"))
    if not baseline_files:
        print(f"ERROR: No baseline JSON files found in {BASELINE_DIR}.")
        return False

    df = pd.read_csv(SEED_CSV).set_index("scheme_id")

    schemes_to_check = []
    for bf in baseline_files:
        sid = bf.stem
        if target_ids is None or sid in target_ids:
            schemes_to_check.append((sid, bf))

    if not schemes_to_check:
        print(f"No baseline schemes match target IDs: {target_ids}")
        return False

    print("=" * 72)
    print(f"SchemeSaarthi Regression Test — Checking {len(schemes_to_check)} baseline schemes")
    print("=" * 72)

    all_passed = True
    results = []

    for sid, b_path in schemes_to_check:
        if sid not in df.index:
            print(f"[ERROR] {sid} not found in schemes_seed.csv")
            all_passed = False
            continue

        base_data = json.loads(b_path.read_text(encoding="utf-8"))

        # Re-run pipeline fresh
        row = df.loc[sid].to_dict()
        row["scheme_id"] = sid
        try:
            fetch_result = resolve_and_fetch(row)
            section = extract_sections(fetch_result, row)
            elig_output = structure_eligibility(section, rules_schema=fetch_result.rules_data)
            new_record = build_output_record(row, fetch_result, section, elig_output, "2026-09-30")
        except Exception as exc:
            print(f"[FAIL] {sid}: Pipeline raised exception: {exc}")
            all_passed = False
            results.append((sid, False, [f"Pipeline exception: {exc}"]))
            continue

        # Comparisons
        diffs = []
        base_rules = base_data.get("eligibility_rules", [])
        act_rules = new_record.get("eligibility_rules", [])
        diffs.extend(compare_rules(base_rules, act_rules))

        base_benefits = base_data.get("benefits", {})
        act_benefits = new_record.get("benefits", {})
        diffs.extend(compare_benefits(base_benefits, act_benefits))

        if diffs:
            all_passed = False
            results.append((sid, False, diffs))
            print(f"[REGRESSION] {sid} ({base_data.get('scheme_name')})")
            for d in diffs:
                print(f"    - {d}")
        else:
            rule_count_desc = f"{len(act_rules)} rule(s)"
            if act_rules and "branches" in act_rules[0]:
                branches = act_rules[0]["branches"]
                b_desc = ", ".join(f"{k}:{len(v)}" for k, v in branches.items())
                rule_count_desc = f"branching [{b_desc}] + {len(act_rules)-1} common"
            results.append((sid, True, []))
            print(f"[PASS] {sid:8} | {rule_count_desc:35} | benefits: {act_benefits.get('type')}")

    print("=" * 72)
    passed_count = sum(1 for _, ok, _ in results if ok)
    total_count = len(results)
    print(f"SUMMARY: {passed_count}/{total_count} schemes passed.")

    if all_passed:
        print("RESULT: ALL BASELINE SCHEMES PASSED WITH ZERO REGRESSIONS.")
    else:
        print("RESULT: REGRESSIONS DETECTED. Review diffs above before continuing.")
    print("=" * 72)

    return all_passed


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Check pipeline regression against data/baseline/")
    parser.add_argument("--ids", nargs="*", help="Specific scheme IDs to test (default: all in baseline)")
    parser.add_argument("--verbose", action="store_true", help="Verbose output")
    args = parser.parse_args()

    success = run_regression_test(target_ids=args.ids, verbose=args.verbose)
    sys.exit(0 if success else 1)
