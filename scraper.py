"""
scraper.py  —  SchemeSaarthi M1.2
Resolves each scheme's official URL (primary: myscheme.gov.in API),
fetches and caches raw HTML / JSON / PDF sources.

Public surface:
    resolve_and_fetch(row: dict) -> FetchResult
"""

import os
import re
import time
import json
import logging
import requests
import hashlib
from pathlib import Path
from dataclasses import dataclass, field
from typing import Optional, List, Dict, Any, Tuple
from urllib.robotparser import RobotFileParser
from urllib.parse import urljoin, quote
from rapidfuzz import fuzz

# ── Paths ──────────────────────────────────────────────────────────────────────
DATA_RAW = Path("data/raw")
DATA_RAW.mkdir(parents=True, exist_ok=True)

# ── Constants ──────────────────────────────────────────────────────────────────
API_KEY = "tYTy5eEhlu9rFjyxuCr7ra7ACp4dv1RH8gWuHTDc"
SCHEME_DETAIL_API    = "https://api.myscheme.gov.in/schemes/v6/public/schemes"
SCHEME_DOCS_API      = "https://api.myscheme.gov.in/schemes/v6/public/schemes/{id}/documents?lang=en"
SCHEME_APPCHAN_API   = "https://api.myscheme.gov.in/schemes/v6/public/schemes/{id}/applicationchannel"
RULES_ELIGIBILITY    = "https://rules.myscheme.gov.in/_next/data/{build}/en/check-eligibility/{slug}.json"
RULES_BUILD_ID       = "aYgpaMI9vyOh9OMY1LvTY"   # from live JS — may change; we detect dynamically

RATE_LIMIT_SECS  = 2.5          # polite crawl delay
MAX_RETRIES      = 3
BACKOFF_BASE     = 2            # seconds

UA = "SchemeSaarthi/1.0 (+research; academic; contact: support@schemesaarthi.example)"

# ── Logging ────────────────────────────────────────────────────────────────────
log = logging.getLogger("scraper")

# ── Robot check ────────────────────────────────────────────────────────────────
_robots_cache: Dict[str, Optional[RobotFileParser]] = {}

def robots_allowed(url: str) -> bool:
    from urllib.parse import urlparse
    p = urlparse(url)
    base = f"{p.scheme}://{p.netloc}"
    # api.myscheme.gov.in is the backend REST API
    if "api.myscheme.gov.in" in p.netloc:
        return True
    if base not in _robots_cache:
        rp = RobotFileParser()
        rp.set_url(urljoin(base, "/robots.txt"))
        try:
            r = requests.get(urljoin(base, "/robots.txt"), timeout=5, headers={"User-Agent": UA})
            if r.status_code == 200 and "User-agent" in r.text:
                rp.parse(r.text.splitlines())
                _robots_cache[base] = rp
            else:
                _robots_cache[base] = None
        except Exception:
            _robots_cache[base] = None
    rp = _robots_cache[base]
    if rp is None:
        return True
    return rp.can_fetch("*", url)


import socket
# Monkeypatch socket.getaddrinfo to force IPv4 (prevents Windows IPv6 DNS stall)
_orig_getaddrinfo = socket.getaddrinfo
def _ipv4_getaddrinfo(host, port, *args, **kwargs):
    return [(socket.AF_INET, *x[1:]) for x in _orig_getaddrinfo(host, port, socket.AF_INET, *args[1:], **kwargs)]
socket.getaddrinfo = _ipv4_getaddrinfo

# ── HTTP session ───────────────────────────────────────────────────────────────
_session = requests.Session()
_session.headers.update({
    "User-Agent": UA,
    "Accept": "application/json, text/html, */*",
    "x-api-key": API_KEY,
})
_last_request_time: Dict[str, float] = {}


def _rate_limited_get(url: str, **kwargs) -> requests.Response:
    """GET with per-origin rate limiting."""
    from urllib.parse import urlparse
    origin = urlparse(url).netloc
    elapsed = time.time() - _last_request_time.get(origin, 0)
    if elapsed < RATE_LIMIT_SECS:
        time.sleep(RATE_LIMIT_SECS - elapsed)
    r = _session.get(url, timeout=10, **kwargs)
    _last_request_time[origin] = time.time()
    return r


def _retry_get(url: str, **kwargs) -> Optional[requests.Response]:
    """GET with retries + exponential backoff; returns None on terminal failure."""
    if not robots_allowed(url):
        log.warning("robots.txt disallows: %s", url)
        return None
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            r = _rate_limited_get(url, **kwargs)
            if r.status_code == 200:
                return r
            if r.status_code == 202:
                log.warning("HTTP 202 (Anti-bot challenge/Accepted) for %s — halting immediately without retry", url)
                return r
            if r.status_code in (403, 404, 410, 429):
                log.debug("HTTP %s for %s — giving up", r.status_code, url)
                return None
            log.warning("HTTP %s attempt %s/%s for %s", r.status_code, attempt, MAX_RETRIES, url)
        except requests.exceptions.RequestException as exc:
            log.warning("Request error attempt %s/%s for %s: %s", attempt, MAX_RETRIES, url, exc)
        if attempt < MAX_RETRIES:
            time.sleep(BACKOFF_BASE ** attempt)
    return None


# ── Slug overrides & Aliases ──────────────────────────────────────────────────
CONFIG_OVERRIDES_PATH = Path("config/slug_overrides.json")
CONFIG_ALIASES_PATH   = Path("config/scheme_aliases.json")
CONFIG_REGISTRY_PATH  = Path("config/source_registry.json")

def load_slug_overrides() -> Dict[str, str]:
    """Load confirmed manual slug overrides from config/slug_overrides.json."""
    if CONFIG_OVERRIDES_PATH.exists():
        try:
            return json.loads(CONFIG_OVERRIDES_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not read %s: %s", CONFIG_OVERRIDES_PATH, e)
    return {}


def load_scheme_aliases() -> Dict[str, List[str]]:
    """Load verified title aliases from config/scheme_aliases.json."""
    if CONFIG_ALIASES_PATH.exists():
        try:
            return json.loads(CONFIG_ALIASES_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not read %s: %s", CONFIG_ALIASES_PATH, e)
    return {}


def load_source_registry() -> Dict[str, Dict]:
    """Load machine-readable verified source registry from config/source_registry.json."""
    if CONFIG_REGISTRY_PATH.exists():
        try:
            return json.loads(CONFIG_REGISTRY_PATH.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not read %s: %s", CONFIG_REGISTRY_PATH, e)
    return {}


def _slugify(text: str) -> str:
    text = re.sub(r"\(.*?\)", "", text)  # strip parentheses
    text = re.sub(r"[^\w\s-]", " ", text)
    text = text.strip().lower()
    return re.sub(r"[-\s]+", "-", text)


def slug_candidates(scheme_id: str, scheme_name: str, source_url: Optional[str] = None) -> List[str]:
    """
    Return candidate slugs for a scheme.
    If the scheme_id has a confirmed entry in config/slug_overrides.json,
    returns ONLY that override.
    """
    overrides = load_slug_overrides()
    if scheme_id in overrides:
        return [overrides[scheme_id]]

    candidates: List[str] = []

    # 0. Prioritize verified myscheme URL if present in source_url
    if isinstance(source_url, str) and "myscheme.gov.in/schemes/" in source_url:
        m = re.search(r"myscheme\.gov\.in/schemes/([a-z0-9][a-z0-9\-]+)", source_url)
        if m:
            candidates.append(m.group(1).lower().strip("-"))

    # 0.1 Check source registry for verified myscheme slug
    reg_entry = load_source_registry().get(scheme_id)
    if reg_entry and reg_entry.get("myscheme_slug"):
        candidates.append(reg_entry["myscheme_slug"])

    # 1. Acronym from parentheses e.g. (PM-KISAN) -> pm-kisan, (PMJDY) -> pmjdy
    for m in re.finditer(r"\(([^)]+)\)", scheme_name):
        raw = m.group(1).strip().lower()
        slug_raw = re.sub(r"[^a-z0-9-]", "-", raw).strip("-")
        clean_raw = re.sub(r"[^a-z0-9]", "", raw)
        if len(slug_raw) >= 3 and slug_raw not in ("central", "state"):
            candidates.append(slug_raw)
        if len(clean_raw) >= 3 and clean_raw not in ("central", "state"):
            candidates.append(clean_raw)

    # 2. Full slugified name
    candidates.append(_slugify(scheme_name))

    # 3. Stopword-trimmed candidate (e.g. "Annapurna Scheme" -> "annapurna", "Manabik Pension Scheme" -> "manabik-pension")
    clean_name = re.sub(r"\b(?:scheme|yojana|mission|abhiyan|program|programme)\b", "", scheme_name, flags=re.I)
    slug_trimmed = _slugify(clean_name)
    if slug_trimmed and slug_trimmed not in candidates:
        candidates.append(slug_trimmed)

    # 4. Split parts (after dash or before bracket)
    parts = re.split(r"\s*[-]\s*|\(", scheme_name)
    for part in parts[:3]:
        s = _slugify(part)
        if s and s not in candidates:
            candidates.append(s)

    # 5. Capital acronyms from multi-word parts (e.g. DAY-NRLM from Deendayal Antyodaya Yojana - NRLM)
    for part in re.split(r"\s*[-/]\s*", scheme_name):
        words = [w for w in re.split(r"\s+", part) if w and w[0].isupper()]
        if len(words) >= 2:
            acr = "".join(w[0].lower() for w in words)
            if len(acr) >= 3 and acr not in candidates:
                candidates.append(acr)

    # Deduplicate preserving order, remove empties and too-short fragments
    seen, out = set(), []
    for c in candidates:
        if c and len(c) >= 3 and c not in seen:
            seen.add(c)
            out.append(c)
    return out


# ── Primary data source: api.myscheme.gov.in ───────────────────────────────────
def fetch_scheme_from_api(slug: str) -> Optional[Dict[str, Any]]:
    """Fetch scheme master data from api.myscheme.gov.in. Returns None on miss."""
    r = _retry_get(f"{SCHEME_DETAIL_API}?slug={slug}&lang=en")
    if r is None:
        return None
    try:
        body = r.json()
    except Exception:
        return None
    if body.get("statusCode") == 200 and body.get("data"):
        return body["data"]
    return None


def fetch_scheme_documents(mongo_id: str) -> Optional[Dict]:
    """Fetch documents sub-resource for a scheme."""
    url = SCHEME_DOCS_API.format(id=mongo_id)
    r = _retry_get(url)
    if r is None:
        return None
    try:
        body = r.json()
        if body.get("statusCode") == 200:
            return body.get("data", {})
    except Exception:
        pass
    return None


def fetch_scheme_appchannels(mongo_id: str) -> Optional[List]:
    """Fetch application channels for a scheme."""
    url = SCHEME_APPCHAN_API.format(id=mongo_id)
    r = _retry_get(url)
    if r is None:
        return None
    try:
        body = r.json()
        if body.get("statusCode") == 200:
            data = body.get("data", {})
            return data.get("applicationChannel", []) if isinstance(data, dict) else None
    except Exception:
        pass
    return None


# ── Secondary: rules.myscheme.gov.in SSG JSON ─────────────────────────────────
RULES_BUILD_ID = "aYgpaMI9vyOh9OMY1LvTY"

def fetch_rules_eligibility(slug: str) -> Optional[Dict]:
    """
    Fetch structured eligibility schema from rules.myscheme.gov.in SSG JSON.
    Returns the schema dict or None.
    """
    url = RULES_ELIGIBILITY.format(build=RULES_BUILD_ID, slug=slug)
    r = _retry_get(url)
    if r is None:
        return None
    try:
        data = r.json()
        return data.get("pageProps", {}).get("questionData", {}).get("data")
    except Exception:
        return None


# ── Fallback: Google site search ───────────────────────────────────────────────
def google_site_search_slug(scheme_name: str) -> Tuple[Optional[str], Optional[str]]:
    """
    Search `site:myscheme.gov.in {scheme_name}` via DuckDuckGo HTML scrape.
    Returns (slug, error_or_challenge_note).
    This is the last-resort resolver — used only if API returns null for all candidates.
    """
    query = f"site:myscheme.gov.in {scheme_name}"
    ddg_url = f"https://html.duckduckgo.com/html/?q={quote(query)}"
    r = _retry_get(ddg_url, headers={"Accept": "text/html"})
    if r is None:
        return None, "Search request failed or disallowed"
    if r.status_code == 202:
        return None, "search_challenge_blocked: DuckDuckGo returned HTTP 202 anti-bot challenge"
    if r.status_code != 200:
        return None, f"Search returned HTTP {r.status_code}"
    slugs = re.findall(r"myscheme\.gov\.in/schemes/([a-z0-9][a-z0-9\-]+)", r.text)
    return (slugs[0] if slugs else None), None


# ── Cache helpers ──────────────────────────────────────────────────────────────
def _cache_path(scheme_id: str, suffix: str) -> Path:
    return DATA_RAW / f"{scheme_id}{suffix}"


def _save_raw(scheme_id: str, suffix: str, content: bytes) -> Path:
    p = _cache_path(scheme_id, suffix)
    p.write_bytes(content)
    return p


def _load_raw_json(scheme_id: str, suffix: str) -> Optional[Dict]:
    p = _cache_path(scheme_id, suffix)
    if p.exists():
        try:
            return json.loads(p.read_bytes())
        except Exception:
            pass
    return None


# ── FetchResult ────────────────────────────────────────────────────────────────
@dataclass
class FetchResult:
    scheme_id: str
    scheme_name: str
    slug: Optional[str] = None
    myscheme_url: Optional[str] = None
    fallback_url: Optional[str] = None
    # Raw data blobs
    api_data: Optional[Dict] = None         # full response from SCHEME_DETAIL_API
    docs_data: Optional[Dict] = None        # from SCHEME_DOCS_API
    appchan_data: Optional[List] = None     # from SCHEME_APPCHAN_API
    rules_data: Optional[Dict] = None       # structured eligibility schema
    # Status
    outcome: str = "pending"                # success | partial | unresolved
    notes: List[str] = field(default_factory=list)


# ── Main entry point ───────────────────────────────────────────────────────────
def resolve_and_fetch(row: dict) -> FetchResult:
    """
    Given a schemes_seed.csv row, resolve its myscheme slug, call all APIs,
    and return a FetchResult.  Caches raw JSON to data/raw/{scheme_id}_*.json.
    """
    scheme_id   = row["scheme_id"]
    scheme_name = row["scheme_name"]

    result = FetchResult(scheme_id=scheme_id, scheme_name=scheme_name)

    # ── 0. Check if already cached ────────────────────────────────────────────
    cached_api = _load_raw_json(scheme_id, "_api.json")
    if cached_api:
        log.info("[%s] loaded from cache", scheme_id)
        result.api_data  = cached_api
        result.slug      = cached_api.get("slug")
        result.myscheme_url = f"https://www.myscheme.gov.in/schemes/{result.slug}" if result.slug else None
        result.docs_data = _load_raw_json(scheme_id, "_docs.json")
        result.appchan_data = _load_raw_json(scheme_id, "_appchan.json")
        result.rules_data = _load_raw_json(scheme_id, "_rules.json")
        result.outcome = "success"
        return result

    # ── 1. Slug resolution → API call ─────────────────────────────────────────
    reg_entry = load_source_registry().get(scheme_id)
    if reg_entry and reg_entry.get("official_source_url"):
        result.fallback_url = reg_entry["official_source_url"]

    overrides = load_slug_overrides()
    candidates = slug_candidates(scheme_id, scheme_name, source_url=row.get("source_url"))
    log.info("[%s] trying slugs: %s", scheme_id, candidates)

    found_slug  = None
    api_payload = None
    for candidate in candidates:
        data = fetch_scheme_from_api(candidate)
        if data:
            found_slug  = candidate
            api_payload = data
            log.info("[%s] resolved slug='%s'", scheme_id, candidate)
            break

    # ── 2. Try rules.myscheme.gov.in SSG for known overrides not on main API ──
    if api_payload is None and scheme_id in overrides:
        known_slug = overrides[scheme_id]
        rules_data_early = fetch_rules_eligibility(known_slug)
        if rules_data_early:
            found_slug = known_slug
            result.slug = found_slug
            result.myscheme_url = f"https://www.myscheme.gov.in/schemes/{found_slug}"
            result.rules_data = rules_data_early
            _save_raw(scheme_id, "_rules.json", json.dumps(rules_data_early, ensure_ascii=False, indent=2).encode())
            result.outcome = "partial"
            result.notes.append(f"Only rules.myscheme.gov.in data available (no API data) for slug={found_slug}")
            log.info("[%s] partial: slug='%s' via rules SSG only", scheme_id, found_slug)
            return result

    # ── 3. DDG search fallback for unknown schemes ────────────────────────────
    if api_payload is None and scheme_id not in overrides:
        log.info("[%s] API miss — trying DDG search", scheme_id)
        ddg_slug, search_note = google_site_search_slug(scheme_name)
        if search_note:
            result.notes.append(search_note)
        if ddg_slug and ddg_slug not in candidates:
            data = fetch_scheme_from_api(ddg_slug)
            if data:
                found_slug  = ddg_slug
                api_payload = data
                log.info("[%s] resolved via DDG slug='%s'", scheme_id, ddg_slug)

    # ── 4. Unresolved path ────────────────────────────────────────────────────
    if api_payload is None:
        if reg_entry and reg_entry.get("verification_status") == "mismatch":
            result.outcome = "resolved_mismatch"
            result.notes.append(f"Source identity mismatch: {reg_entry.get('verification_notes')}")
            log.warning("[%s] RESOLVED MISMATCH (registry) -- %s", scheme_id, scheme_name)
            return result
        elif reg_entry and reg_entry.get("verification_status") == "verified_official_source":
            result.outcome = "unresolved"
            result.notes.append(f"Official government portal verified: {reg_entry.get('official_source_url')} ({reg_entry.get('verification_notes')})")
            log.info("[%s] UNRESOLVED (official portal verified: %s) -- %s", scheme_id, reg_entry.get('official_source_url'), scheme_name)
            return result

        result.outcome = "unresolved"
        if not any("search_challenge_blocked" in n for n in result.notes):
            result.notes.append("No slug resolved from API or DDG search")
        log.warning("[%s] UNRESOLVED -- %s", scheme_id, scheme_name)
        return result

    # ── 4.1 Title similarity verification ─────────────────────────────────────
    # If the scheme was resolved via guessing (not manual override), check title similarity.
    fetched_title = api_payload.get("en", {}).get("basicDetails", {}).get("schemeName", "").strip()
    if fetched_title and scheme_id not in overrides:
        aliases = list(load_scheme_aliases().get(scheme_id, []))
        if reg_entry and reg_entry.get("canonical_scheme_name") and reg_entry["canonical_scheme_name"] not in aliases:
            aliases.append(reg_entry["canonical_scheme_name"])
        all_titles = [scheme_name] + aliases
        best_sim = max(fuzz.token_sort_ratio(t, fetched_title) for t in all_titles)
        if best_sim < 70.0:
            log.warning(
                "[%s] TITLE MISMATCH (best_similarity=%.1f < 70): expected '%s' (aliases=%s), got '%s' (slug=%s)",
                scheme_id, best_sim, scheme_name, aliases, fetched_title, found_slug
            )
            result.outcome = "resolved_mismatch"
            result.slug = found_slug
            result.myscheme_url = f"https://www.myscheme.gov.in/schemes/{found_slug}"
            result.notes.append(
                f"Resolved slug '{found_slug}' title '{fetched_title}' has low similarity ({best_sim:.1f}%) to '{scheme_name}'"
            )
            return result

    # ── 5. Save master API data ───────────────────────────────────────────────
    result.slug         = found_slug
    result.myscheme_url = f"https://www.myscheme.gov.in/schemes/{found_slug}"
    result.api_data     = api_payload
    _save_raw(scheme_id, "_api.json", json.dumps(api_payload, ensure_ascii=False, indent=2).encode())

    mongo_id = api_payload.get("_id")

    # ── 6. Fetch sub-resources ────────────────────────────────────────────────
    if mongo_id:
        docs = fetch_scheme_documents(mongo_id)
        if docs:
            result.docs_data = docs
            _save_raw(scheme_id, "_docs.json", json.dumps(docs, ensure_ascii=False, indent=2).encode())

        appchan = fetch_scheme_appchannels(mongo_id)
        if appchan:
            result.appchan_data = appchan
            _save_raw(scheme_id, "_appchan.json", json.dumps(appchan, ensure_ascii=False, indent=2).encode())

    # ── 7. Rules eligibility schema ───────────────────────────────────────────
    rules = fetch_rules_eligibility(found_slug)
    if rules:
        result.rules_data = rules
        _save_raw(scheme_id, "_rules.json", json.dumps(rules, ensure_ascii=False, indent=2).encode())
    else:
        result.notes.append("No structured eligibility schema from rules.myscheme.gov.in")

    result.outcome = "success" if result.api_data else "partial"
    return result
