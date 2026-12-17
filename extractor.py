"""
extractor.py  —  SchemeSaarthi M1.2
Converts raw API JSON / HTML / PDF sources into a clean, section-keyed
dict of plain text strings ready for rule_structurer.py.

Public surface:
    extract_sections(fetch_result: FetchResult) -> SectionText
"""

import re
import json
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field

log = logging.getLogger("extractor")


# ── Data class ─────────────────────────────────────────────────────────────────
@dataclass
class SectionText:
    """Plain-text sections extracted from any source format."""
    scheme_id:   str = ""
    scheme_name: str = ""
    description: str = ""
    eligibility:  str = ""
    benefits:     str = ""
    documents:    str = ""
    application:  str = ""
    references:  List[str] = field(default_factory=list)
    # Extra metadata extracted from API
    level:       str = ""
    state:       Optional[str] = None
    category:    str = ""
    tags:        List[str] = field(default_factory=list)
    open_date:   str = ""
    ministry:    str = ""


# ── Rich-text AST → plain text ────────────────────────────────────────────────
def _ast_to_text(node: Any, depth: int = 0) -> str:
    """
    Recursively convert the myscheme rich-text AST (Slate.js format)
    into readable plain text. Handles paragraph, heading_*, list_item,
    ol_list, ul_list, link, block_quote, table, code_block nodes.
    """
    if node is None:
        return ""

    if isinstance(node, str):
        return node

    if isinstance(node, list):
        return "\n".join(_ast_to_text(n, depth) for n in node).strip()

    if isinstance(node, dict):
        t       = node.get("type", "")
        text    = node.get("text", "")
        children: Any = node.get("children", [])

        # Leaf text node
        if text and not children:
            return text

        child_texts = [_ast_to_text(c, depth) for c in children]
        inner = " ".join(ct for ct in child_texts if ct).strip()

        if t in ("paragraph", ""):
            return inner
        if t.startswith("heading_"):
            level = re.search(r"\d", t)
            prefix = "#" * (int(level.group()) if level else 2)
            return f"\n{prefix} {inner}"
        if t == "block_quote":
            return f"\n> {inner}"
        if t in ("ol_list", "ul_list"):
            bullet = "1." if t == "ol_list" else "-"
            lines = []
            counter = 1
            for item in children:
                item_text = _ast_to_text(item, depth + 1).strip()
                if item_text:
                    if t == "ol_list":
                        lines.append(f"{counter}. {item_text}")
                        counter += 1
                    else:
                        lines.append(f"- {item_text}")
            return "\n" + "\n".join(lines)
        if t == "list_item":
            return inner
        if t == "link":
            url = node.get("link") or node.get("url", "")
            return f"{inner} ({url})" if url else inner
        if t == "table":
            rows = [_ast_to_text(c, depth).strip() for c in children if isinstance(c, dict) and c.get("type") == "table_row"]
            return "\n\n" + "\n".join(r for r in rows if r) + "\n\n"
        if t == "table_row":
            cells = [_ast_to_text(c, depth).strip() for c in children]
            return " | ".join(c for c in cells if c)
        if t in ("table_cell", "table_header"):
            return " ".join(_ast_to_text(c, depth) for c in children).strip()
        if t == "code_block":
            return f"\n```\n{inner}\n```"
        # Default: just return inner text
        return inner

    return ""


def _clean(text: str) -> str:
    """Normalize whitespace and unescape HTML entities."""
    text = re.sub(r"&amp;", "&", text)
    text = re.sub(r"&lt;", "<", text)
    text = re.sub(r"&gt;", ">", text)
    text = re.sub(r"&quot;", '"', text)
    text = re.sub(r"&#39;|&39;", "'", text)
    text = re.sub(r"<br\s*/?>", "\n", text)
    text = re.sub(r"<[^>]+>", " ", text)   # strip any stray HTML tags
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


# ── Markdown unwrapper (for _md fields) ───────────────────────────────────────
def _md_to_text(md: str) -> str:
    """Light cleanup of markdown to remove formatting marks."""
    if not md:
        return ""
    md = re.sub(r"\*{1,3}(.*?)\*{1,3}", r"\1", md)
    md = re.sub(r"_{1,3}(.*?)_{1,3}", r"\1", md)
    md = re.sub(r"#+\s*", "", md)
    md = re.sub(r"~~(.*?)~~", r"\1", md)
    md = re.sub(r"`{1,3}(.*?)`{1,3}", r"\1", md)
    md = _clean(md)
    return md


# ── Extract from API payload ───────────────────────────────────────────────────
def _extract_from_api(
    scheme_id:    str,
    api_data:     Dict,
    docs_data:    Optional[Dict],
    appchan_data: Optional[List],
    rules_data:   Optional[Dict],
    tier_row:     Dict,
) -> SectionText:
    """Build SectionText from the JSON returned by api.myscheme.gov.in."""
    en = api_data.get("en", {})
    basic   = en.get("basicDetails", {})
    content = en.get("schemeContent", {})
    elig    = en.get("eligibilityCriteria", {})
    app_sec = en.get("applicationProcess", {})

    result = SectionText(
        scheme_id=scheme_id,
        scheme_name=basic.get("schemeName", "") or tier_row.get("scheme_name", ""),
        level=basic.get("level", {}).get("label", "") or tier_row.get("level", ""),
        state=tier_row.get("state") if str(tier_row.get("state", "")).lower() not in ("nan", "none", "") else None,
        category=tier_row.get("category", ""),
        tags=[t for t in basic.get("tags", []) if isinstance(t, str)],
        open_date=basic.get("schemeOpenDate", ""),
        ministry=basic.get("nodalMinistryName", {}).get("label", "") if isinstance(basic.get("nodalMinistryName"), dict) else "",
    )

    # ── Description ──────────────────────────────────────────────────────────
    desc_parts = []
    brief = content.get("briefDescription") or content.get("schemeContent", "")
    if brief:
        desc_parts.append(_clean(brief))
    detailed_md = content.get("detailedDescription_md", "")
    if detailed_md:
        desc_parts.append(_md_to_text(detailed_md))
    elif content.get("detailedDescription"):
        desc_parts.append(_ast_to_text(content["detailedDescription"]))
    result.description = "\n\n".join(filter(None, desc_parts))

    # ── Eligibility ───────────────────────────────────────────────────────────
    elig_parts = []
    elig_md = elig.get("eligibilityDescription_md", "")
    if elig_md:
        elig_parts.append(_md_to_text(elig_md))
    elif elig.get("eligibilityDescription"):
        elig_parts.append(_ast_to_text(elig["eligibilityDescription"]))
    result.eligibility = "\n\n".join(filter(None, elig_parts))

    # ── Benefits ─────────────────────────────────────────────────────────────
    ben_parts = []
    ben_ast = content.get("benefits")
    def _has_table_node(node):
        if isinstance(node, dict):
            if node.get("type") == "table":
                return True
            return any(_has_table_node(c) for c in node.get("children", []))
        if isinstance(node, list):
            return any(_has_table_node(c) for c in node)
        return False

    if ben_ast and _has_table_node(ben_ast):
        ben_parts.append(_clean(_ast_to_text(ben_ast)))
    elif content.get("benefits_md"):
        ben_parts.append(_md_to_text(content["benefits_md"]))
    elif ben_ast:
        ben_parts.append(_ast_to_text(ben_ast))
    result.benefits = "\n\n".join(filter(None, ben_parts))

    # ── Documents ─────────────────────────────────────────────────────────────
    doc_parts = []
    if docs_data:
        en_docs_data = docs_data.get("en", docs_data) if isinstance(docs_data, dict) else docs_data
        if isinstance(en_docs_data, dict):
            # Check documentsRequired_md or documents_md
            for d_key in ("documentsRequired_md", "documents_md"):
                if en_docs_data.get(d_key):
                    doc_parts.append(_md_to_text(en_docs_data[d_key]))
            # Also check list if present
            for req in en_docs_data.get("documents_required", []):
                if isinstance(req, dict):
                    t = _ast_to_text(req)
                    if t:
                        doc_parts.append(t)
        elif isinstance(en_docs_data, list):
            for d in en_docs_data:
                if isinstance(d, dict):
                    name = d.get("documentName", d.get("name", ""))
                    if name:
                        doc_parts.append(f"- {name}")
                elif isinstance(d, str):
                    doc_parts.append(f"- {d}")
    # Also check schemeContent for documents_md
    docs_md = content.get("documents_md", "") or content.get("documentsRequired_md", "")
    if docs_md:
        doc_parts.append(_md_to_text(docs_md))
    result.documents = "\n".join(filter(None, doc_parts))

    # ── Application ───────────────────────────────────────────────────────────
    app_parts = []
    # Application process section
    if isinstance(app_sec, dict):
        for k, v in app_sec.items():
            if k.endswith("_md"):
                app_parts.append(_md_to_text(v or ""))
            elif isinstance(v, (list, dict)):
                app_parts.append(_ast_to_text(v))
    elif isinstance(app_sec, list):
        app_parts.append(_ast_to_text(app_sec))
    # Application channel links
    if appchan_data:
        chan_lines = []
        for chan in appchan_data:
            if isinstance(chan, dict):
                name = chan.get("applicationName", {})
                if isinstance(name, dict):
                    name = name.get("t") or name.get("en", "")
                url  = chan.get("applicationUrl", "")
                if name or url:
                    chan_lines.append(f"- {name}: {url}")
        if chan_lines:
            app_parts.append("\n".join(chan_lines))
    result.application = "\n\n".join(filter(None, app_parts))

    # ── References / source URLs ──────────────────────────────────────────────
    refs = content.get("references", [])
    if isinstance(refs, list):
        for ref in refs:
            if isinstance(ref, dict) and ref.get("url"):
                result.references.append(ref["url"].strip())

    return result


# ── PDF extraction via PyMuPDF ─────────────────────────────────────────────────
def _extract_from_pdf(scheme_id: str, pdf_path: Path, tier_row: Dict) -> SectionText:
    """Extract text from a PDF and split into sections by heading keywords."""
    try:
        import fitz  # PyMuPDF
    except ImportError:
        log.error("PyMuPDF not installed — cannot extract PDF")
        return SectionText(scheme_id=scheme_id, scheme_name=tier_row.get("scheme_name", ""))

    doc = fitz.open(str(pdf_path))
    full_text = ""
    for page in doc:
        full_text += page.get_text() + "\n"

    sections: Dict[str, List[str]] = {
        "description": [], "eligibility": [], "benefits": [], "documents": [], "application": []
    }
    current = "description"
    HEADINGS = {
        re.compile(r"\beligib", re.I): "eligibility",
        re.compile(r"\bbenefit", re.I): "benefits",
        re.compile(r"\bdocument", re.I): "documents",
        re.compile(r"\bapplication\s*process", re.I): "application",
        re.compile(r"\bhow\s*to\s*apply", re.I): "application",
        re.compile(r"\bobjectiv", re.I): "description",
        re.compile(r"\bintroduction", re.I): "description",
        re.compile(r"\boverview", re.I): "description",
    }

    for line in full_text.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        switched = False
        for pattern, section in HEADINGS.items():
            if len(stripped) < 120 and pattern.search(stripped):
                current = section
                switched = True
                break
        if not switched:
            sections[current].append(stripped)

    result = SectionText(
        scheme_id=scheme_id,
        scheme_name=tier_row.get("scheme_name", ""),
        level=tier_row.get("level", ""),
        state=tier_row.get("state") if str(tier_row.get("state", "")).lower() not in ("nan", "none", "") else None,
        category=tier_row.get("category", ""),
    )
    result.description = " ".join(sections["description"])[:4000]
    result.eligibility  = " ".join(sections["eligibility"])[:4000]
    result.benefits     = " ".join(sections["benefits"])[:4000]
    result.documents    = " ".join(sections["documents"])[:4000]
    result.application  = " ".join(sections["application"])[:4000]
    return result


# ── HTML fallback extraction ───────────────────────────────────────────────────
def _extract_from_html(scheme_id: str, html: str, tier_row: Dict) -> SectionText:
    """Extract sections from an HTML page using BeautifulSoup."""
    try:
        from bs4 import BeautifulSoup
    except ImportError:
        log.error("beautifulsoup4 not installed")
        return SectionText(scheme_id=scheme_id, scheme_name=tier_row.get("scheme_name", ""))

    soup = BeautifulSoup(html, "html.parser")
    # Remove nav/footer/script/style noise
    for tag in soup(["script", "style", "nav", "footer", "header"]):
        tag.decompose()

    SECTION_PATTERNS = {
        "eligibility":  re.compile(r"eligib", re.I),
        "benefits":     re.compile(r"benefit", re.I),
        "documents":    re.compile(r"document", re.I),
        "application":  re.compile(r"application|how.?to.?apply", re.I),
        "description":  re.compile(r"about|overview|introduc|detail|object", re.I),
    }

    sections: Dict[str, str] = {k: "" for k in SECTION_PATTERNS}
    body_text = soup.get_text(separator="\n")

    # Try to find headings that match section names
    for heading in soup.find_all(["h1", "h2", "h3", "h4"]):
        heading_text = heading.get_text(strip=True)
        matched_section = None
        for section, pattern in SECTION_PATTERNS.items():
            if pattern.search(heading_text):
                matched_section = section
                break
        if matched_section is None:
            continue
        # Collect sibling text until next heading
        content_parts = []
        for sibling in heading.find_next_siblings():
            if sibling.name in ["h1", "h2", "h3", "h4"]:
                break
            content_parts.append(sibling.get_text(separator=" ", strip=True))
        sections[matched_section] = _clean(" ".join(content_parts))

    # Fall back to full body if no sections found
    if not any(sections.values()):
        sections["description"] = _clean(body_text)[:4000]

    result = SectionText(
        scheme_id=scheme_id,
        scheme_name=tier_row.get("scheme_name", ""),
        level=tier_row.get("level", ""),
        state=tier_row.get("state") if str(tier_row.get("state", "")).lower() not in ("nan", "none", "") else None,
        category=tier_row.get("category", ""),
    )
    for k, v in sections.items():
        setattr(result, k, v)
    return result


# ── Main entry point ───────────────────────────────────────────────────────────
def extract_sections(fetch_result, tier_row: dict) -> SectionText:
    """
    Given a FetchResult from scraper.py, extract clean section text.
    Falls through: API → raw HTML in data/raw → PDF in data/raw.
    """
    sid = fetch_result.scheme_id

    # Primary: structured API data OR rules schema data
    if fetch_result.api_data or fetch_result.rules_data:
        return _extract_from_api(
            sid,
            fetch_result.api_data or {},
            fetch_result.docs_data,
            fetch_result.appchan_data,
            fetch_result.rules_data,
            tier_row,
        )

    # Fallback: cached HTML file
    html_path = Path("data/raw") / f"{sid}.html"
    if html_path.exists():
        log.info("[%s] falling back to cached HTML", sid)
        return _extract_from_html(sid, html_path.read_text(encoding="utf-8", errors="ignore"), tier_row)

    # Fallback: cached PDF file
    pdf_path = Path("data/raw") / f"{sid}.pdf"
    if pdf_path.exists():
        log.info("[%s] falling back to cached PDF", sid)
        return _extract_from_pdf(sid, pdf_path, tier_row)

    log.warning("[%s] nothing to extract — FetchResult is empty", sid)
    return SectionText(scheme_id=sid, scheme_name=tier_row.get("scheme_name", ""))


# ═══════════════════════════════════════════════════════════════════════════════
# MODULE 4: UNIVERSAL MULTILINGUAL PROFILE & INTENT EXTRACTOR

from pydantic import BaseModel, Field


class ProfileExtractionResult(BaseModel):
    """Structured citizen profile and intent extraction result."""
    detected_language: str
    raw_input: str
    extracted_profile: Dict[str, Any] = Field(default_factory=dict)
    normalized_profile: Dict[str, Any] = Field(default_factory=dict)
    mandatory_fields_present: bool = True
    missing_mandatory_fields: List[str] = Field(default_factory=list)
    missing_fields: List[str] = Field(default_factory=list)
    next_prompt: Optional[str] = None
    follow_up_questions: List[str] = Field(default_factory=list)
    intent: str = "scheme_eligibility_check"  # e.g., scheme_eligibility_check, query_benefits, general_inquiry
    notes: List[str] = Field(default_factory=list)


# ── Canonical Indian States & UTs Normalization ────────────────────────────────
STATE_ALIASES: Dict[str, str] = {
    # Uttar Pradesh & cities
    "uttar pradesh": "Uttar Pradesh", "up": "Uttar Pradesh", "उत्तर प्रदेश": "Uttar Pradesh", "यूपी": "Uttar Pradesh",
    "lucknow": "Uttar Pradesh", "kanpur": "Uttar Pradesh", "varanasi": "Uttar Pradesh", "banaras": "Uttar Pradesh",
    "noida": "Uttar Pradesh", "ghaziabad": "Uttar Pradesh", "prayagraj": "Uttar Pradesh", "allahabad": "Uttar Pradesh",
    "agra": "Uttar Pradesh", "meerut": "Uttar Pradesh", "gorakhpur": "Uttar Pradesh", "ayodhya": "Uttar Pradesh",
    "bareilly": "Uttar Pradesh", "aligarh": "Uttar Pradesh", "moradabad": "Uttar Pradesh",

    # Bihar & cities
    "bihar": "Bihar", "बिहार": "Bihar", "bihari": "Bihar",
    "patna": "Bihar", "gaya": "Bihar", "muzaffarpur": "Bihar", "bhagalpur": "Bihar", "darbhanga": "Bihar",

    # Maharashtra & cities
    "maharashtra": "Maharashtra", "महाराष्ट्र": "Maharashtra", "maha": "Maharashtra",
    "mumbai": "Maharashtra", "bombay": "Maharashtra", "pune": "Maharashtra", "nagpur": "Maharashtra",
    "nashik": "Maharashtra", "aurangabad": "Maharashtra", "thane": "Maharashtra", "solapur": "Maharashtra",

    # Tamil Nadu & cities
    "tamil nadu": "Tamil Nadu", "tn": "Tamil Nadu", "தமிழ்நாடு": "Tamil Nadu", "தமிழ்நாட்டைச்": "Tamil Nadu", "tamilnadu": "Tamil Nadu",
    "chennai": "Tamil Nadu", "madras": "Tamil Nadu", "coimbatore": "Tamil Nadu", "madurai": "Tamil Nadu",
    "trichy": "Tamil Nadu", "tiruchirappalli": "Tamil Nadu", "salem": "Tamil Nadu", "tirunelveli": "Tamil Nadu",

    # West Bengal & cities
    "west bengal": "West Bengal", "wb": "West Bengal", "पश्चिम बंगाल": "West Bengal", "পশ্চিমবঙ্গ": "West Bengal", "bengal": "West Bengal",
    "kolkata": "West Bengal", "calcutta": "West Bengal", "howrah": "West Bengal", "siliguri": "West Bengal",
    "durgapur": "West Bengal", "asansol": "West Bengal",

    # Rajasthan & cities
    "rajasthan": "Rajasthan", "राजस्थान": "Rajasthan", "raj": "Rajasthan",
    "jaipur": "Rajasthan", "jodhpur": "Rajasthan", "udaipur": "Rajasthan", "kota": "Rajasthan", "bikaner": "Rajasthan",

    # Madhya Pradesh & cities
    "madhya pradesh": "Madhya Pradesh", "mp": "Madhya Pradesh", "मध्य प्रदेश": "Madhya Pradesh", "एमपी": "Madhya Pradesh",
    "bhopal": "Madhya Pradesh", "indore": "Madhya Pradesh", "gwalior": "Madhya Pradesh", "jabalpur": "Madhya Pradesh", "ujjain": "Madhya Pradesh",

    # Karnataka & cities
    "karnataka": "Karnataka", "कर्नाटक": "Karnataka", "కర్ణాటక": "Karnataka", "ಕರ್ನಾಟಕ": "Karnataka",
    "bengaluru": "Karnataka", "bangalore": "Karnataka", "mysuru": "Karnataka", "mysore": "Karnataka",
    "hubballi": "Karnataka", "hubli": "Karnataka", "mangalore": "Karnataka", "mangaluru": "Karnataka",

    # Kerala & cities
    "kerala": "Kerala", "केरल": "Kerala", "കേരളം": "Kerala",
    "thiruvananthapuram": "Kerala", "trivandrum": "Kerala", "kochi": "Kerala", "cochin": "Kerala", "kozhikode": "Kerala",

    # Gujarat & cities
    "gujarat": "Gujarat", "गुजरात": "Gujarat", "ગુજરાત": "Gujarat",
    "ahmedabad": "Gujarat", "surat": "Gujarat", "vadodara": "Gujarat", "baroda": "Gujarat", "rajkot": "Gujarat",

    # Andhra Pradesh & cities
    "andhra pradesh": "Andhra Pradesh", "ap": "Andhra Pradesh", "आंध्र प्रदेश": "Andhra Pradesh", "ఆంధ్రప్రదేశ్": "Andhra Pradesh",
    "vijayawada": "Andhra Pradesh", "visakhapatnam": "Andhra Pradesh", "vizag": "Andhra Pradesh",
    "guntur": "Andhra Pradesh", "tirupati": "Andhra Pradesh", "amaravati": "Andhra Pradesh",

    # Telangana & cities
    "telangana": "Telangana", "तेलंगाना": "Telangana", "తెలంగాణ": "Telangana",
    "hyderabad": "Telangana", "secunderabad": "Telangana", "warangal": "Telangana",

    # Punjab & cities
    "punjab": "Punjab", "पंजाब": "Punjab", "ਪੰਜਾਬ": "Punjab",
    "ludhiana": "Punjab", "amritsar": "Punjab", "jalandhar": "Punjab", "patiala": "Punjab", "mohali": "Punjab",

    # Haryana & cities
    "haryana": "Haryana", "हरियाणा": "Haryana",
    "gurgaon": "Haryana", "gurugram": "Haryana", "faridabad": "Haryana", "panipat": "Haryana", "ambala": "Haryana",

    # Odisha & cities
    "odisha": "Odisha", "orissa": "Odisha", "ओडिशा": "Odisha", "ଓଡ଼ିଶା": "Odisha",
    "bhubaneswar": "Odisha", "cuttack": "Odisha", "puri": "Odisha", "rourkela": "Odisha",

    # Delhi & NCR
    "delhi": "Delhi", "दिल्ली": "Delhi", "nct": "Delhi", "new delhi": "Delhi", "delhi ncr": "Delhi",

    # Jharkhand & cities
    "jharkhand": "Jharkhand", "झारखंड": "Jharkhand",
    "ranchi": "Jharkhand", "jamshedpur": "Jharkhand", "dhanbad": "Jharkhand", "bokaro": "Jharkhand",

    # Assam & cities
    "assam": "Assam", "असम": "Assam", "অসম": "Assam",
    "guwahati": "Assam", "silchar": "Assam", "dibrugarh": "Assam"
}

# ── Occupation Mapping ────────────────────────────────────────────────────────
OCCUPATION_ALIASES: Dict[str, str] = {
    # Farmer
    "farmer": "farmer", "kisan": "farmer", "kisaan": "farmer", "किसान": "farmer",
    "krishak": "farmer", "কৃষক": "farmer", "விவசாயி": "farmer", "రైతు": "farmer",
    "kheti": "farmer", "kheti badi": "farmer", "krishi": "farmer", "chasi": "farmer",
    "sheti": "farmer", "vyavasayam": "farmer", "vivasaayi": "farmer", "kashtkar": "farmer",
    "agriculture": "farmer", "farming": "farmer", "खेती": "farmer", "कृषि": "farmer",
    "চাষী": "farmer", "ರೈತ": "farmer", "കർഷകൻ": "farmer",

    # Student
    "student": "student", "vidyarthi": "student", "chhatra": "student", "छात्र": "student",
    "chhatri": "student", "छात्रा": "student", "மாணவர்": "student", "மாணவி": "student",
    "విద్యార్థి": "student", "পড়ুয়া": "student", "ছাত্র": "student",
    "padhai": "student", "college": "student", "school": "student",
    "studying": "student", "study": "student", "विद्यार्थी": "student", "శిక్షణ": "student",

    # Artisan / Craft
    "artisan": "artisan", "karigar": "artisan", "कारीगर": "artisan", "bunkar": "artisan",
    "weaver": "artisan", "potter": "artisan", "kumhar": "artisan", "lohar": "artisan",
    "badhai": "artisan", "carpenter": "artisan", "blacksmith": "artisan", "darji": "artisan",
    "tailor": "artisan", "silai": "artisan", "sewing": "artisan", "handicraft": "artisan",
    "craftsman": "artisan", "हस्तशिल्प": "artisan", "बुनकर": "artisan", "దర్జీ": "artisan", "கைவினைஞர்": "artisan",

    # Laborer / Daily wager
    "laborer": "laborer", "labourer": "laborer", "mazdoor": "laborer", "मजदूर": "laborer",
    "கூலி": "laborer", "కూలీ": "laborer", "mazduri": "laborer", "majuri": "laborer",
    "dihadi": "laborer", "coolie": "laborer", "cooli": "laborer", "hamali": "laborer",
    "daily wage": "laborer", "daily wager": "laborer", "dinam kooli": "laborer", "worker": "laborer",
    "শ্রমিক": "laborer", "கூலிப்பணி": "laborer",

    # Street vendor / Small shopkeeper
    "vendor": "vendor", "street vendor": "vendor", "hawker": "vendor", "thela": "vendor",
    "rehri": "vendor", "dukan": "vendor", "dukaandar": "vendor", "shopkeeper": "vendor",
    "kirana": "vendor", "vyapari": "vendor", "small business": "vendor",
    "दुकानदार": "vendor", "फेरीवाला": "vendor", "व्यापारी": "vendor", "வியாபாரி": "vendor",

    # Driver
    "driver": "driver", "auto driver": "driver", "taxi driver": "driver", "rickshaw": "driver",
    "chalak": "driver", "चालक": "driver", "டிரைவர்": "driver",

    # Homemaker
    "homemaker": "homemaker", "housewife": "homemaker", "grihani": "homemaker", "gharelu": "homemaker",
    "गृहणी": "homemaker", "வீட்டுத் தலைவி": "homemaker",

    # Unemployed
    "unemployed": "unemployed", "berojgar": "unemployed", "berozgar": "unemployed",
    "बेरोजगार": "unemployed", "வேலையில்லாத": "unemployed", "jobless": "unemployed",
    "no job": "unemployed", "naukri nahi": "unemployed", "kam nahi": "unemployed"
}

# ── Gender Mapping ────────────────────────────────────────────────────────────
GENDER_ALIASES: Dict[str, str] = {
    "female": "female", "woman": "female", "girl": "female", "mahila": "female", "aurat": "female",
    "ladki": "female", "महिला": "female", "औरत": "female", "लड़की": "female", "பெண்": "female",
    "பெண்கள்": "female", "మహిళ": "female", "মহিলা": "female", "स्त्री": "female",
    "male": "male", "man": "male", "boy": "male", "purush": "male", "ladka": "male",
    "पुरुष": "male", "लड़का": "male", "ஆண்": "male", "ஆண்கள்": "male", "పురుషుడు": "male",
    "পুরুষ": "male",
    "transgender": "transgender", "kinnar": "transgender", "किन्नर": "transgender",
    "तृतीयपंथी": "transgender", "திருநங்கை": "transgender"
}

# ── Category Mapping ──────────────────────────────────────────────────────────
CATEGORY_ALIASES: Dict[str, str] = {
    "sc": "SC", "dalit": "SC", "scheduled caste": "SC", "अनुसूचित जाति": "SC",
    "st": "ST", "adivasi": "ST", "scheduled tribe": "ST", "अनुसूचित जनजाति": "ST",
    "obc": "OBC", "other backward class": "OBC", "अन्य पिछड़ा वर्ग": "OBC", "पिछड़ा": "OBC",
    "general": "General", "gen": "General", "सामान्य": "General", "open": "General",
    "minority": "Minority", "muslim": "Minority", "christian": "Minority", "sikh": "Minority", "अल्पसंख्यक": "Minority"
}

# ── Follow-Up Question Templates by Language ──────────────────────────────────
FOLLOW_UP_TEMPLATES = {
    "Hindi": {
        "age": "कृपया अपनी सही उम्र (साल में) बताएं।",
        "state": "आप भारत के किस राज्य या केंद्र शासित प्रदेश के निवासी हैं?",
        "annual_income": "आपकी या आपके परिवार की वार्षिक आय (रुपये में) कितनी है? (यदि कोई आय नहीं है तो 0 लिखें)",
        "occupation": "आप क्या काम करते हैं या पढ़ाई करते हैं? (जैसे: छात्र, किसान, दैनिक मजदूर, कारीगर या गृहणी)",
        "gender": "कृपया अपना लिंग (पुरुष / महिला / अन्य) बताएं।",
        "category": "आपकी सामाजिक श्रेणी क्या है (General / OBC / SC / ST / Minority)?"
    },
    "Tamil": {
        "age": "தயவுசெய்து உங்கள் சரியான வயதை குறிப்பிடவும்.",
        "state": "நீங்கள் எந்த மாநிலத்தை சேர்ந்தவர்?",
        "annual_income": "உங்கள் குடும்பத்தின் ஆண்டு வருமானம் எவ்வளவு? (வருமானம் இல்லை என்றால் 0 எனக் குறிப்பிடவும்)",
        "occupation": "நீங்கள் என்ன வேலை அல்லது படிப்பு செய்கிறீர்கள்? (எடுத்துக்காட்டாக: மாணவர், விவசாயி, தினசரி தொழிலாளி, கைவினைஞர் அல்லது இல்லத்தரசி)",
        "gender": "உங்கள் பாலினத்தை குறிப்பிடவும் (ஆண் / பெண் / பிற).",
        "category": "உங்கள் சமூக பிரிவு என்ன (General / OBC / SC / ST / Minority)?"
    },
    "Bengali": {
        "age": "অনুগ্রহ করে আপনার বয়স উল্লেখ করুন।",
        "state": "আপনি কোন রাজ্যের বাসিন্দা?",
        "annual_income": "আপনার পরিবারের বার্ষিক আয় কত টাকা? (কোনো আয় না থাকলে ০ লিখুন)",
        "occupation": "আপনি কি কাজ বা পড়াশোনা করেন? (যেমন: ছাত্র, কৃষক, দিনমজুর, কারিগর বা গৃহিণী)",
        "gender": "আপনার লিঙ্গ উল্লেখ করুন (পুরুষ / মহিলা / অন্যান্য)।",
        "category": "আপনার সামাজিক বিভাগ কি (General / OBC / SC / ST / Minority)?"
    },
    "Telugu": {
        "age": "దయచేసి మీ వయస్సును పేర్కొనండి.",
        "state": "మీరు ఏ రాష్ట్రానికి చెందినవారు?",
        "annual_income": "మీ కుటుంబ వార్షిక ఆదాయం ఎంత? (ఆదాయం లేకపోతే 0 అని నమోదు చేయండి)",
        "occupation": "మీరు ఏ పని లేదా చదువు చేస్తున్నారు? (ఉదాహరణకు: విద్యార్థి, రైతు, దినసరి కూలీ, చేతివృత్తి పనివారు లేదా గృహిణి)",
        "gender": "దయచేసి మీ లింగాన్ని తెలపండి (పురుషుడు / స్త్రీ / ఇతరులు).",
        "category": "మీ సామాజిక వర్గం ఏమిటి (General / OBC / SC / ST / Minority)?"
    },
    "Marathi": {
        "age": "कृपया आपले वय सांगा.",
        "state": "तुम्ही कोणत्या राज्याचे रहिवासी आहात?",
        "annual_income": "आपल्या कुटुंबाचे वार्षिक उत्पन्न किती आहे? (उत्पन्न नसल्यास 0 लिहा)",
        "occupation": "तुम्ही काय काम किंवा शिक्षण करता? (उदा: विद्यार्थी, शेतकरी, रोजंदारी मजूर, कारागीर किंवा गृहिणी)",
        "gender": "कृपया आपले लिंग सांगा (पुरुष / महिला / इतर).",
        "category": "आपली सामाजिक श्रेणी कोणती आहे (General / OBC / SC / ST / Minority)?"
    },
    "Gujarati": {
        "age": "કૃપા કરીને તમારી સાચી ઉંમર (વર્ષોમાં) જણાવો.",
        "state": "તમે ભારતના કયા રાજ્યના રહેવાસી છો?",
        "annual_income": "તમારા કુટુંબની વાર્ષિક આવક કેટલી છે? (આવક ન હોય તો 0 લખો)",
        "occupation": "તમે શું કામ અથવા અભ્યાસ કરો છો? (દાખલા તરીકે: વિદ્યાર્થી, ખેડૂત, દૈનિક મજૂર, કારીગર અથવા ગૃહિણી)",
        "gender": "કૃપા કરીને તમારી જાતિ જણાવો (પુરુષ / સ્ત્રી / અન્ય).",
        "category": "તમારી સામાજિક શ્રેણી કઈ છે (General / OBC / SC / ST / Minority)?"
    },
    "Punjabi": {
        "age": "ਕਿਰਪਾ ਕਰਕੇ ਆਪਣੀ ਸਹੀ ਉਮਰ (ਸਾਲਾਂ ਵਿੱਚ) ਦੱਸੋ।",
        "state": "ਤੁਸੀਂ ਭਾਰਤ ਦੇ ਕਿਸ ਰਾਜ ਦੇ ਵਸਨੀਕ ਹੋ?",
        "annual_income": "ਤੁਹਾਡੇ ਪਰਿਵਾਰ ਦੀ ਸਾਲਾਨਾ ਆਮਦਨ ਕਿੰਨੀ ਹੈ? (ਜੇਕਰ ਕੋਈ ਆਮਦਨ ਨਹੀਂ ਹੈ ਤਾਂ 0 ਲਿਖੋ)",
        "occupation": "ਤੁਸੀਂ ਕੀ ਕੰਮ ਜਾਂ ਪੜ੍ਹਾਈ ਕਰਦੇ ਹੋ? (ਜਿਵੇਂ: ਵਿਦਿਆਰਥੀ, ਕਿਸਾਨ, ਦਿਹਾੜੀਦਾਰ ਮਜ਼ਦੂਰ, ਕਾਰੀਗਰ ਜਾਂ ਘਰੇਲੂ ਔਰਤ)",
        "gender": "ਕਿਰਪਾ ਕਰਕੇ ਆਪਣਾ ਲਿੰਗ ਦੱਸੋ (ਮਰਦ / ਔਰਤ / ਹੋਰ)।",
        "category": "ਤੁਹਾਡੀ ਸਮਾਜਿਕ ਸ਼੍ਰੇਣੀ ਕਿਹੜੀ ਹੈ (General / OBC / SC / ST / Minority)?"
    },
    "Kannada": {
        "age": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸರಿಯಾದ ವಯಸ್ಸನ್ನು (ವರ್ಷಗಳಲ್ಲಿ) ತಿಳಿಸಿ.",
        "state": "ನೀವು ಯಾವ ರಾಜ್ಯದ ನಿವಾಸಿ?",
        "annual_income": "ನಿಮ್ಮ ಕುಟುಂಬದ ವಾರ್ಷಿಕ ಆದಾಯ ಎಷ್ಟು? (ಆದಾಯವಿಲ್ಲದಿದ್ದರೆ 0 ಎಂದು ನಮೂದಿಸಿ)",
        "occupation": "ನೀವು ಏನು ಕೆಲಸ ಅಥವಾ ವ್ಯಾಸಂಗ ಮಾಡುತ್ತಿದ್ದೀರಿ? (ಉದಾಹರಣೆಗೆ: ವಿದ್ಯಾರ್ಥಿ, ರೈತ, ದಿನಗೂಲಿ ಕಾರ್ಮಿಕ, ಕುಶಲಕರ್ಮಿ ಅಥವಾ ಗೃಹಿಣಿ)",
        "gender": "ದಯವಿಟ್ಟು ನಿಮ್ಮ ಲಿಂಗವನ್ನು ತಿಳಿಸಿ (ಪುರುಷ / ಮಹಿಳೆ / ಇತರ).",
        "category": "ನಿಮ್ಮ ಸಾಮಾಜಿಕ ವರ್ಗ ಯಾವುದು (General / OBC / SC / ST / Minority)?"
    },
    "Malayalam": {
        "age": "ദയവായി നിങ്ങളുടെ കൃത്യമായ പ്രായം (വർഷങ്ങളിൽ) വ്യക്തമാക്കുക.",
        "state": "നിങ്ങൾ ഏത് സംസ്ഥാനത്തിലെ താമസക്കാരനാണ്?",
        "annual_income": "നിങ്ങളുടെ കുടുംബ വാർഷിക വരുമാനം എത്രയാണ്? (വരുമാനമില്ലെങ്കിൽ 0 നൽകുക)",
        "occupation": "നിങ്ങൾ എന്ത് ജോലിയോ പഠനമോ ആണ് ചെയ്യുന്നത്? (ഉദാഹരണത്തിന്: വിദ്യാർത്ഥി, കർഷകൻ, ദിവസവേതനക്കാരൻ, കരകൗശല വിദഗ്ധൻ അല്ലെങ്കിൽ വീട്ടമ്മ)",
        "gender": "ദയവായി നിങ്ങളുടെ ലിംഗം വ്യക്തമാക്കുക (പുരുഷൻ / സ്ത്രീ / മറ്റുള്ളവ).",
        "category": "നിങ്ങളുടെ സാമൂഹിക വിഭാഗം ഏതാണ് (General / OBC / SC / ST / Minority)?"
    },
    "Odia": {
        "age": "ଦୟାକରି ଆପଣଙ୍କର ସଠିକ୍ ବୟସ (ବର୍ଷରେ) ଉଲ୍ଲେଖ କରନ୍ତୁ।",
        "state": "ଆପଣ କେଉଁ ରାଜ୍ୟର ବାସିନ୍ଦା?",
        "annual_income": "ଆପଣଙ୍କ ପରିବାରର ବାର୍ଷିକ ଆୟ କେତେ ଟଙ୍କା? (ଆୟ ନଥିଲେ 0 ଲେଖନ୍ତୁ)",
        "occupation": "ଆପଣ କ’ଣ କାମ କିମ୍ବା ପାଠ ପଢ଼ୁଛନ୍ତି? (ଯଥା: ଛାତ୍ର, କୃଷକ, ଦିନମଜୁରିଆ, କାରିଗର କିମ୍ବା ଗୃହିଣୀ)",
        "gender": "ଦୟାକରି ଆପଣଙ୍କ ଲିଙ୍ଗ ଉଲ୍ଲେଖ କରନ୍ତୁ (ପୁରୁଷ / ମହିଳା / ଅନ୍ୟାନ୍ୟ)।",
        "category": "ଆପଣଙ୍କର ସାମାଜିକ ବର୍ଗ କ’ଣ (General / OBC / SC / ST / Minority)?"
    },
    "Hinglish": {
        "age": "Kripya apni age (saal me) batayein.",
        "state": "Aap kis state / rajya ke niwasi hain?",
        "annual_income": "Aapki family ki annual income (saalana kamai) kitni hai? (Koi kamai nahi hai toh 0 likhein)",
        "occupation": "Aap kya kaam ya padhai karte hain? (Jaise: student, kisan, daily worker, karigar ya homemaker/grihani)",
        "gender": "Kripya apna gender (Male / Female / Other) batayein.",
        "category": "Aapki social category kya hai (General / OBC / SC / ST / Minority)?"
    },
    "English": {
        "age": "Please specify your age in years.",
        "state": "Which Indian state or union territory do you reside in?",
        "annual_income": "What is your total annual household income in INR? (Enter 0 if you have no income)",
        "occupation": "What do you do for work or studies? (For example: student, farmer, daily worker, artisan, or homemaker)",
        "gender": "Please provide your gender (Male / Female / Other).",
        "category": "What is your social category (General / OBC / SC / ST / Minority)?"
    }
}


def detect_language(text: str) -> str:
    """
    Detect whether input text is in Tamil, Bengali, Telugu, Gujarati, Punjabi,
    Kannada, Malayalam, Odia, Urdu, Devanagari (Hindi/Marathi), Hinglish, or English.
    """
    if not text:
        return "English"

    # Tamil script
    if re.search(r"[\u0B80-\u0BFF]", text):
        return "Tamil"

    # Telugu script
    if re.search(r"[\u0C00-\u0C7F]", text):
        return "Telugu"

    # Bengali / Assamese script
    if re.search(r"[\u0980-\u09FF]", text):
        return "Bengali"

    # Gujarati script
    if re.search(r"[\u0A80-\u0AFF]", text):
        return "Gujarati"

    # Gurmukhi (Punjabi) script
    if re.search(r"[\u0A00-\u0A7F]", text):
        return "Punjabi"

    # Kannada script
    if re.search(r"[\u0C80-\u0CFF]", text):
        return "Kannada"

    # Malayalam script
    if re.search(r"[\u0D00-\u0D7F]", text):
        return "Malayalam"

    # Odia script
    if re.search(r"[\u0B00-\u0B7F]", text):
        return "Odia"

    # Perso-Arabic / Urdu script
    if re.search(r"[\u0600-\u06FF]", text):
        return "Urdu"

    # Devanagari script: Hindi / Marathi (matching letters to avoid Danda false-positive)
    if re.search(r"[\u0904-\u0939\u093D-\u094F]", text):
        if any(w in text for w in ["आहे", "माझे", "वय", "उत्पन्न", "आहात", "माझी", "नाही", "करतो", "करते"]):
            return "Marathi"
        return "Hindi"

    # Check for Hinglish words in Roman script
    hinglish_markers = [
        "meri", "mera", "umr", "umar", "saal", "sal", "varsh", "se", "hu", "hoon", "kamai",
        "aamdani", "aay", "hazaar", "rupaye", "lakh", "kisan", "chhatra", "mahila", "aurat",
        "yojana", "zamin", "khet", "sarkari", "madad", "chahiye", "rehta", "rehti", "padhai",
        "mazdoor", "karigar", "kaam", "nahi", "kuch", "shunya"
    ]
    text_lower = text.lower()
    if any(re.search(r"\b" + re.escape(w) + r"\b", text_lower) for w in hinglish_markers):
        return "Hinglish"

    return "English"


def _detect_zero_income(text: str) -> bool:
    """Detect explicit statements indicating zero, nil, or absence of income."""
    if not text:
        return False
    t_clean = text.strip().lower()

    # Standalone zero or nil
    if re.fullmatch(r'(?:₹|rs\.?)?\s*(?:0|0\.0|zero|nil|none|shunya|zero\s*rupees|zero\s*rs)', t_clean):
        return True

    zero_patterns = [
        # English
        r'\b(?:no\s+income|zero\s+income|zero\s+earnings|0\s+income|income\s*[:=]?\s*0\b|income\s+is\s+0\b|income\s+is\s+zero|nil\s+income|nil\s+earnings|income\s+nil|earnings\s*[:=]?\s*0\b|unemployed\s+with\s+no\s+income|unemployed\s+with\s+zero\s+earnings|without\s+any\s+income|without\s+income|no\s+salary|zero\s+salary|have\s+no\s+income|have\s+no\s+earnings|don\'?t\s+have\s+any\s+income|dont\s+have\s+any\s+income|earn\s+nothing|earning\s+zero|earning\s+nil)\b',
        # Hindi & Hinglish (Roman)
        r'\b(?:koi\s+(?:bhi\s+)?kamai\s+nahi|kuch\s+nahi\s+kamat[aie]|kamai\s+nahi\s+hai|aamdani\s+nahi\s+hai|koi\s+aamdani\s+nahi|koi\s+aay\s+nahi|kamai\s*[:=]?\s*zero|aamdani\s*[:=]?\s*zero|income\s*[:=]?\s*zero|income\s*[:=]?\s*0\b|kamai\s*[:=]?\s*0\b|aamdani\s*[:=]?\s*0\b|kamai\s+shunya|aamdani\s+shunya|shunya\s+aay|shunya\s+aamdani|zero\s+kamai|zero\s+aamdani|kamai\s+kuch\s+nahi|aamdani\s+kuch\s+nahi|kuch\s+kamai\s+nahi\s+hai|berozgar\s+hu\s+koi\s+kamai\s+nahi|berojgar\s+hu\s+koi\s+income\s+nahi)\b',
        # Hindi / Devanagari
        r'(?:कोई\s*(?:भी\s*)?कमाई\s*नहीं|कुछ\s*नहीं\s*कमाता|कुछ\s*नहीं\s*कमाती|कमाई\s*नहीं\s*है|आमदनी\s*नहीं\s*है|कोई\s*आमदनी\s*नहीं|कोई\s*आय\s*नहीं|आय\s*शून्य|कमाई\s*शून्य|आमदनी\s*शून्य|शून्य\s*आय|शून्य\s*आमदनी|आय\s*[:=]?\s*0|आमदनी\s*[:=]?\s*0|कमाई\s*[:=]?\s*0|आय\s*[:=]?\s*शून्य|बेरोजगार\s*हूँ?\s*कोई\s*कमाई\s*नहीं)',
        # Tamil
        r'(?:வருமானம்\s*இல்லை|வருமானம்\s*0|சுழிய\s*வருமானம்|வருமானம்\s*சுழியம்|வருமானம்\s*ஏதுமில்லை|வருமானம்\s*இல்ல)',
        # Bengali
        r'(?:আয়\s*নেই|কোনো?\s*আয়\s*নেই|আয়\s*০|শূন্য\s*আয়|উপার্জন\s*নেই|কোনো?\s*উপার্জন\s*নেই)',
        # Telugu
        r'(?:ఆదాయం\s*లేదు|ఆదాయం\s*సున్నా|ఆదాయం\s*0|సంపాదన\s*లేదు|ఏమీ\s*సంపాదించడం\s*లేదు)',
        # Marathi
        r'(?:उत्पन्न\s*नाही|शून्य\s*उत्पन्न|काहीच\s*उत्पन्न\s*नाही|उत्पन्न\s*०|उत्पन्न\s*0)',
        # Gujarati
        r'(?:આવક\s*નથી|શૂન્ય\s*આવક|કોઈ\s*આવક\s*નથી|આવક\s*0)',
        # Punjabi
        r'(?:ਆਮਦਨ\s*ਨਹੀਂ|ਕੋਈ\s*ਆਮਦਨ\s*ਨਹੀਂ|ਜ਼ੀਰੋ\s*ਆਮਦਨ|ਆਮਦਨ\s*0)',
        # Kannada
        r'(?:ಆದಾಯವಿಲ್ಲ|ಶೂನ್ಯ\s*ಆದಾಯ|ಯಾವುದೇ\s*ಆದಾಯವಿಲ್ಲ|ಆದಾಯ\s*0)',
        # Malayalam
        r'(?:വരുമാനമില്ല|വരുമാനം\s*ഇല്ല|പൂജ്യം\s*വരുമാനം|വരുമാനം\s*0)',
        # Odia
        r'(?:ଆୟ\s*ନାହିଁ|ଶୂନ୍ୟ\s*ଆୟ|କୌଣସି\s*ଆୟ\s*ନାହିଁ|ଆୟ\s*0)'
    ]
    for pat in zero_patterns:
        if re.search(pat, t_clean):
            return True
    return False


def _parse_currency_amount(text: str) -> Optional[float]:
    """Parse numeric currency expressions supporting lakh, hazaar, k, crore in regional words or digits."""
    if not text:
        return None

    text_lower = text.lower().strip()

    # Direct 0 check
    if re.fullmatch(r'(?:₹|rs\.?)?\s*(?:0|0\.0|zero|nil|none)', text_lower):
        return 0.0

    unit_pattern = r'(lakh|lakhs|lac|lacs|लाख|லட்சம்|లక్ష|লাখ|લક્ષ|લાખ|ਲੱਖ|ಲಕ್ಷ|ലക്ഷം|ଲକ୍ଷ|hazaar|hazar|हज़ार|হাজার|ஆயிரம்|వేలు|હજાર|ਹਜ਼ਾਰ|ಸಾವಿರ|ആയിരം|ହଜାର|thousand|thousands|k|crore|crores|करोड़|கோடி|কোটি|કરોડ|ਕਰੋੜ|ಕೋಟಿ|കോടി|କୋଟି)'
    
    # 1. First check for number with explicit multiplier unit
    m_unit = re.search(r'([\d,]+(?:\.\d+)?)\s*' + unit_pattern, text_lower)
    if m_unit:
        num_str = m_unit.group(1).replace(',', '')
        try:
            val = float(num_str)
            unit = (m_unit.group(2) or '').lower()
            if any(u in unit for u in ['lakh', 'lac', 'लाख', 'லட்சம்', 'లక్ష', 'লাখ', 'લક્ષ', 'લાખ', 'ਲੱਖ', 'ಲಕ್ಷ', 'ലക്ഷം', 'ଲକ୍ଷ']):
                val *= 100000
            elif any(u in unit for u in ['hazaar', 'hazar', 'हज़ार', 'হাজার', 'ஆயிரம்', 'వేలు', 'હજાર', 'ਹਜ਼ਾਰ', 'ಸಾವಿರ', 'ആയിരം', 'ହଜାର', 'thousand', 'k']):
                val *= 1000
            elif any(u in unit for u in ['crore', 'करोड़', 'கோடி', 'কোটি', 'કરોડ', 'ਕਰੋੜ', 'ಕೋಟಿ', 'കോടി', 'କୋଟି']):
                val *= 10000000
            return val
        except ValueError:
            pass

    # 2. Standalone number with currency prefix / suffix
    m_plain = re.search(r'(?:₹|rs\.?|inr|টাকা|ரூபாய்|રૂપિયા|ਰੁਪਏ|ರೂಪಾಯಿ|രൂപ|ଟଙ୍କା)\s*([\d,]+(?:\.\d+)?)', text_lower)
    if m_plain:
        try:
            return float(m_plain.group(1).replace(',', ''))
        except ValueError:
            pass

    # 3. Any plain number >= 1000
    m_num = re.search(r'\b([\d,]{4,})\b', text_lower)
    if m_num:
        try:
            return float(m_num.group(1).replace(',', ''))
        except ValueError:
            pass

    return None


def extract_user_profile(
    user_text: str,
    current_profile: Optional[Dict[str, Any]] = None,
    api_key: Optional[str] = None,
    mandatory_fields: Optional[List[str]] = None,
    target_language: Optional[str] = None
) -> ProfileExtractionResult:
    """
    Universal multilingual extractor for citizen inputs.
    Detects language, normalizes entities into Canonical Profile Schema,
    checks completeness against mandatory fields, and generates follow-up questions.
    """
    if mandatory_fields is None:
        # Standard primary eligibility triad
        mandatory_fields = ["age", "state", "annual_income"]

    lang = target_language or detect_language(user_text)
    norm: Dict[str, Any] = {}
    notes: List[str] = []

    if not user_text or not user_text.strip():
        return ProfileExtractionResult(
            detected_language=lang,
            raw_input=user_text or "",
            extracted_profile={},
            normalized_profile={},
            mandatory_fields_present=False,
            missing_mandatory_fields=mandatory_fields,
            missing_fields=mandatory_fields,
            follow_up_questions=[FOLLOW_UP_TEMPLATES["English"][f] for f in mandatory_fields],
            intent="scheme_eligibility_check",
            notes=["Empty input provided"]
        )

    text_lower = user_text.lower()

    # ── 1. Age extraction ─────────────────────────────────────────────────────
    try:
        # High-precision pass: look for numbers explicitly qualified by age keywords
        age_kw_pattern = r'(?:age\s*(?:is|:|=)?\s*(\b\d{1,2}\b)|(\b\d{1,2}\b)\s*(?:years?\s*old|y/?o\b|yrs?\b|yr\b|saal\b|sal\b|वर्ष|ವರ್ಷ|வயது|বছর|సంవత్సరాలు|साल|की\s*उम्र|उम्र|वय|ki\s*umar|ki\s*umr|umar\s*[:=]?\s*(\b\d{1,2}\b)|umr\s*[:=]?\s*(\b\d{1,2}\b)))'
        m_age_kw = re.search(age_kw_pattern, text_lower)
        if m_age_kw:
            for grp in m_age_kw.groups():
                if grp:
                    try:
                        val = int(grp)
                        if 5 <= val <= 105:
                            norm["age"] = val
                            break
                    except ValueError:
                        pass

        # Secondary pass: general scan if not yet found
        if "age" not in norm:
            for m in re.finditer(r'\b(\d{1,2})\b\s*(?:साल|saal|sal|years?|वर्ष|y/o|yrs|yr)?', text_lower):
                val = int(m.group(1))
                if 5 <= val <= 105:
                    norm["age"] = val
                    break
    except Exception as e:
        notes.append(f"Age parsing notice: {e}")

    # ── 2. State extraction ───────────────────────────────────────────────────
    try:
        # Sort aliases by length descending so multi-word states match first
        sorted_state_aliases = sorted(STATE_ALIASES.items(), key=lambda x: len(x[0]), reverse=True)
        for alias, canonical_state in sorted_state_aliases:
            if re.search(r'(?<!\w)' + re.escape(alias) + r'(?!\w)', text_lower):
                norm["state"] = canonical_state
                break
            elif not alias.isascii() and alias in user_text:
                norm["state"] = canonical_state
                break
    except Exception as e:
        notes.append(f"State parsing notice: {e}")

    # ── 3. Income extraction ──────────────────────────────────────────────────
    try:
        if _detect_zero_income(user_text):
            norm["annual_income"] = 0.0
            norm["household_annual_income"] = 0.0
            norm["individual_annual_income"] = 0.0
            notes.append("Explicit zero-income statement normalized to 0.0 INR")
        else:
            # Look for income keywords or currency indicators
            income_match = re.search(r'(?:income|aay|aamdani|kamai|salary|வருமானம்|आय|আয়|উৎপন্ন|ఆదాయం|उत्पन्न|આવક|ਆਮਦਨ|ಆದಾಯ|വരുമാനം|ଆୟ)[\s:=]*[^\d]*([\d,]+(?:\.\d+)?\s*(?:lakh|lac|hazaar|thousand|k|लाख|हज़ार|லட்சம்|లక్ష|লাখ|হাজার|ஆயிரம்|வேలు)?)', text_lower)
            if income_match:
                parsed_inc = _parse_currency_amount(income_match.group(1))
                if parsed_inc is not None:
                    norm["annual_income"] = parsed_inc
                    norm["household_annual_income"] = parsed_inc
            else:
                # General currency search if context mentions salary/money
                if any(k in text_lower for k in ["rupaye", "rs", "₹", "inr", "lakh", "lac", "hazaar", "salary", "per year", "annual", "টাকা", "ரூபாய்", "రూపాయలు"]):
                    parsed_inc = _parse_currency_amount(user_text)
                    if parsed_inc is not None and parsed_inc >= 0:
                        norm["annual_income"] = parsed_inc
                        norm["household_annual_income"] = parsed_inc
    except Exception as e:
        notes.append(f"Income parsing notice: {e}")

    # ── 4. Gender extraction ──────────────────────────────────────────────────
    try:
        sorted_gender_aliases = sorted(GENDER_ALIASES.items(), key=lambda x: len(x[0]), reverse=True)
        for alias, canonical_gender in sorted_gender_aliases:
            if re.search(r'\b' + re.escape(alias) + r'\b', text_lower) or (not alias.isascii() and alias in user_text):
                norm["gender"] = canonical_gender
                break
    except Exception as e:
        notes.append(f"Gender parsing notice: {e}")

    # ── 5. Occupation extraction ──────────────────────────────────────────────
    try:
        sorted_occ_aliases = sorted(OCCUPATION_ALIASES.items(), key=lambda x: len(x[0]), reverse=True)
        for alias, canonical_occ in sorted_occ_aliases:
            if re.search(r'\b' + re.escape(alias) + r'\b', text_lower) or (not alias.isascii() and alias in user_text):
                norm["occupation"] = canonical_occ
                break
    except Exception as e:
        notes.append(f"Occupation parsing notice: {e}")

    # ── 6. Social Category extraction ─────────────────────────────────────────
    try:
        for alias, canonical_cat in CATEGORY_ALIASES.items():
            if re.search(r'\b' + re.escape(alias) + r'\b', text_lower):
                norm["social_category"] = canonical_cat
                break
    except Exception as e:
        notes.append(f"Category parsing notice: {e}")

    # ── 7. Disability Status extraction ───────────────────────────────────────
    try:
        if any(k in text_lower for k in ["disabled", "disability", "divyang", "handicapped", "विकलांग", "दिव्यांग", "ஊனமுற்ற"]):
            norm["disability_status"] = True
            pct_m = re.search(r'(\d{1,2})\s*%', text_lower)
            if pct_m:
                norm["disability_percentage"] = float(pct_m.group(1))
    except Exception as e:
        notes.append(f"Disability parsing notice: {e}")

    # ── 8. Marital Status ─────────────────────────────────────────────────────
    try:
        if any(k in text_lower for k in ["widow", "widowed", "vidhwa", "विधवा", "கைம்பெண்"]):
            norm["marital_status"] = "widowed"
            norm["gender"] = "female"
        elif any(k in text_lower for k in ["married", "shadi shuda", "विवाहित"]):
            norm["marital_status"] = "married"
        elif any(k in text_lower for k in ["single", "unmarried", "kanya", "kunwari", "अविवाहित"]):
            norm["marital_status"] = "single"
    except Exception as e:
        notes.append(f"Marital parsing notice: {e}")

    # ── 9. Land ownership ─────────────────────────────────────────────────────
    try:
        if any(k in text_lower for k in ["land", "zamin", "khet", "cultivable", "जमीन", "खेत"]):
            if any(neg in text_lower for neg in ["landless", "bhumihin", "no land", "भूमिहीन"]):
                norm["land_ownership"] = False
            else:
                norm["land_ownership"] = True
    except Exception as e:
        notes.append(f"Land parsing notice: {e}")

    # ── 10. Education Level ───────────────────────────────────────────────────
    try:
        edu_patterns = [
            (r'\b(?:10th\s*pass|matric|secondary|दसवीं)\b', "10th_pass"),
            (r'\b(?:12th\s*pass|intermediate|inter|higher\s*secondary|बारहवीं)\b', "12th_pass"),
            (r'\b(?:graduate|graduation|bachelor|b\.?a\.?|b\.?sc\.?|b\.?com\.?|b\.?tech\.?|स्नातक)\b', "graduate"),
            (r'\b(?:post\s*graduate|master|m\.?a\.?|m\.?sc\.?|m\.?com\.?|m\.?tech\.?|परास्नातक)\b', "post_graduate"),
            (r'\b(?:diploma|iti|polytechnic)\b', "diploma")
        ]
        for pat, edu_canonical in edu_patterns:
            if re.search(pat, text_lower):
                norm["education_level"] = edu_canonical
                break
    except Exception as e:
        notes.append(f"Education parsing notice: {e}")

    # ── Cumulative Session Merge & Completeness Check ────────────────────────
    merged: Dict[str, Any] = dict(current_profile) if current_profile else {}
    for k, v in norm.items():
        if v is not None:
            merged[k] = v

    # Default mandatory fields: full 4-field priority order if session active, else legacy 3-field
    if mandatory_fields is None:
        if current_profile is not None:
            mandatory_fields = ["age", "state", "occupation", "annual_income"]
        else:
            mandatory_fields = ["age", "state", "annual_income"]

    # Missing mandatory fields strictly in priority order
    missing = [f for f in mandatory_fields if f not in merged or merged[f] is None]
    present = len(missing) == 0

    templates = FOLLOW_UP_TEMPLATES.get(lang, FOLLOW_UP_TEMPLATES["English"])
    next_field = missing[0] if missing else None
    next_prompt = templates.get(next_field) if next_field else None
    questions = [next_prompt] if next_prompt else []

    return ProfileExtractionResult(
        detected_language=lang,
        raw_input=user_text,
        extracted_profile=norm,
        normalized_profile=merged,
        mandatory_fields_present=present,
        missing_mandatory_fields=missing,
        missing_fields=missing,
        next_prompt=next_prompt,
        follow_up_questions=questions,
        intent="scheme_eligibility_check",
        notes=notes
    )


def evaluate_citizen_input(
    user_text: str,
    db_session=None,
    api_key: Optional[str] = None
) -> Dict[str, Any]:
    """
    End-to-end Module 4 pipeline:
    1. Extracts & normalizes citizen profile from free-text in any regional language.
    2. Checks mandatory field completeness.
    3. If complete, evaluates profile against all 114 database schemes using Module 2 RuleEngine.
    4. Returns structured profile, follow-ups (if incomplete), and ranked eligible schemes.
    """
    profile_res = extract_user_profile(user_text, api_key=api_key)

    if not profile_res.mandatory_fields_present:
        return {
            "status": "incomplete_profile",
            "detected_language": profile_res.detected_language,
            "extracted_profile": profile_res.normalized_profile,
            "missing_fields": profile_res.missing_mandatory_fields,
            "follow_up_questions": profile_res.follow_up_questions,
            "eligible_schemes_count": 0,
            "eligible_schemes": []
        }

    # If complete or partially complete, query RuleEngine
    from database import SessionLocal
    from engine import RuleEngine
    from models import Scheme

    db = db_session or SessionLocal()
    close_at_end = db_session is None

    try:
        eng = RuleEngine(db_session=db)
        all_schemes = db.query(Scheme).all()

        eligible_schemes = []
        for s in all_schemes:
            # Pre-filter by state if state rule exists and user state is specified
            user_state = profile_res.normalized_profile.get("state")
            if s.state and user_state and s.state.lower() != user_state.lower():
                continue

            eval_res = eng.evaluate_scheme_instance(s, profile_res.normalized_profile)
            if eval_res.eligible:
                eligible_schemes.append({
                    "scheme_id": eval_res.scheme_id,
                    "scheme_name": eval_res.scheme_name,
                    "status": eval_res.status,
                    "passed_criteria_count": len(eval_res.passed_criteria),
                    "summary": eval_res.summary
                })

        return {
            "status": "success",
            "detected_language": profile_res.detected_language,
            "extracted_profile": profile_res.normalized_profile,
            "missing_fields": [],
            "follow_up_questions": [],
            "eligible_schemes_count": len(eligible_schemes),
            "eligible_schemes": eligible_schemes
        }
    finally:
        if close_at_end:
            db.close()
