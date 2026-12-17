"""
rule_structurer.py  —  SchemeSaarthi M1.2
Converts free-text and SSG rules schemas into structured {field, operator, value} rules
targeting the Canonical Profile Schema (config/profile_schema.json).

Public surface:
    structure_eligibility(
        section_text: SectionText,
        rules_schema: Optional[dict],
        api_key: Optional[str] = None,
    ) -> EligibilityOutput

The structured rules NEVER overwrite the raw eligibility text — both are preserved.
Unmapped rules emit {"field": "unmapped", "operator": None, "value": None, "raw_question": "..."}
and flag the scheme for review in data/manual_mapping_needed.json.
"""

import json
import logging
import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, List, Optional, Set, Tuple

log = logging.getLogger("rule_structurer")

SCHEMA_FILE = Path("config/profile_schema.json")
MANUAL_MAPPING_PATH = Path("data/manual_mapping_needed.json")


# ── Load Canonical Fields ──────────────────────────────────────────────────────
def load_canonical_fields() -> Set[str]:
    if SCHEMA_FILE.exists():
        try:
            data = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
            fields = set(data.get("fields", {}).keys())
            if fields:
                return fields
        except Exception as exc:
            log.warning("Could not read config/profile_schema.json: %s", exc)

    return {
        "age",
        "gender",
        "state",
        "citizenship",
        "annual_income",
        "monthly_pension_amount",
        "poverty_line_status",
        "income_category",
        "premium_tier",
        "occupation",
        "land_ownership",
        "is_institutional_landholder",
        "holds_constitutional_or_elected_post",
        "education_level",
        "social_category",
        "marital_status",
        "disability_status",
        "is_govt_employee_or_pensioner",
        "is_income_tax_payer",
        "is_registered_professional",
        "is_nri",
        "family_deceased_breadwinner.occurred",
        "family_deceased_breadwinner.age_at_death",
        "applicant_relation",
        "has_girl_child",
        "girl_child_age",
        "girl_child_account_count",
        "has_existing_scheme_account",
        "enrolled_schemes",
        "requested_loan_amount",
        "area_of_residence",
        "auto_inclusion_criteria",
        "deprivation_criteria",
        "exclusion_criteria",
        "is_bank_defaulter",
        "loan_purpose",
        "business_activity",
        "household_annual_income",
        "individual_annual_income",
        "disability_percentage",
        "application_type",
        "has_govt_employed_family_member",
        "family_member_monthly_income_above_threshold",
    }


CANONICAL_FIELDS = load_canonical_fields()


# ── Word to Number support ─────────────────────────────────────────────────────
WORD_TO_NUMBER = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
    "twenty-five": 25, "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
}

NUM_WORDS = "|".join(WORD_TO_NUMBER.keys())


def parse_num(val_str: Optional[str]) -> Optional[int]:
    if not val_str:
        return None
    val_str = val_str.strip().lower()
    if val_str.isdigit():
        return int(val_str)
    return WORD_TO_NUMBER.get(val_str)


def extract_first_num(text: str, prefix_pattern: str = "") -> Optional[int]:
    """Find a number (digit or spelled out word) optionally preceded by a regex prefix."""
    pat = rf"{prefix_pattern}\s*(\d+|{NUM_WORDS})\b"
    m = re.search(pat, text, re.I)
    if m:
        return parse_num(m.group(1))
    return None


def parse_currency_amount(text: str) -> Optional[int]:
    """Extract a currency amount converting lakhs/crores/thousands to integer."""
    m = re.search(r'(?:₹|rs\.?|inr)?\s*([\d,]+(?:\.\d+)?)\s*(lakhs|lakh|lahks|lahk|lacs|lac|crores|crore|cr|thousands|thousand|k)?\b', text, re.I)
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


def register_canonical_field(field_name: str, field_type: str = "number", description: str = ""):
    """Automatically register a derived field in config/profile_schema.json and CANONICAL_FIELDS."""
    global CANONICAL_FIELDS
    CANONICAL_FIELDS.add(field_name)
    if SCHEMA_FILE.exists():
        try:
            data = json.loads(SCHEMA_FILE.read_text(encoding="utf-8"))
            fields = data.setdefault("fields", {})
            if field_name not in fields:
                fields[field_name] = {
                    "type": field_type,
                    "description": description or f"Auto-registered field: {field_name}"
                }
                SCHEMA_FILE.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")
        except Exception as exc:
            log.warning("Could not update %s: %s", SCHEMA_FILE, exc)


def derive_field_from_context(text: str) -> Optional[str]:
    """Derive a canonical profile field name from question context. Never emits 'numeric_threshold'."""
    tl = text.lower()
    if any(k in tl for k in ["credit needed", "loan needed", "requested loan", "loan amount", "credit amount", "credit"]):
        field_name = "requested_loan_amount"
    elif any(k in tl for k in ["land holding", "land size", "acres", "hectares"]):
        field_name = "land_size_acres"
    elif any(k in tl for k in ["disability", "handicap", "divyang", "pwd"]):
        field_name = "disability_percentage"
    elif any(k in tl for k in ["age", "years or above", "years of age", "years in age"]) and not any(w in tl for w in ["family", "household", "member", "literate", "deceased", "girl child"]):
        field_name = "age"
    else:
        m = re.search(r"is\s+(?:the\s+|your\s+)?([a-z\s]+?)\s+(?:less than|more than|greater than|below|above|upto|at most)", tl)
        if m:
            raw_target = m.group(1).strip()
            if " or " in raw_target or any(raw_target.startswith(p) for p in ["employed", "working", "living"]):
                field_name = None
            else:
                words = [w.strip() for w in raw_target.split() if w.strip()]
                field_name = "_".join(words[:4]) if words else None
        else:
            field_name = None

    if field_name:
        register_canonical_field(field_name, "number", f"Auto-derived numeric field from: {text[:60]}")
    return field_name


def parse_numeric_threshold(text: str, eligibility_text: str = "") -> Optional[tuple]:
    """
    Generic extraction for 'Is [FIELD] less than/less than or equal to/more than ₹X?'
    Returns (target_field, operator, value) or None.
    """
    t_lower = text.lower()
    val = parse_currency_amount(text)
    if val is None:
        m_num = re.search(r"\b(\d[\d,]*)\b", text)
        if m_num and any(w in t_lower for w in ["less than", "more than", "greater than", "upto", "at most", "at least", "or more", "and above", "or above", "below", "above"]):
            try:
                val = int(m_num.group(1).replace(",", ""))
            except ValueError:
                return None
        else:
            return None

    op = None
    if re.search(r'\b(?:less than or equal to|less than equal to|at most|upto|up to|not exceeding|no more than)\b', t_lower) or '<=' in t_lower:
        op = '<='
    elif re.search(r'\b(?:more than or equal to|greater than or equal to|at least|minimum of|or more|and above|or above)\b', t_lower) or '>=' in t_lower:
        op = '>='
    elif re.search(r'\b(?:less than|below|under)\b', t_lower) or '<' in t_lower:
        op = '<'
    elif re.search(r'\b(?:more than|greater than|above|exceeding)\b', t_lower) or '>' in t_lower:
        op = '>'

    if not op:
        return None

    target_field = None
    if re.search(r'\b(?:individual|personal|your\s+own)\s+(?:annual\s+)?income\b', t_lower):
        target_field = 'individual_annual_income'
    elif re.search(r'\b(?:family|household|family\'s|household\'s)\s+(?:annual\s+)?income\b', t_lower):
        target_field = 'household_annual_income'
    elif re.search(r'\b(?:annual|gross)?\s*income\b', t_lower):
        target_field = 'annual_income'
    elif re.search(r'\b(?:monthly\s+pension|pension\s+amount)\b', t_lower):
        target_field = 'monthly_pension_amount'
    else:
        target_field = derive_field_from_context(text)

    # Invert polarity if raw question is an exclusion check ("is [field] more than X?")
    # but notes/criteria describe an upper limit ("should not exceed", "up to", "maximum", or income ceiling)
    if op in ('>', '>=') and target_field in ('annual_income', 'household_annual_income', 'individual_annual_income'):
        op = '<='
    elif op in ('>', '>=') and eligibility_text:
        e_lower = eligibility_text.lower()
        if any(w in e_lower for w in ["should not exceed", "must not exceed", "not exceed", "not exceeding", "no more than", "up to", "upto", "maximum", "less than or equal to"]):
            op = '<='

    if target_field and op and val is not None:
        return (target_field, op, val)
    return None


def to_clean_category_code(text: str) -> str:
    """Normalize a category description into a clean snake_case category code without truncation."""
    text = re.sub(r"^\$\%(.*?)\%\$$", r"\1", text.strip())
    text = re.sub(r"^[0-9]+[\.\)]\s*|^[-*•]\s*", "", text)
    text = re.sub(r"SC/ST", "sc_st", text)
    tl = text.lower()

    # 1. Rural Auto-Inclusion
    if "shelter" in tl and "without" in tl:
        return "households_without_shelter"
    if "destitute" in tl or "alms" in tl:
        return "destitute_living_on_alms"
    if "scavenger" in tl:
        return "manual_scavenger_families"
    if "primitive tribal" in tl:
        return "primitive_tribal_groups"
    if "bonded labour" in tl:
        return "legally_released_bonded_labour"

    # 2. Rural Deprivation
    if "kucha" in tl:
        return "one_room_kucha_walls_roof"
    if "no adult male" in tl:
        return "no_adult_male_member_16_to_59"
    if "no adult member" in tl:
        return "no_adult_member_16_to_59"
    if "disabled" in tl:
        return "disabled_member_no_able_bodied_adult"
    if "scheduled caste" in tl or "sc/st" in tl or "sc_st" in tl:
        return "sc_st_households"
    if "landless" in tl or "casual labour" in tl:
        return "landless_manual_casual_labour"

    # 3. Urban Occupations
    if "ragpicker" in tl:
        return "ragpicker"
    if "beggar" in tl:
        return "beggar"
    if "domestic worker" in tl:
        return "domestic_worker"
    if "street vendor" in tl or "cobbler" in tl or "hawker" in tl:
        return "street_vendor_cobbler_hawker"
    if "construction worker" in tl or "plumber" in tl or "mason" in tl or "coolie" in tl:
        return "construction_worker_plumber_mason"
    if "sweeper" in tl or "sanitation" in tl or "mali" in tl:
        return "sweeper_sanitation_worker_mali"
    if "home-based" in tl or "artisan" in tl or "handicrafts" in tl or "tailor" in tl:
        return "home_based_worker_artisan_tailor"
    if "transport worker" in tl or "driver" in tl or "conductor" in tl or "rickshaw" in tl:
        return "transport_worker_driver_conductor"
    if "shop worker" in tl or "peon" in tl or "waiter" in tl:
        return "shop_worker_assistant_peon"
    if "electrician" in tl or "mechanic" in tl or "repair worker" in tl:
        return "electrician_mechanic_assembler"
    if "washer" in tl or "chowkidar" in tl:
        return "washerman_chowkidar"
    if "food security" in tl or "nfsa" in tl:
        return "NFSA_eligible"
    if "secc" in tl:
        return "SECC_2011_eligible"
    if "contract worker" in tl:
        return "govt_contract_worker"
    if "small or marginal farmer" in tl:
        return "small_marginal_farmer"
    if "covid" in tl:
        return "covid_exgratia_recipient_2021"
    if "ews" in tl:
        return "EWS"

    # 4. Exclusion Criteria (HW-001 / SECC)
    if "two, three, or four-wheeler" in tl or "motorized fishing boat" in tl or "two, three" in tl:
        return "owns_motorized_vehicle_or_fishing_boat"
    if "mechanized farming" in tl:
        return "owns_mechanized_farming_equipment"
    if "kisan cards" in tl or "kisan card" in tl or "credit limit of ₹50,000" in tl or "50,000" in tl:
        return "kisan_credit_card_limit_above_50k"
    if "employed by the government" in tl or "employed by government" in tl:
        return "employed_by_government"
    if "government-managed non-agricultural" in tl or "non-agricultural enterprises" in tl:
        return "govt_managed_non_agricultural_enterprise_employee"
    if "monthly income above" in tl or "income above ₹10,000" in tl or "income above 10,000" in tl:
        return "monthly_income_above_10000"
    if "refrigerator" in tl or "landline" in tl:
        return "owns_refrigerator_or_landline"
    if "solidly built house" in tl or "decent, solidly" in tl:
        return "pucca_house_or_solidly_built"
    if "5 acres" in tl:
        return "owns_5_acres_or_more_agricultural_land"

    # 5. Loan / Business Activities (MUDRA / BE-001)
    if "transport vehicle" in tl:
        return "transport_vehicle_loans_commercial"
    if "trader" in tl or "shopkeeper" in tl or "vendors" in tl:
        return "business_loans_traders_shopkeepers_service"
    if "equipment finance" in tl:
        return "equipment_finance_for_micro_units"
    if "agri-allied" in tl or "allied to agriculture" in tl or "agriculture" in tl:
        return "agri_allied_non_farm_income_activities"
    if "tractor" in tl or "tiller" in tl or "two wheeler" in tl:
        return "tractors_tillers_commercial_two_wheelers"
    if "mudra card" in tl or "working capital" in tl:
        return "working_capital_loan_mudra_cards"
    if "community" in tl or "social & personal" in tl:
        return "community_social_personal_service"
    if "food product" in tl:
        return "food_products_sector"
    if "textile product" in tl:
        return "textile_products_sector"

    # 6. Generic clean snake_case fallback: preserve complete phrases without mid-word cuts
    t = re.sub(r"[₹/–—\(\)\,\.\;\:\'\"\?]", " ", text)
    words = [w.strip().lower() for w in t.split() if w.strip()]
    while words and words[0] in ("you", "are", "do", "have", "is", "a", "an", "the", "for", "in", "with", "of"):
        words.pop(0)
    return "_".join(words[:10]) if words else "category"


# ── Output types ───────────────────────────────────────────────────────────────
@dataclass
class EligibilityRule:
    field: Optional[str] = None
    operator: Optional[str] = None  # equals | between | in | not_in | contains | >= | <= | > | < | in_any | none_of | None
    value: Any = None
    note: Optional[str] = None
    raw_question: Optional[str] = None
    branch_field: Optional[str] = None
    branches: Optional[Dict[str, List[Any]]] = None


@dataclass
class EligibilityOutput:
    rules: List[EligibilityRule] = field(default_factory=list)
    notes: str = ""        # original extracted text — always preserved
    llm_used: bool = False
    llm_model: str = ""
    parse_error: Optional[str] = None
    merged_questions_count: int = 0


# ── Schema deep traversal ─────────────────────────────────────────────────────
def _extract_all_questions_from_schema(rules_schema: Dict) -> List[Dict]:
    """
    Walk the schema tree starting from root properties, following oneOf dependencies
    in depth-first / sequence order so questions follow natural eligibility progression.
    """
    schema = rules_schema.get("schema", {}) if isinstance(rules_schema, dict) else {}
    if not schema:
        return []

    questions = []
    seen_keys = set()
    deps = schema.get("dependencies", {})

    def add_prop(k, v, parent=None):
        if not isinstance(v, dict):
            return
        title = v.get("title", "").strip()
        points = v.get("points", [])
        enum = v.get("enum", [])
        ptype = v.get("type")
        clean_title = re.sub(r"\$%(.*?)%\$", r"\1", title).strip()

        if clean_title or points:
            if k not in seen_keys:
                seen_keys.add(k)
                questions.append({
                    "key": k,
                    "title": clean_title,
                    "raw_title": title,
                    "points": points,
                    "enum": enum,
                    "type": ptype,
                    "parent": parent,
                })

    traversal_queue = []

    # 1. Root properties
    for k, v in schema.get("properties", {}).items():
        add_prop(k, v)
        traversal_queue.append(k)

    # 2. Follow dependencies in sequence
    while traversal_queue:
        curr_key = traversal_queue.pop(0)
        if curr_key in deps:
            dep_def = deps[curr_key]
            for branch in dep_def.get("oneOf", []):
                for child_k, child_v in branch.get("properties", {}).items():
                    if child_k != curr_key:
                        add_prop(child_k, child_v, parent=curr_key)
                        if child_k not in traversal_queue:
                            traversal_queue.append(child_k)

    return questions


# ── Question to Rule semantic mapper ──────────────────────────────────────────
def _map_question_to_rules(
    q: Dict,
    scheme_id: str = "",
    scheme_name: str = "",
    scheme_state: Optional[str] = None,
    eligibility_text: str = "",
) -> List[EligibilityRule]:
    """
    Translate a single schema question and any bullet points into computable
    canonical profile rules based on semantic analysis.
    """
    key = q.get("key", "")
    title = q.get("title", "")
    points = q.get("points", [])
    t_lower = title.lower()

    # Generic check: Cross-scheme promotional/wizard question referencing a DIFFERENT scheme by name
    # e.g., question asks to open an account in "Sukanya Samriddhi" while evaluating an awareness scheme
    if "sukanya samriddhi" in t_lower and "sukanya" not in scheme_name.lower():
        return []

    # Household literate adult check (e.g. SECC deprivation parameter)
    if "literate" in t_lower or key == "LiterateMember":
        return [EligibilityRule(field="unmapped", operator=None, value=None, raw_question=title or key)]

    # Household member govt employed or earning > 10,000 threshold (SECC exclusion)
    if ("employed with the government" in t_lower or key == "Employed") and ("earning more than" in t_lower or "10,000" in t_lower or "10000" in t_lower):
        register_canonical_field("has_govt_employed_family_member", "boolean", "Whether any household member is employed with government")
        register_canonical_field("family_member_monthly_income_above_threshold", "boolean", "Whether any household member earns more than ₹10,000/month")
        return [
            EligibilityRule(field="has_govt_employed_family_member", operator="equals", value=False),
            EligibilityRule(field="family_member_monthly_income_above_threshold", operator="equals", value=False),
        ]

    # 1. NRI check
    if key == "IsNri" or "non-resident indian" in t_lower or "is_nri" in t_lower:
        return [EligibilityRule(field="is_nri", operator="equals", value=False)]

    # 2. Registered professional
    if key == "Professional" or "doctor, engineer, lawyer" in t_lower or "professional like" in t_lower:
        return [EligibilityRule(field="is_registered_professional", operator="equals", value=False)]

    # 3. Income Tax Payer
    if key == "TaxPayer" or ("paid income tax" in t_lower or "income taxpayers" in t_lower):
        return [EligibilityRule(field="is_income_tax_payer", operator="equals", value=False)]

    # 4. Pensioner / Pension amount threshold
    if key == "Pensioner" or "monthly pension of rs" in t_lower or "10,000/- or more" in t_lower or "10000" in t_lower:
        num = extract_first_num(t_lower, r"(?:rs\.?|inr)\s*")
        if num is None and ("10000" in t_lower or "10,000" in t_lower):
            num = 10000
        if num is not None:
            return [EligibilityRule(field="monthly_pension_amount", operator="<", value=num)]
        return [EligibilityRule(field="is_govt_employee_or_pensioner", operator="equals", value=False)]

    # 5. Govt employee or pensioner (no hardcoded scheme notes)
    if (
        key in ("Officer", "areYouAWorkingretired", "isAnyone")
        or "serving or retired officer" in t_lower
        or "working/retired government employee" in t_lower
        or "government employee or pensioner" in t_lower
    ):
        return [EligibilityRule(field="is_govt_employee_or_pensioner", operator="equals", value=False)]

    # 7. Citizenship / Resident Indian
    if (
        key in ("IndianCitizen", "CitizenOfIndia")
        or "indian citizen" in t_lower
        or "citizen of india" in t_lower
        or "resident indian" in t_lower
    ):
        return [EligibilityRule(field="citizenship", operator="equals", value=True)]

    # 8. Occupation & Land
    if key == "LandHolder" or "landholder farmers" in t_lower or "landholder farmer" in t_lower:
        return [EligibilityRule(field="occupation", operator="equals", value="farmer")]
    if key == "CultivableLand" or "cultivable land" in t_lower:
        return [EligibilityRule(field="land_ownership", operator="equals", value=True)]
    if key == "InstitutionalLand" or "institutional land" in t_lower:
        return [EligibilityRule(field="is_institutional_landholder", operator="equals", value=False)]

    # 9. Constitutional post
    if key == "FormerMinister" or "former or present minister" in t_lower or "constitutional" in t_lower:
        return [EligibilityRule(field="holds_constitutional_or_elected_post", operator="equals", value=False)]

    # 10. Poverty / BPL
    if key == "UnderBPL" or "below poverty line" in t_lower or "(bpl)" in t_lower:
        return [EligibilityRule(field="poverty_line_status", operator="equals", value="BPL")]

    # 11. Deceased breadwinner: Age first, then occurred
    if key == "DeceasedAge" or ("deceased breadwinner" in t_lower and ("between" in t_lower or "age" in t_lower)):
        m_btw = re.search(rf"between\s+(\d+|{NUM_WORDS})\s*(?:years)?\s*and\s+(\d+|{NUM_WORDS})", t_lower)
        if m_btw:
            n1 = parse_num(m_btw.group(1))
            n2 = parse_num(m_btw.group(2))
            if n1 is not None and n2 is not None:
                return [EligibilityRule(
                    field="family_deceased_breadwinner.age_at_death",
                    operator="between",
                    value=[n1, n2]
                )]
    if key == "BreadwinnerDead" or ("breadwinner" in t_lower and ("passed away" in t_lower or "deceased" in t_lower)):
        return [EligibilityRule(field="family_deceased_breadwinner.occurred", operator="equals", value=True)]

    # 12. State residence from question text
    m_res = re.search(r"resident of ([A-Za-z ]+)", title, re.I)
    if m_res:
        st = m_res.group(1).strip(" ?.")
        st = re.sub(r"\s+(?:state|ut|union\s+territory)\b.*$", "", st, flags=re.I).strip()
        return [EligibilityRule(field="state", operator="equals", value=st)]

    # 13. Gender
    is_female_mentioned = bool(re.search(r"\b(are you a woman|female|identif(?:y|ies) as female)\b", t_lower))
    is_male_mentioned = bool(re.search(r"\b(are you a man|male)\b", t_lower))
    if is_female_mentioned and is_male_mentioned:
        # Multiple selectable options: check if scheme context explicitly restricts to a single gender
        context_str = (scheme_name + " " + eligibility_text).lower()
        if any(w in context_str for w in ["widow", "widows", "maternity", "pregnant", "lactating", "only women", "women only", "female only", "for women"]):
            return [EligibilityRule(field="gender", operator="equals", value="female")]
        elif any(w in context_str for w in ["only men", "men only", "male only", "for men"]):
            return [EligibilityRule(field="gender", operator="equals", value="male")]
        else:
            return [EligibilityRule(field="unmapped", operator=None, value=None, raw_question=title or key)]
    elif is_female_mentioned:
        return [EligibilityRule(field="gender", operator="equals", value="female")]
    elif is_male_mentioned:
        return [EligibilityRule(field="gender", operator="equals", value="male")]

    # 14. Marital status
    if re.search(r"\b(widow|widowed)\b", t_lower):
        return [EligibilityRule(field="marital_status", operator="equals", value="widowed")]

    # 15. Age range / thresholds (with word-to-number support)
    if "girl child" not in t_lower and "deceased" not in t_lower and not any(w in t_lower for w in ["family", "household", "member"]):
        m_age_btw = re.search(rf"age\s+between\s+(\d+|{NUM_WORDS})\s+(?:-|to|and)\s+(\d+|{NUM_WORDS})", t_lower)
        if m_age_btw:
            n1 = parse_num(m_age_btw.group(1))
            n2 = parse_num(m_age_btw.group(2))
            if n1 is not None and n2 is not None:
                return [EligibilityRule(field="age", operator="between", value=[n1, n2])]

        m_above = (
            re.search(rf"age\s+(?:of\s+)?(\d+|{NUM_WORDS})\s*(?:or above|years and above)", t_lower)
            or re.search(rf"(?:above|at least)\s+(\d+|{NUM_WORDS})\s*years", t_lower)
            or re.search(rf"(\d+|{NUM_WORDS})\s*years\s*(?:or above|and above|or more)(?:\s*in age)?", t_lower)
            or re.search(rf"above\s+(\d+|{NUM_WORDS})\s*years in age", t_lower)
        )
        if m_above:
            num = parse_num(m_above.group(1))
            if num is not None:
                return [EligibilityRule(field="age", operator=">=", value=num)]

    # 15b. Disability percentage
    if any(k in t_lower for k in ["disability", "divyang", "pwd", "handicap"]) and ("%" in t_lower or "percent" in t_lower):
        m_pct = re.search(r'(\d+)\s*(?:%|percent)', t_lower) or re.search(r'(?:%|percent)\s*(\d+)', t_lower)
        if m_pct:
            val = int(m_pct.group(1))
            op = ">=" if any(w in t_lower for w in ["or more", "more than", "above", "at least", "minimum", ">="]) else "equals"
            register_canonical_field("disability_percentage", "number", "Certified disability percentage (0-100)")
            return [EligibilityRule(field="disability_percentage", operator=op, value=val)]

    # 16. Enrolled schemes
    m_sch = re.search(r'enrolled under the [“"\']?([^"’\']+)["’\']?\s+scheme', title, re.I)
    if m_sch:
        return [EligibilityRule(field="enrolled_schemes", operator="contains", value=m_sch.group(1).strip())]

    # 17. Guardian of a girl child (e.g. Sukanya Samriddhi)
    if "guardian of a girl child" in t_lower or ("guardian" in t_lower and "girl child" in t_lower and "account" not in t_lower and "age" not in t_lower):
        return [
            EligibilityRule(field="has_girl_child", operator="equals", value=True),
            EligibilityRule(field="applicant_relation", operator="equals", value="parent_or_guardian"),
        ]

    # 18. Individual scheme account already open
    if "account already open in her name" in t_lower or "already open in her name under this scheme" in t_lower:
        return [EligibilityRule(field="has_existing_scheme_account", operator="equals", value=False)]

    # 19. Family account limit
    if "already have accounts under this scheme" in t_lower or "already have an account" in t_lower:
        num = extract_first_num(t_lower)
        if num is not None:
            return [EligibilityRule(field="girl_child_account_count", operator="<", value=num)]
        return [EligibilityRule(field="has_existing_scheme_account", operator="equals", value=False)]

    # 20. Girl child age (with word-to-number support, e.g. "less than ten years", "below 10 years of age")
    if "girl child" in t_lower:
        m_gc_age = (
            re.search(rf"(?:below|under|less than)\s+(\d+|{NUM_WORDS})\s*(?:years|yrs)?\s*(?:in age|of age)", t_lower)
            or re.search(rf"(?:below|under|less than)\s+(\d+|{NUM_WORDS})\s*(?:years|yrs)\b", t_lower)
            or re.search(rf"age\s+(?:below|under|less than)\s+(\d+|{NUM_WORDS})", t_lower)
        )
        if m_gc_age and not any(w in t_lower for w in ["children", "accounts", "account"]):
            num = parse_num(m_gc_age.group(1))
            if num is not None:
                res = []
                if "does your family have a girl child" in t_lower or "have a girl child" in t_lower:
                    res.append(EligibilityRule(field="has_girl_child", operator="equals", value=True))
                res.append(EligibilityRule(field="girl_child_age", operator="<", value=num))
                return res

    # 21. Free benefits / categories (Generic multi-tier benefit structure)
    if "free benefits" in t_lower or ("categories" in t_lower and points and any(w in " ".join(points).lower() for w in ["food security", "nfsa", "secc"])):
        cats = []
        for p in points:
            pl = p.lower()
            if "food security" in pl or "nfsa" in pl:
                cats.append("NFSA_eligible")
            elif "secc" in pl:
                cats.append("SECC_2011_eligible")
            elif "contract worker" in pl:
                cats.append("govt_contract_worker")
            elif "small or marginal farmer" in pl:
                cats.append("small_marginal_farmer")
            elif "covid" in pl:
                cats.append("covid_exgratia_recipient_2021")
            elif "destitute" in pl or "helpless" in pl or "ews" in pl:
                cats.append("EWS")
        if cats:
            res = []
            if scheme_state:
                res.append(EligibilityRule(field="state", operator="equals", value=scheme_state))
            res.append(EligibilityRule(field="income_category", operator="in_any", value=cats))
            # Multi-tier scheme detected generically from "categories of free benefits"
            res.append(EligibilityRule(field="premium_tier", operator="in", value=["free", "subsidized_850_per_year"]))
            return res

    # 22. Category membership checks ("match at least one of N categories", operator="in_any")
    # A. Area of residence
    if "area of residence" in t_lower or (key == "Area" and ("rural" in t_lower or "urban" in t_lower)):
        enum_vals = [e.lower() for e in q.get("enum", []) if isinstance(e, str)] or ["rural", "urban"]
        register_canonical_field("area_of_residence", "string", "Area classification of residence (rural/urban)")
        return [EligibilityRule(field="area_of_residence", operator="in_any", value=enum_vals)]

    # Explicit guard: school/institution types are not occupation; preserve unsupported school questions as unmapped
    if any(phrase in t_lower for phrase in ("is your school", "are you studying in one of these schools", "school one of the following")):
        return [EligibilityRule(field="unmapped", operator=None, value=None, raw_question=title)]

    # B. Occupation categories ("is your occupation one of the following")
    if (
        "occupation" in t_lower
        and ("one of the following" in t_lower or "following" in t_lower or "category" in t_lower)
        and not any(w in t_lower for w in ("school", "institution", "college", "university"))
    ):
        if points:
            cats = [to_clean_category_code(p) for p in points if p]
            return [EligibilityRule(field="occupation", operator="in_any", value=cats)]

    # C. Auto-inclusion parameters ("qualify for at least one of the following five parameters")
    if ("five parameters" in t_lower or key == "doesYour") and points:
        cats = [to_clean_category_code(p) for p in points if p]
        register_canonical_field("auto_inclusion_criteria", "array", "SECC rural auto-inclusion criteria")
        return [EligibilityRule(field="auto_inclusion_criteria", operator="in_any", value=cats)]

    # C2. Deprivation / household parameters ("qualify for at least one of the following")
    if (
        "qualify for at least one of the following" in t_lower
        or "qualify for at least one" in t_lower
        or key == "doesYourHousehold"
    ) and points:
        cats = [to_clean_category_code(p) for p in points if p]
        register_canonical_field("deprivation_criteria", "array", "Qualifying socio-economic or rural deprivation criteria")
        return [EligibilityRule(field="deprivation_criteria", operator="in_any", value=cats)]

    # D. Exclusion criteria ("meet any one of the following criteria" / disqualifying asset list -> operator="none_of")
    if ("meet any one of the following" in t_lower or key == "doYou" or "exclusion" in t_lower) and points:
        cats = [to_clean_category_code(p) for p in points if p]
        register_canonical_field("exclusion_criteria", "array", "Socio-economic exclusion asset/income parameters")
        return [EligibilityRule(field="exclusion_criteria", operator="none_of", value=cats)]

    # E. Loan purpose categories
    if ("loan" in t_lower and "following purposes" in t_lower) or key == "LoanPurpose":
        if points:
            cats = [to_clean_category_code(p) for p in points if p]
            register_canonical_field("loan_purpose", "array", "Qualifying commercial or business loan purposes")
            return [EligibilityRule(field="loan_purpose", operator="in_any", value=cats)]

    # F. Business activity categories
    if ("activity" in t_lower and "one of the following" in t_lower) or key == "Activity":
        if points:
            cats = [to_clean_category_code(p) for p in points if p]
            register_canonical_field("business_activity", "array", "Qualifying business activity sectors")
            return [EligibilityRule(field="business_activity", operator="in_any", value=cats)]

    # G. Bank Defaulter check
    if key in ("Default", "isBankDefaulter") or "default to a bank" in t_lower or "defaulter to any bank" in t_lower:
        register_canonical_field("is_bank_defaulter", "boolean", "Whether applicant is currently under default to any bank or financial institution")
        return [EligibilityRule(field="is_bank_defaulter", operator="equals", value=False)]

    # 23. Generic numeric threshold checks (e.g. annual_income <= 1800000, requested_loan_amount < 1000000)
    thresh = parse_numeric_threshold(title, eligibility_text=eligibility_text)
    if thresh:
        f_name, op, val = thresh
        return [EligibilityRule(field=f_name, operator=op, value=val)]

    # Unmapped fallback
    return [EligibilityRule(
        field="unmapped",
        operator=None,
        value=None,
        raw_question=title or key,
    )]


# ── Deduplication helper ──────────────────────────────────────────────────────
def _merge_duplicate_category_lists(rules: List[EligibilityRule]) -> Tuple[List[EligibilityRule], int]:
    """
    Detect category lists (operator='in_any') with >50% overlap/similarity
    and merge them into a single field (e.g. business_activity in BE-001).
    Returns (merged_rules, merged_count).
    """
    if len(rules) < 2:
        return rules, 0

    merged_rules = []
    skip_indices = set()
    merged_count = 0

    for i in range(len(rules)):
        if i in skip_indices:
            continue
        r1 = rules[i]
        if r1.operator != "in_any" or not isinstance(r1.value, list):
            merged_rules.append(r1)
            continue

        merged_rule = r1
        for j in range(i + 1, len(rules)):
            if j in skip_indices:
                continue
            r2 = rules[j]
            if r2.operator != "in_any" or not isinstance(r2.value, list):
                continue

            set1 = set(r1.value)
            set2 = set(r2.value)
            inter = len(set1 & set2)
            min_len = min(len(set1), len(set2))
            overlap = (inter / min_len) if min_len > 0 else 0.0

            if overlap > 0.5:
                skip_indices.add(j)
                merged_count += 1
                target_field = "business_activity" if "business_activity" in (r1.field, r2.field) else r1.field
                combined_val = list(dict.fromkeys(r1.value + r2.value))
                merged_rule = EligibilityRule(
                    field=target_field,
                    operator="in_any",
                    value=combined_val,
                    note=r1.note or r2.note,
                    raw_question=" / ".join(filter(None, [r1.raw_question, r2.raw_question])) or None
                )
                log.info("Merged duplicate category rules '%s' and '%s' into '%s' (overlap: %.1f%%)",
                         r1.field, r2.field, target_field, overlap * 100)

        merged_rules.append(merged_rule)

    return merged_rules, merged_count


def _deduplicate_rules(rules: List[EligibilityRule]) -> Tuple[List[EligibilityRule], int]:
    """Deduplicate rules preserving first occurrence and distinct fields, and merge overlapping category lists."""
    seen = set()
    deduped = []
    for r in rules:
        if getattr(r, "branch_field", None):
            deduped.append(r)
        elif r.field == "unmapped":
            sig = ("unmapped", r.raw_question)
            if sig not in seen:
                seen.add(sig)
                deduped.append(r)
        else:
            sig = (r.field, r.operator, json.dumps(r.value, sort_keys=True) if r.value is not None else None)
            if sig not in seen:
                seen.add(sig)
                deduped.append(r)
    merged, count = _merge_duplicate_category_lists(deduped)
    return merged, count


# ── Text-based supplementary criteria ─────────────────────────────────────────
def _extract_supplementary_from_text(
    eligibility_text: str,
    scheme_id: str,
    existing_rules: List[EligibilityRule],
) -> List[EligibilityRule]:
    """
    Check eligibility text for criteria mentioned in scheme text but omitted from
    myScheme questions (e.g. succeeding primary breadwinner in NFBS).
    """
    added: List[EligibilityRule] = []
    text_lower = eligibility_text.lower()
    existing_fields = {r.field for r in existing_rules}

    # Succeeding primary breadwinner (NFBS)
    if "succeeding primary breadwinner" in text_lower or "succeeding breadwinner" in text_lower:
        if "applicant_relation" not in existing_fields:
            added.append(EligibilityRule(
                field="applicant_relation",
                operator="equals",
                value="succeeding_primary_breadwinner"
            ))

    # Age range extraction / refinement from text (e.g. "age group of 40-79 years" in SSP-004)
    m_age = re.search(
        rf"\b(?:age(?:\s+group)?\s*(?:of|is|between|:)?\s*)(\d+|{NUM_WORDS})\s*(?:-|to|and)\s*(\d+|{NUM_WORDS})\s*(?:years|yrs)?\b",
        eligibility_text,
        re.I
    )
    if m_age:
        n1 = parse_num(m_age.group(1))
        n2 = parse_num(m_age.group(2))
        if n1 is not None and n2 is not None and n1 < n2:
            is_deceased = any(w in m_age.group(0).lower() for w in ["deceased", "breadwinner"])
            if not is_deceased:
                refined = False
                for r in existing_rules:
                    if r.field == "age":
                        r.operator = "between"
                        r.value = [n1, n2]
                        refined = True
                        break
                if not refined and "age" not in existing_fields:
                    added.append(EligibilityRule(
                        field="age",
                        operator="between",
                        value=[n1, n2]
                    ))

    return added


# ── Record unmapped schemes ───────────────────────────────────────────────────
def record_manual_mapping_needed(scheme_id: str, scheme_name: str, unmapped_rules: List[EligibilityRule]) -> None:
    """Flag schemes containing unmapped rules in data/manual_mapping_needed.json."""
    records = []
    if MANUAL_MAPPING_PATH.exists():
        try:
            records = json.loads(MANUAL_MAPPING_PATH.read_text(encoding="utf-8"))
        except Exception:
            records = []

    records = [r for r in records if r.get("scheme_id") != scheme_id]
    if unmapped_rules:
        records.append({
            "scheme_id": scheme_id,
            "scheme_name": scheme_name,
            "unmapped_questions": [r.raw_question for r in unmapped_rules if r.raw_question],
        })
    MANUAL_MAPPING_PATH.parent.mkdir(parents=True, exist_ok=True)
    MANUAL_MAPPING_PATH.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")


# ── Prompt for LLM fallback ────────────────────────────────────────────────────
SYSTEM_PROMPT = """You are an expert on Indian government welfare schemes.
Your task is to convert eligibility criteria into a structured list of rules targeting the
canonical SchemeSaarthi profile schema.

CANONICAL FIELDS:
  age, gender, state, citizenship, annual_income, monthly_pension_amount,
  poverty_line_status, income_category, premium_tier, occupation, land_ownership,
  is_institutional_landholder, holds_constitutional_or_elected_post,
  education_level, social_category, marital_status, disability_status,
  is_govt_employee_or_pensioner, is_income_tax_payer, is_registered_professional,
  is_nri, family_deceased_breadwinner.occurred, family_deceased_breadwinner.age_at_death,
  applicant_relation, has_girl_child, girl_child_age, girl_child_account_count,
  has_existing_scheme_account, enrolled_schemes

COMPUTABLE OPERATORS:
  - equals: for boolean or exact value matches (e.g. state="Rajasthan", gender="female")
  - between: [min, max] (e.g. age between [25, 60], age_at_death between [18, 60])
  - in: [list] (e.g. income_category in ["NFSA_eligible", ...])
  - not_in: [list]
  - contains: value (e.g. enrolled_schemes contains "Swasthyasathi")
  - <, >, <=, >=: value (e.g. girl_child_age < 10, monthly_pension_amount < 10000)

If a rule cannot be mapped cleanly into this schema, output:
  {"field": "unmapped", "operator": null, "value": null, "raw_question": "<original text>"}

Return ONLY a valid JSON array of rule objects. No markdown fences, no prose.
"""


def _build_user_prompt(eligibility_text: str, rules_schema: Optional[Dict]) -> str:
    parts = [f"ELIGIBILITY TEXT:\n{eligibility_text[:6000]}"]
    if rules_schema and rules_schema.get("properties"):
        schema_summary = []
        for key, prop in rules_schema.get("properties", {}).items():
            title = prop.get("title", key)
            schema_summary.append(f"  - {key}: {title}")
        parts.append("\nSTRUCTURED SCHEMA HINTS (from official rules.myscheme.gov.in):\n" +
                     "\n".join(schema_summary))
    parts.append("\nReturn ONLY a JSON array of eligibility rule objects.")
    return "\n".join(parts)


def _call_gemini(
    prompt_user: str,
    api_key: str,
    model: str = "gemini-1.5-flash-latest",
) -> Optional[str]:
    """Call Gemini via google-generativeai SDK. Returns raw text or None."""
    try:
        import google.generativeai as genai
    except ImportError:
        log.error("google-generativeai not installed. Run: pip install google-generativeai")
        return None

    genai.configure(api_key=api_key)
    generation_config = {
        "temperature": 0.1,
        "response_mime_type": "application/json",
    }
    try:
        model_obj = genai.GenerativeModel(
            model_name=model,
            system_instruction=SYSTEM_PROMPT,
            generation_config=generation_config,
        )
        response = model_obj.generate_content(prompt_user)
        return response.text
    except Exception as exc:
        log.warning("Gemini API error: %s", exc)
        return None


def _parse_llm_rules(raw_json: str) -> List[EligibilityRule]:
    raw_json = raw_json.strip()
    raw_json = re.sub(r"^```(?:json)?\s*", "", raw_json)
    raw_json = re.sub(r"\s*```$", "", raw_json)

    data = json.loads(raw_json)
    if not isinstance(data, list):
        data = [data]

    rules = []
    for item in data:
        if not isinstance(item, dict):
            continue
        field_name = str(item.get("field", ""))
        operator = item.get("operator")
        value = item.get("value")
        raw_question = item.get("raw_question")
        note = item.get("note")

        if field_name not in CANONICAL_FIELDS and field_name != "unmapped":
            field_name = "unmapped"
            operator = None
            value = None

        rules.append(EligibilityRule(
            field=field_name,
            operator=operator,
            value=value,
            note=note,
            raw_question=raw_question,
        ))
    return rules


def _detect_branching_selector(rules_schema: Dict) -> Optional[Dict[str, Any]]:
    """
    Detect if the schema has a routing selector driving oneOf dependencies with disjoint branches.
    """
    schema = rules_schema.get("schema", {}) if isinstance(rules_schema, dict) else {}
    deps = schema.get("dependencies", {})
    props = schema.get("properties", {})
    for prop_key, prop_def in props.items():
        if prop_key in deps and "oneOf" in deps[prop_key]:
            branches_def = deps[prop_key]["oneOf"]
            if len(branches_def) >= 2:
                branch_map = {}
                is_selector = True
                for b in branches_def:
                    b_props = b.get("properties", {})
                    if prop_key in b_props and "enum" in b_props[prop_key]:
                        enum_vals = [e.lower() for e in b_props[prop_key]["enum"]]
                        if enum_vals:
                            branch_map[enum_vals[0]] = b_props
                    else:
                        is_selector = False
                        break
                if is_selector and len(branch_map) >= 2:
                    return {
                        "selector_key": prop_key,
                        "selector_prop": prop_def,
                        "branches_def": branches_def,
                    }
    return None


def _get_reachable_questions_for_branch(start_props: Dict, deps: Dict) -> Dict[str, Dict]:
    """Walk all reachable properties and dependencies under a given branch."""
    q_map = {}
    queue = []
    for k, v in start_props.items():
        if isinstance(v, dict) and (v.get("title") or v.get("points")):
            q_map[k] = v
            queue.append(k)

    visited_deps = set()
    while queue:
        curr = queue.pop(0)
        if curr in deps and curr not in visited_deps:
            visited_deps.add(curr)
            for branch in deps[curr].get("oneOf", []):
                for child_k, child_v in branch.get("properties", {}).items():
                    if child_k != curr and isinstance(child_v, dict) and (child_v.get("title") or child_v.get("points")):
                        if child_k not in q_map:
                            q_map[child_k] = child_v
                            queue.append(child_k)
    return q_map


# ── Main Entry Point ───────────────────────────────────────────────────────────
def structure_eligibility(
    section_text,          # SectionText from extractor
    rules_schema: Optional[Dict],
    api_key: Optional[str] = None,
) -> EligibilityOutput:
    """
    Produce structured eligibility rules targeting the Canonical Profile Schema.
    Strategy:
    1. Detect if branching schema exists (e.g. area_of_residence rural/urban).
       - If branching: isolate branch-specific rules into branches dict, common rules at top level.
       - If non-branching: parse deep schema tree directly.
    2. Add supplementary rules from eligibility text (e.g. succeeding breadwinner).
    3. Deduplicate rules preserving first distinct occurrences and merge duplicate category lists (>50% overlap).
    4. If any free-text remains unmapped and an API key is available, call LLM.
    5. Flag unmapped rules in data/manual_mapping_needed.json.
    6. Always preserve full eligibility notes with complete question traceability.
    """
    output = EligibilityOutput(notes=section_text.eligibility)
    scheme_id = getattr(section_text, "scheme_id", "")
    scheme_name = getattr(section_text, "scheme_name", "")
    scheme_state = getattr(section_text, "state", None)

    # ── 1. Parse structured schema (deterministic deep extraction) ───────────
    if rules_schema:
        branch_info = _detect_branching_selector(rules_schema)
        if branch_info:
            selector_key = branch_info["selector_key"]
            selector_prop = branch_info["selector_prop"]
            selector_title = (selector_prop.get("title") or selector_key).strip()
            schema_deps = rules_schema.get("schema", {}).get("dependencies", {})

            # Determine branch_field from selector
            temp_selector_q = {
                "key": selector_key,
                "title": selector_title,
                "points": selector_prop.get("points", []),
                "enum": selector_prop.get("enum", []),
            }
            sel_rules = _map_question_to_rules(temp_selector_q, scheme_id, scheme_name, scheme_state)
            branch_field = None
            if sel_rules and sel_rules[0].field != "unmapped":
                branch_field = sel_rules[0].field
            else:
                # Dynamic derivation from selector title and branch enum values
                branch_vals = []
                for b_def in branch_info.get("branches_def", []):
                    bp = b_def.get("properties", {}).get(selector_key, {})
                    branch_vals.extend([str(e).lower() for e in bp.get("enum", [])])
                context_str = (selector_title.lower() + " " + " ".join(branch_vals)).strip()
                if any(w in context_str for w in ["residence", "rural", "urban", "domicile", "area of residence"]):
                    branch_field = "area_of_residence"
                elif any(w in context_str for w in ["enterprise", "enterprises", "unit", "units", "upgradation", "option to continue", "project"]):
                    branch_field = "application_type"
                elif any(w in context_str for w in ["category", "beneficiary", "applicant"]):
                    branch_field = "applicant_category"
                else:
                    branch_field = derive_field_from_context(selector_title) or "application_type"
            register_canonical_field(branch_field, "string", f"Branch selector field: {branch_field}")

            # Walk reachable questions for each branch enum
            branches_res = {}
            for branch_def in branch_info["branches_def"]:
                b_props = branch_def.get("properties", {})
                enum_val = b_props[selector_key]["enum"][0].lower()
                child_props = {k: v for k, v in b_props.items() if k != selector_key}
                branches_res[enum_val] = _get_reachable_questions_for_branch(child_props, schema_deps)

            # Separate common questions from branch-specific questions
            all_branch_sets = [set(qmap.keys()) for qmap in branches_res.values()]
            common_keys = set.intersection(*all_branch_sets) if all_branch_sets else set()

            branch_rules_map = {}
            for b_name, qmap in branches_res.items():
                b_rules = []
                for k, q_def in qmap.items():
                    if k not in common_keys:
                        q = {
                            "key": k,
                            "title": re.sub(r"\$%(.*?)%\$", r"\1", q_def.get("title", "")).strip(),
                            "points": q_def.get("points", []),
                            "enum": q_def.get("enum", []),
                        }
                        mapped = _map_question_to_rules(
                            q,
                            scheme_id=scheme_id,
                            scheme_name=scheme_name,
                            scheme_state=scheme_state,
                            eligibility_text=section_text.eligibility,
                        )
                        if mapped is None:
                            mapped = [EligibilityRule(field="unmapped", operator=None, value=None, raw_question=q["title"] or k)]
                        b_rules.extend(mapped)
                b_rules, _ = _deduplicate_rules(b_rules)
                branch_rules_map[b_name] = b_rules

            branch_rule = EligibilityRule(
                branch_field=branch_field,
                branches=branch_rules_map,
                raw_question=selector_title
            )
            output.rules.append(branch_rule)

            # Build common rules at top level
            common_rules = []
            for k in common_keys:
                for qmap in branches_res.values():
                    if k in qmap:
                        q_def = qmap[k]
                        q = {
                            "key": k,
                            "title": re.sub(r"\$%(.*?)%\$", r"\1", q_def.get("title", "")).strip(),
                            "points": q_def.get("points", []),
                            "enum": q_def.get("enum", []),
                        }
                        mapped = _map_question_to_rules(
                            q,
                            scheme_id=scheme_id,
                            scheme_name=scheme_name,
                            scheme_state=scheme_state,
                            eligibility_text=section_text.eligibility,
                        )
                        if mapped is None:
                            mapped = [EligibilityRule(field="unmapped", operator=None, value=None, raw_question=q["title"] or k)]
                        common_rules.extend(mapped)
                        break
            common_rules, _ = _deduplicate_rules(common_rules)
            output.rules.extend(common_rules)

            # Traceability in notes: gather all questions in sequence
            all_qs = _extract_all_questions_from_schema(rules_schema)
            q_lines = []
            for q in all_qs:
                q_text = (q.get("title") or q.get("key") or "").strip()
                if q_text:
                    q_lines.append(f"- {q_text}")
            header = "[Structured Eligibility Questions from rules.myscheme.gov.in]"
            if q_lines:
                if header in output.notes:
                    output.notes = output.notes.split(header)[0].strip()
                q_block = header + "\n" + "\n".join(q_lines)
                output.notes = (output.notes.strip() + "\n\n" + q_block).strip() if output.notes.strip() else q_block

        else:
            # Normal single-tree traversal
            questions = _extract_all_questions_from_schema(rules_schema)
            q_lines = []
            for q in questions:
                q_text = (q.get("title") or q.get("key") or "").strip()
                if q_text:
                    q_lines.append(f"- {q_text}")

                q_rules = _map_question_to_rules(
                    q,
                    scheme_id=scheme_id,
                    scheme_name=scheme_name,
                    scheme_state=scheme_state,
                    eligibility_text=section_text.eligibility,
                )
                if q_rules is None:
                    q_rules = [EligibilityRule(
                        field="unmapped",
                        operator=None,
                        value=None,
                        raw_question=q_text,
                    )]
                for r in q_rules:
                    if r.field == "unmapped" and not r.raw_question:
                        r.raw_question = q_text
                    output.rules.append(r)

            header = "[Structured Eligibility Questions from rules.myscheme.gov.in]"
            if q_lines:
                if header in output.notes:
                    output.notes = output.notes.split(header)[0].strip()
                q_block = header + "\n" + "\n".join(q_lines)
                output.notes = (output.notes.strip() + "\n\n" + q_block).strip() if output.notes.strip() else q_block

    # ── 2. Supplementary extraction from eligibility text ─────────────────────
    supp_rules = _extract_supplementary_from_text(
        section_text.eligibility,
        scheme_id=scheme_id,
        existing_rules=output.rules,
    )
    output.rules.extend(supp_rules)

    # ── 3. Deduplicate rules ──────────────────────────────────────────────────
    output.rules, merged_cnt = _deduplicate_rules(output.rules)
    output.merged_questions_count += merged_cnt

    # ── 4. LLM structuring fallback (if key present and text exists) ─────────
    if not api_key:
        api_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")

    if api_key and (not output.rules or any(r.field == "unmapped" for r in output.rules)):
        user_prompt = _build_user_prompt(section_text.eligibility, rules_schema)
        model = "gemini-1.5-flash-latest"
        raw_response = _call_gemini(user_prompt, api_key, model=model)
        if raw_response:
            try:
                llm_rules = _parse_llm_rules(raw_response)
                existing_fields = {r.field for r in output.rules if r.field != "unmapped"}
                for lr in llm_rules:
                    if lr.field not in existing_fields and lr.field in CANONICAL_FIELDS:
                        output.rules.append(lr)
                        existing_fields.add(lr.field)
                output.rules, _ = _deduplicate_rules(output.rules)
                output.llm_used = True
                output.llm_model = model
            except Exception as exc:
                output.parse_error = f"LLM parse error: {exc}"

    # ── 5. Track unmapped rules ───────────────────────────────────────────────
    unmapped = [r for r in output.rules if r.field == "unmapped"]
    if unmapped:
        record_manual_mapping_needed(scheme_id, scheme_name, unmapped)
        log.warning("[%s] %d unmapped eligibility rules flagged in manual_mapping_needed.json", scheme_id, len(unmapped))

    return output
