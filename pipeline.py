"""
pipeline.py  —  SchemeSaarthi M1.2
Orchestrates scraper → extractor → rule_structurer over schemes_seed.csv.

Usage:
    py pipeline.py                          # run all schemes
    py pipeline.py --tier priority          # only priority (31)
    py pipeline.py --tier extended          # only extended (172)
    py pipeline.py --ids AFW-001 HW-001     # specific scheme IDs
    py pipeline.py --resume                 # skip already-done (default on)
    py pipeline.py --no-resume              # force re-scrape all

Outputs:
    data/raw/{scheme_id}_api.json           # cached API response
    data/raw/{scheme_id}_docs.json          # cached documents
    data/raw/{scheme_id}_rules.json         # cached eligibility schema
    data/structured/{scheme_id}.json        # final record matching the schema
    data/manifest.json                      # per-scheme outcome log
    data/review_queue.json                  # priority-tier pending review
"""

import argparse
import json
import logging
import os
import re
import sys
import traceback
from dataclasses import asdict, dataclass, field
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pandas as pd

from scraper import resolve_and_fetch, FetchResult
from extractor import extract_sections, SectionText
from rule_structurer import structure_eligibility, EligibilityOutput, EligibilityRule

# ── Paths ──────────────────────────────────────────────────────────────────────
DATA_RAW        = Path("data/raw")
DATA_STRUCTURED = Path("data/structured")
MANIFEST_PATH   = Path("data/manifest.json")
REVIEW_QUEUE    = Path("data/review_queue.json")

for d in (DATA_RAW, DATA_STRUCTURED):
    d.mkdir(parents=True, exist_ok=True)

# Fix Windows console encoding before handlers are attached
if sys.stdout and hasattr(sys.stdout, 'reconfigure'):
    try:
        sys.stdout.reconfigure(encoding='utf-8', errors='replace')
    except Exception:
        pass

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(levelname)-8s  %(name)s  %(message)s",
    handlers=[
        logging.StreamHandler(sys.stdout),
        logging.FileHandler("data/pipeline.log", encoding="utf-8"),
    ],
)
log = logging.getLogger("pipeline")


# ── Manifest helpers ───────────────────────────────────────────────────────────
def load_manifest() -> Dict[str, Dict]:
    if MANIFEST_PATH.exists():
        try:
            return json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


def save_manifest(manifest: Dict[str, Dict]) -> None:
    MANIFEST_PATH.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


def load_review_queue() -> List[str]:
    if REVIEW_QUEUE.exists():
        try:
            return json.loads(REVIEW_QUEUE.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def save_review_queue(queue: List[str]) -> None:
    REVIEW_QUEUE.write_text(
        json.dumps(queue, ensure_ascii=False, indent=2),
        encoding="utf-8"
    )


# ── Schema builder ─────────────────────────────────────────────────────────────
def _rule_to_dict(r: EligibilityRule) -> Dict:
    if getattr(r, "branch_field", None) or (isinstance(r, dict) and "branch_field" in r):
        bf = r.branch_field if hasattr(r, "branch_field") else r["branch_field"]
        brs = r.branches if hasattr(r, "branches") else r["branches"]
        d: Dict[str, Any] = {
            "branch_field": bf,
            "branches": {
                b_name: [_rule_to_dict(br) if isinstance(br, EligibilityRule) else br for br in b_rules]
                for b_name, b_rules in brs.items()
            }
        }
        if getattr(r, "note", None):
            d["note"] = r.note
        return d
    d: Dict[str, Any] = {"field": r.field, "operator": r.operator, "value": r.value}
    if getattr(r, "raw_question", None):
        d["raw_question"] = r.raw_question
    if r.note:
        d["note"] = r.note
    return d


def extract_amount_tiers(benefits_text: str) -> List[Dict]:
    """Parse tiered benefits, slabs, or table rows into structured amount tiers."""
    import re
    tiers = []
    lines = [ln.strip() for ln in benefits_text.splitlines() if ln.strip()]

    # Helper to parse amount numbers
    def _parse_amt(text: str) -> Optional[int]:
        m = re.search(r'(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(lakh|lakhs|lahk|lahks|lac|lacs|crore|crores|cr|thousand|thousands|k)?\b', text, re.I)
        if not m:
            return None
        num_str = m.group(1).replace(',', '')
        try:
            val = float(num_str)
        except ValueError:
            return None
        unit = (m.group(2) or '').lower()
        if 'crore' in unit or unit == 'cr':
            val *= 10000000
        elif any(u in unit for u in ['lakh', 'lahk', 'lac']):
            val *= 100000
        elif 'thousand' in unit or unit == 'k':
            val *= 1000
        return int(val) if val.is_integer() else int(val)

    # 1. Pipe-table detection (e.g. state-wise subsidy tiers in PMAY-U)
    table_lines = [ln for ln in lines if '|' in ln]
    if len(table_lines) >= 2:
        headers = [h.strip() for h in table_lines[0].split('|')]
        for row in table_lines[1:]:
            cols = [c.strip() for c in row.split('|')]
            if len(cols) >= 2 and cols[0] and not cols[0].startswith('---'):
                label = cols[0]
                val_parts = []
                for i in range(1, len(cols)):
                    h_name = headers[i] if i < len(headers) else f'Col {i}'
                    if cols[i] and cols[i].lower() != 'do':
                        val_parts.append(f'{h_name}: {cols[i]}')
                    elif cols[i].lower() == 'do' and i < len(headers):
                        val_parts.append(f'{h_name}: As above')
                amt_str = '; '.join(val_parts) if val_parts else cols[1]
                tier_entry = {'label': label, 'amount': amt_str}
                num = _parse_amt(amt_str)
                if num:
                    tier_entry['max'] = num
                tiers.append(tier_entry)
        if tiers:
            return tiers

    # 2. Bullet / line with label: text (e.g. Shishu, Kishore, Tarun, Tarun Plus in MUDRA)
    for ln in lines:
        m = re.match(r'^[-*•]?\s*([A-Za-z0-9\s/&]+?)\s*:\s*(.*)', ln)
        if m:
            lbl = m.group(1).strip()
            desc = m.group(2).strip()
            if any(w in desc.lower() for w in ['rs', '₹', 'inr', 'lakh', 'crore', 'loan', 'free', 'cost', 'subsidy', 'covering', 'upto', 'up to']):
                tier_entry = {'label': lbl, 'amount': desc}
                m_upto = re.search(r'(?:upto|up to|maximum|max)\s*(?:rs\.?|₹|inr)?\s*([\d,]+(?:\.\d+)?\s*(?:lakh|lakhs|lahk|lahks|lac|lacs|crore|crores|cr|thousand|thousands|k)?)', desc, re.I)
                if m_upto:
                    max_val = _parse_amt(m_upto.group(0))
                    if max_val:
                        tier_entry['max'] = max_val
                m_above = re.search(r'(?:above|min|minimum|more than)\s*(?:rs\.?|₹|inr)?\s*([\d,]+(?:\.\d+)?\s*(?:lakh|lakhs|lahk|lahks|lac|lacs|crore|crores|cr|thousand|thousands|k)?)', desc, re.I)
                if m_above:
                    min_val = _parse_amt(m_above.group(0))
                    if min_val:
                        tier_entry['min'] = min_val
                if 'max' not in tier_entry:
                    any_num = _parse_amt(desc)
                    if any_num:
                        tier_entry['max'] = any_num
                tiers.append(tier_entry)

    # Only populate amount_tiers when 2+ distinct tiers with DIFFERENT amounts are detected;
    # otherwise leave it out and keep the plain amount/details fields.
    if len(tiers) >= 2:
        distinct_amounts = set()
        for t in tiers:
            amt_val = t.get("max") or t.get("min") or t.get("amount")
            if amt_val is not None:
                distinct_amounts.add(amt_val)
        if len(distinct_amounts) >= 2:
            return tiers
    return []


def _extract_benefits_structured(section: SectionText, api_data: Optional[Dict]) -> Dict:
    """Build a benefits dict from the section text + scheme metadata."""
    benefits_text = section.benefits.strip()
    category = (section.category or "").strip().lower()
    scheme_name = (section.scheme_name or "").strip().lower()

    # Category / name based classification first (for health & wellness / insurance schemes)
    is_insurance = (
        any(k in scheme_name for k in ["bima", "insurance", "arogya", "swasthya", "coverage", "health cover"])
        or (category == "health & wellness" and any(k in benefits_text.lower() for k in ["insurance", "hospital", "cashless", "cover", "treatment"]))
        or (category == "social security & pension" and any(k in benefits_text.lower() for k in ["bima", "insurance", "death cover", "accidental death"]))
    )

    if is_insurance:
        benefit_type = "insurance_coverage"
    else:
        benefit_type = "unknown"
        for kw, t in [
            ("pension", "pension"),
            ("scholarship", "scholarship"),
            ("loan", "loan"),
            ("subsidy", "subsidy"),
            ("skill", "skill_training"),
            ("training", "skill_training"),
            ("pucca house", "housing"),
            ("housing", "housing"),
            ("ration", "ration"),
            ("food", "ration"),
            ("bank account", "financial_access"),
            ("financial assistance", "cash_transfer"),
            ("cash assistance", "cash_transfer"),
            ("monthly assistance", "cash_transfer"),
            ("lump sum", "cash_transfer"),
            ("cash", "cash_transfer"),
            ("dbt", "cash_transfer"),
            ("inr", "cash_transfer"),
            ("₹", "cash_transfer"),
            ("rs.", "cash_transfer"),
            ("rs ", "cash_transfer"),
        ]:
            if kw in benefits_text.lower():
                benefit_type = t
                break

    # Try to extract amount
    amount_match = None
    for pat in [
        r"(?:inr|₹|rs\.?)\s*([\d,]+(?:\.\d+)?(?:\s*(?:lakh|lakhs|lahk|lahks|lac|lacs|crore|crores|cr|thousand|thousands|k))?)",
        r"([\d,]+(?:\.\d+)?)\s*(?:per\s*(?:year|annum|month|family|beneficiary))",
    ]:
        m = __import__("re").search(pat, benefits_text, __import__("re").I)
        if m:
            amount_match = m.group(0).strip()
            break

    amount_tiers = extract_amount_tiers(benefits_text)

    res = {
        "type": benefit_type,
        "amount": amount_match,
        "disbursal": None,
        "details": [benefits_text[:500]] if benefits_text else [],
    }
    if amount_tiers:
        res["amount_tiers"] = amount_tiers
    return res



def _extract_application_structured(
    section: SectionText,
    fetch_result: FetchResult,
) -> Dict:
    """Build an application dict."""
    app_text = section.application.strip()
    mode = "offline"
    portal = None

    # Determine mode
    if any(k in app_text.lower() for k in ["online", "portal", "website", "http", "www", ".gov.in"]):
        mode = "online"
    if any(k in app_text.lower() for k in ["offline", "branch", "office", "walk-in", "counter"]):
        if mode == "online":
            mode = "both"
        else:
            mode = "offline"

    # Try to extract a portal URL from app channels or text
    if fetch_result.appchan_data:
        for chan in fetch_result.appchan_data:
            if isinstance(chan, dict):
                url = chan.get("applicationUrl", "")
                if url and url.startswith("http"):
                    portal = url
                    break

    if not portal:
        url_match = __import__("re").search(
            r"https?://[a-zA-Z0-9\.\-_/\?=&%#]+", app_text
        )
        if url_match:
            portal = url_match.group(0)

    # Split steps
    steps = []
    for line in app_text.splitlines():
        line = line.strip().lstrip("-•*123456789.")
        line = line.strip()
        if line and len(line) > 10:
            steps.append(line)

    return {
        "mode": mode,
        "portal": portal,
        "steps": steps[:10],   # cap at 10 steps
    }


def build_output_record(
    row: Dict,
    fetch_result: FetchResult,
    section: SectionText,
    elig_output: EligibilityOutput,
    today: str,
) -> Dict:
    """Assemble the final JSON record matching scheme_detail_schema_examples.json."""

    # Source URLs
    source_urls = []
    if fetch_result.myscheme_url:
        source_urls.append(fetch_result.myscheme_url)
    if fetch_result.fallback_url and fetch_result.fallback_url not in source_urls:
        source_urls.append(fetch_result.fallback_url)
    for ref in section.references:
        if ref and ref not in source_urls:
            source_urls.append(ref)

    # Documents list
    docs_list = []
    raw_docs = section.documents.strip()
    if raw_docs:
        for line in raw_docs.splitlines():
            doc = line.strip().lstrip("-•*").strip()
            if doc and doc not in docs_list:
                docs_list.append(doc)

    # Status based on tier
    tier = row.get("tier", "extended")
    status = "pending_review" if tier == "priority" else "unverified"

    return {
        "scheme_id":   row["scheme_id"],
        "scheme_name": section.scheme_name or row["scheme_name"],
        "level":       section.level or row.get("level", ""),
        "state":       section.state if section.state not in (None, "nan", "None", "") else None,
        "category":    section.category or row.get("category", ""),
        "tier":        tier,
        "status":      status,
        "eligibility_rules": [_rule_to_dict(r) for r in elig_output.rules],
        "eligibility_notes": elig_output.notes if elig_output.notes else "",
        "benefits":    _extract_benefits_structured(section, fetch_result.api_data),
        "documents_required": docs_list,
        "application": _extract_application_structured(section, fetch_result),
        "source_urls": source_urls,
        "last_verified": today,
        "_pipeline_meta": {
            "llm_used":   elig_output.llm_used,
            "llm_model":  elig_output.llm_model,
            "parse_error": elig_output.parse_error,
            "slug":       fetch_result.slug,
            "fetch_outcome": fetch_result.outcome,
            "scraper_notes": fetch_result.notes,
        },
    }


def verify_numeric_rules_grounded(record: Dict) -> Tuple[bool, List[str]]:
    """
    Verify that every numeric value in eligibility_rules has a corresponding
    number or phrase in eligibility_notes.
    Returns (is_valid, list_of_ungrounded_descriptions).
    """
    notes = record.get("eligibility_notes", "") or ""
    t_notes = notes.lower()

    # Extract all numbers from eligibility_notes
    found_numbers = set()

    # 1. Digits with currency units (e.g. 10 lakh, 10,00,000, 1.20 lakh)
    for m in re.finditer(r'(?:₹|rs\.?|inr)?\s*(\d[\d,]*(?:\.\d+)?)\s*(lakh|lakhs|lahk|lahks|lac|lacs|crore|crores|cr|thousand|thousands|k)?\b', t_notes, re.I):
        num_str = m.group(1).replace(',', '')
        try:
            val = float(num_str)
        except ValueError:
            continue
        unit = (m.group(2) or '').lower()
        if 'crore' in unit or unit == 'cr':
            val *= 10000000
        elif any(u in unit for u in ['lakh', 'lahk', 'lac']):
            val *= 100000
        elif 'thousand' in unit or unit == 'k':
            val *= 1000
        found_numbers.add(int(val) if val.is_integer() else val)
        raw_val = float(num_str)
        found_numbers.add(int(raw_val) if raw_val.is_integer() else raw_val)

    # 2. Standalone digits (e.g. 18, 60, 25, 40, 79, 80, 2, 10)
    for m in re.finditer(r'\b\d+\b', t_notes):
        found_numbers.add(int(m.group(0)))

    # 3. Word numbers
    word_to_num = {
        'zero': 0, 'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5,
        'six': 6, 'seven': 7, 'eight': 8, 'nine': 9, 'ten': 10,
        'eleven': 11, 'twelve': 12, 'thirteen': 13, 'fourteen': 14,
        'fifteen': 15, 'sixteen': 16, 'seventeen': 17, 'eighteen': 18,
        'nineteen': 19, 'twenty': 20, 'thirty': 30, 'forty': 40,
        'fifty': 50, 'sixty': 60, 'seventy': 70, 'eighty': 80,
        'ninety': 90, 'hundred': 100,
    }
    for word, num in word_to_num.items():
        if re.search(r'\b' + re.escape(word) + r'\b', t_notes):
            found_numbers.add(num)

    def extract_flat_rules(r_list):
        flat = []
        for r in r_list:
            if isinstance(r, dict) and "branches" in r:
                for b_rules in r["branches"].values():
                    flat.extend(extract_flat_rules(b_rules))
            elif hasattr(r, "branches") and r.branches:
                for b_rules in r.branches.values():
                    flat.extend(extract_flat_rules(b_rules))
            else:
                flat.append(r)
        return flat

    flat_rules = extract_flat_rules(record.get("eligibility_rules", []))
    ungrounded = []

    for r in flat_rules:
        val = r.get("value") if isinstance(r, dict) else getattr(r, "value", None)
        field = r.get("field") if isinstance(r, dict) else getattr(r, "field", None)

        if isinstance(val, (int, float)) and not isinstance(val, bool):
            ival = int(val) if isinstance(val, float) and val.is_integer() else val
            if ival not in found_numbers and val not in found_numbers:
                ungrounded.append(f"{field}={val}")
        elif isinstance(val, list):
            for x in val:
                if isinstance(x, (int, float)) and not isinstance(x, bool):
                    ix = int(x) if isinstance(x, float) and x.is_integer() else x
                    if ix not in found_numbers and x not in found_numbers:
                        ungrounded.append(f"{field}[{x}]")

    return (len(ungrounded) == 0, ungrounded)


def verify_field_type_consistency(record: Dict) -> Tuple[bool, List[str]]:
    """
    Consistency check: if a rule's field name reads as boolean (starts with is_/has_/owns_/employed_/holds_,
    ends with _above_threshold, or is defined as boolean in profile_schema.json)
    but uses a numeric operator (<, >, <=, >=, between), flag it as inconsistent.
    Returns (is_consistent, list_of_mismatches).
    """
    bool_fields = set()
    schema_path = Path("config/profile_schema.json")
    if schema_path.exists():
        try:
            s_data = json.loads(schema_path.read_text(encoding="utf-8"))
            for f_name, f_def in s_data.get("fields", {}).items():
                if f_def.get("type") == "boolean":
                    bool_fields.add(f_name)
        except Exception:
            pass

    numeric_operators = {"<", ">", "<=", ">=", "between"}
    bool_prefixes = ("is_", "has_", "owns_", "employed_", "holds_")

    def extract_flat_rules(r_list):
        flat = []
        for r in r_list:
            if isinstance(r, dict) and "branches" in r:
                for b_rules in r["branches"].values():
                    flat.extend(extract_flat_rules(b_rules))
            elif hasattr(r, "branches") and r.branches:
                for b_rules in r.branches.values():
                    flat.extend(extract_flat_rules(b_rules))
            else:
                flat.append(r)
        return flat

    flat_rules = extract_flat_rules(record.get("eligibility_rules", []))
    mismatches = []

    for r in flat_rules:
        f = r.get("field") if isinstance(r, dict) else getattr(r, "field", None)
        op = r.get("operator") if isinstance(r, dict) else getattr(r, "operator", None)
        val = r.get("value") if isinstance(r, dict) else getattr(r, "value", None)

        if not f or f == "unmapped" or not op:
            continue

        if op in numeric_operators:
            is_bool_field = (
                any(f.startswith(pfx) for pfx in bool_prefixes)
                or f.endswith("_above_threshold")
                or f in bool_fields
            )
            if is_bool_field:
                mismatches.append(f"{f} (boolean field with numeric operator '{op}' value={val})")

    return (len(mismatches) == 0, mismatches)


# ── Process single scheme ──────────────────────────────────────────────────────
def process_scheme(
    row: Dict,
    api_key: Optional[str],
    resume: bool,
    manifest: Dict,
) -> str:
    """
    Full pipeline for one scheme.
    Returns: 'success' | 'partial' | 'unresolved' | 'failed'
    """
    scheme_id = row["scheme_id"]

    # Resume: skip if already successfully scraped
    if resume and scheme_id in manifest:
        prev = manifest[scheme_id].get("outcome", "")
        if prev == "success":
            log.info("[%s] resuming — already done, skipping", scheme_id)
            return "skip"

    log.info("-" * 60)
    log.info("[%s] START  %s", scheme_id, row["scheme_name"])

    today = date.today().isoformat()

    try:
        # ── 1. Scrape / fetch ────────────────────────────────────────────────
        fetch_result = resolve_and_fetch(row)
        log.info("[%s] fetch outcome: %s  slug: %s", scheme_id, fetch_result.outcome, fetch_result.slug)

        # ── 2. Extract sections ───────────────────────────────────────────────
        section = extract_sections(fetch_result, row)

        # ── 3. Structure eligibility ──────────────────────────────────────────
        elig_output = structure_eligibility(
            section,
            rules_schema=fetch_result.rules_data,
            api_key=api_key,
        )

        # ── 4. Build final record ─────────────────────────────────────────────
        record = build_output_record(row, fetch_result, section, elig_output, today)

        # ── 5. Save structured output ─────────────────────────────────────────
        out_path = DATA_STRUCTURED / f"{scheme_id}.json"
        out_path.write_text(
            json.dumps(record, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        log.info("[%s] saved -> %s", scheme_id, out_path)

        outcome = fetch_result.outcome

        # ── Coverage Assertion ────────────────────────────────────────────────
        schema_q_count = 0
        if fetch_result.rules_data:
            from rule_structurer import _extract_all_questions_from_schema
            schema_qs = _extract_all_questions_from_schema(fetch_result.rules_data)
            schema_q_count = len(schema_qs)

        def _count_rules(rule_list):
            cnt = 0
            for r in rule_list:
                if isinstance(r, dict) and "branches" in r:
                    cnt += 1  # Branch selector itself
                    for b_rules in r["branches"].values():
                        cnt += _count_rules(b_rules)
                elif hasattr(r, "branches") and r.branches:
                    cnt += 1  # Branch selector itself
                    for b_rules in r.branches.values():
                        cnt += _count_rules(b_rules)
                else:
                    cnt += 1
            return cnt

        rules_count = _count_rules(record["eligibility_rules"])
        merged_count = getattr(elig_output, "merged_questions_count", 0)
        effective_count = rules_count + merged_count
        if schema_q_count > 0 and effective_count < schema_q_count:
            log.warning(
                "[%s] LOUD WARNING - COVERAGE GAP DETECTED: %d questions extracted from schema walk vs %d effective entries in eligibility_rules!",
                scheme_id, schema_q_count, effective_count
            )
            outcome = "coverage_gap"

        # ── Numeric Grounding Assertion ───────────────────────────────────────
        is_grounded, ungrounded_items = verify_numeric_rules_grounded(record)
        if not is_grounded:
            log.warning(
                "[%s] LOUD WARNING - UNGROUNDED NUMERIC VALUE DETECTED: %s not found in eligibility_notes!",
                scheme_id, ", ".join(ungrounded_items)
            )
            outcome = "ungrounded_value"

        # ── Field Type Consistency Assertion ──────────────────────────────────
        is_consistent, type_mismatches = verify_field_type_consistency(record)
        if not is_consistent:
            log.warning(
                "[%s] LOUD WARNING - FIELD TYPE MISMATCH DETECTED: %s",
                scheme_id, ", ".join(type_mismatches)
            )
            outcome = "field_type_mismatch"

    except Exception as exc:
        log.error("[%s] EXCEPTION: %s\n%s", scheme_id, exc, traceback.format_exc())
        outcome = "failed"
        today = date.today().isoformat()

    # ── 6. Update manifest ────────────────────────────────────────────────────
    manifest[scheme_id] = {
        "scheme_name": row["scheme_name"],
        "tier": row.get("tier", ""),
        "outcome": outcome,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "slug": getattr(fetch_result if "fetch_result" in dir() else object(), "slug", None),
        "schema_questions_count": schema_q_count if "schema_q_count" in dir() else None,
        "eligibility_rules_count": len(record["eligibility_rules"]) if "record" in dir() else None,
    }
    save_manifest(manifest)
    return outcome


# ── Main ───────────────────────────────────────────────────────────────────────
def main():
    parser = argparse.ArgumentParser(description="SchemeSaarthi M1.2 scraper pipeline")
    parser.add_argument("--tier", choices=["priority", "extended", "all"], default="all")
    parser.add_argument("--ids", nargs="*", help="Specific scheme_ids to process")
    parser.add_argument("--resume", action=argparse.BooleanOptionalAction, default=True)
    parser.add_argument("--api-key", help="Gemini API key (or set GEMINI_API_KEY env var)")
    args = parser.parse_args()

    api_key = args.api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        log.warning(
            "No GEMINI_API_KEY set — LLM structuring will be skipped. "
            "Eligibility will still be extracted as raw text and schema rules."
        )

    # Load seed CSV
    df = pd.read_csv("schemes_seed.csv")
    df["state"] = df["state"].fillna("")

    # Filter
    if args.ids:
        df = df[df["scheme_id"].isin(args.ids)]
        log.info("Processing %d specific schemes: %s", len(df), args.ids)
    elif args.tier == "priority":
        df = df[df["tier"] == "priority"]
        log.info("Processing %d priority schemes", len(df))
    elif args.tier == "extended":
        df = df[df["tier"] == "extended"]
        log.info("Processing %d extended schemes", len(df))
    else:
        # Priority first, then extended
        df_p = df[df["tier"] == "priority"]
        df_e = df[df["tier"] == "extended"]
        df = pd.concat([df_p, df_e], ignore_index=True)
        log.info("Processing all %d schemes (priority first)", len(df))

    manifest = load_manifest()
    review_queue = load_review_queue()

    counts = {"success": 0, "partial": 0, "unresolved": 0, "resolved_mismatch": 0, "failed": 0, "skip": 0}

    for _, row in df.iterrows():
        row_dict = row.to_dict()
        outcome = process_scheme(row_dict, api_key, args.resume, manifest)
        counts[outcome] = counts.get(outcome, 0) + 1

        # Add priority schemes to review queue only if legitimately successful or partial
        if row_dict.get("tier") == "priority" and outcome in ("success", "partial"):
            sid = row_dict["scheme_id"]
            if sid not in review_queue:
                review_queue.append(sid)
                save_review_queue(review_queue)

    # ── Update schemes_seed.csv with resolved URLs ───────────────────────────
    try:
        seed_df = pd.read_csv("schemes_seed.csv")
        updated_count = 0
        for idx, s_row in seed_df.iterrows():
            sid = s_row["scheme_id"]
            if sid in manifest and manifest[sid].get("outcome") in ("success", "partial"):
                slug_val = manifest[sid].get("slug")
                if slug_val:
                    resolved_url = f"https://www.myscheme.gov.in/schemes/{slug_val}"
                    seed_df.at[idx, "source_url"] = resolved_url
                    updated_count += 1
        seed_df.to_csv("schemes_seed.csv", index=False)
        log.info("Updated %d source_urls in schemes_seed.csv", updated_count)
    except Exception as exc:
        log.warning("Could not update schemes_seed.csv: %s", exc)

    # ── Summary ───────────────────────────────────────────────────────────────
    log.info("=" * 60)
    log.info("PIPELINE COMPLETE")
    log.info("  Success:           %d", counts.get("success", 0))
    log.info("  Partial:           %d", counts.get("partial", 0))
    log.info("  Resolved Mismatch: %d", counts.get("resolved_mismatch", 0))
    log.info("  Unresolved:        %d", counts.get("unresolved", 0))
    log.info("  Failed:            %d", counts.get("failed", 0))
    log.info("  Skipped:           %d", counts.get("skip", 0))
    log.info("Manifest: %s", MANIFEST_PATH)
    log.info("Review queue (%d): %s", len(review_queue), REVIEW_QUEUE)


if __name__ == "__main__":
    main()
