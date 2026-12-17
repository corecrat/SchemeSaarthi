# SchemeSaarthi M1.2 — Scraper / Loader Pipeline

Fetches and structures data for 203+ government schemes from `myscheme.gov.in` into a uniform JSON schema ready for the RAG + eligibility rule engine.

---

## Quick Start

### 1. Install dependencies

```bash
pip install requests beautifulsoup4 pandas google-generativeai tenacity python-dotenv pymupdf
```

### 2. Configure environment

Create a `.env` file in the project root:

```env
GEMINI_API_KEY=your_gemini_api_key_here
```

> **Note:** `GEMINI_API_KEY` is only needed for LLM-based eligibility structuring.
> The scraper and extractor work without it — rules-based structuring from
> `rules.myscheme.gov.in` runs without any API key.

### 3. Run the pipeline

```bash
# Process all 31 priority schemes first (recommended first run)
py pipeline.py --tier priority

# Process all 203 schemes
py pipeline.py

# Process specific schemes by ID
py pipeline.py --ids AFW-001 FII-001 HW-001

# Force re-scrape (ignore cached raw files)
py pipeline.py --tier priority --no-resume
```

---

## Standing Instruction: Regression Testing Baseline

> **CRITICAL REQUIREMENT:**
> `scripts/check_regression.py` **MUST** be run, and **MUST** pass with zero regressions (or all diffs explicitly reviewed and accepted), after **every future code change** to `rule_structurer.py`, `extractor.py`, or `pipeline.py` — before reporting any fix as complete or processing new schemes.

```bash
# Run regression tests across all 10 golden baseline schemes:
py scripts/check_regression.py

# Test specific schemes:
py scripts/check_regression.py --ids HW-001 BE-001
```

The golden baseline resides in `data/baseline/` and covers 10 verified schemes:
- `AFW-001` (PM-KISAN)
- `SSP-003` (National Family Benefit Scheme)
- `WCD-011` (Beti Bachao Beti Padhao)
- `HW-016` (Mukhyamantri Chiranjeevi Swasthya Bima)
- `WCD-026` (Lakshmir Bhandar)
- `SSP-004` (Indira Gandhi National Widow Pension)
- `WCD-012` (Sukanya Samriddhi Yojana)
- `FII-001` (PMJDY)
- `BE-001` (PM MUDRA Yojana)
- `HW-001` (AB PM-JAY)

The script enforces exact consistency on `eligibility_rules`, `branch_field`/`branches`, and `benefits` structures.


---

## Output Files

| Path | Description |
|------|-------------|
| `data/raw/{scheme_id}_api.json` | Raw API response from `api.myscheme.gov.in` |
| `data/raw/{scheme_id}_docs.json` | Documents sub-resource |
| `data/raw/{scheme_id}_appchan.json` | Application channels |
| `data/raw/{scheme_id}_rules.json` | Structured eligibility schema from `rules.myscheme.gov.in` |
| `data/structured/{scheme_id}.json` | Final record matching the schema |
| `data/manifest.json` | Per-scheme outcome log (for resumable runs) |
| `data/review_queue.json` | List of `priority`-tier scheme IDs awaiting human review |
| `data/pipeline.log` | Full UTF-8 log of the run |

---

## Output Schema

Each `data/structured/{scheme_id}.json` matches the shape in `scheme_detail_schema_examples.json`:

```json
{
  "scheme_id": "AFW-001",
  "scheme_name": "Pradhan Mantri Kisan Samman Nidhi",
  "level": "Central",
  "state": null,
  "category": "Agriculture & Farmer Welfare",
  "tier": "priority",
  "status": "pending_review",
  "eligibility_rules": [
    {"field": "citizenship", "operator": "equals", "value": "Indian"},
    {"field": "is_income_tax_payer", "operator": "equals", "value": false}
  ],
  "eligibility_notes": "Original free-text eligibility preserved here...",
  "benefits": {
    "type": "cash_transfer",
    "amount": "Rs.6000 per year",
    "disbursal": null,
    "details": ["..."]
  },
  "documents_required": ["Aadhaar Card", "Landholding papers", "Bank account"],
  "application": {
    "mode": "online",
    "portal": "https://pmkisan.gov.in",
    "steps": ["Visit portal", "Register with Aadhaar", "..."]
  },
  "source_urls": ["https://www.myscheme.gov.in/schemes/pm-kisan"],
  "last_verified": "2026-09-26",
  "_pipeline_meta": {
    "llm_used": false,
    "slug": "pm-kisan",
    "fetch_outcome": "success"
  }
}
```

### Status values

| `status` | Meaning |
|----------|---------|
| `pending_review` | Priority-tier scheme — needs human verification |
| `unverified` | Extended-tier scheme — auto-scraped, not reviewed |

---

## manifest.json

Tracks per-scheme outcomes for resumable runs:

```json
{
  "AFW-001": {
    "scheme_name": "PM-KISAN ...",
    "tier": "priority",
    "outcome": "success",
    "timestamp": "2026-09-26T...",
    "slug": "pm-kisan"
  }
}
```

Outcome values: `success` | `partial` | `unresolved` | `failed` | `skip`

- **`success`** — Full API data fetched and structured
- **`partial`** — Only `rules.myscheme.gov.in` SSG data available (no API data)
- **`unresolved`** — Slug could not be resolved; content must be sourced manually
- **`failed`** — Exception during processing; check `pipeline.log`

---

## review_queue.json

List of scheme IDs with `tier == "priority"` that were successfully scraped and need human review:

```json
["AFW-001", "AFW-002", "HW-001", ...]
```

Open each `data/structured/{scheme_id}.json`, verify the `eligibility_rules` and `benefits` fields, and change `"status"` from `"pending_review"` to `"verified"` when done.

---

## Module Overview

| File | Role |
|------|------|
| `scraper.py` | Resolves slugs, calls `api.myscheme.gov.in`, fetches sub-resources, caches raw JSON |
| `extractor.py` | Parses API JSON / HTML / PDF → clean section text (description, eligibility, benefits, documents, application) |
| `rule_structurer.py` | Converts free-text eligibility into `{field, operator, value}` rules via `rules.myscheme.gov.in` schema (no LLM) + optional Gemini LLM |
| `pipeline.py` | Orchestrates all above over `schemes_seed.csv`; resumable via `manifest.json` |

---

## Data Sources

| Source | Access |
|--------|--------|
| `api.myscheme.gov.in/schemes/v6/public/schemes?slug={slug}` | Public API (anonymous key embedded in portal JS) |
| `api.myscheme.gov.in/schemes/v6/public/schemes/{id}/documents` | Documents sub-resource |
| `rules.myscheme.gov.in/_next/data/{buildId}/en/check-eligibility/{slug}.json` | SSG eligibility schema (no auth) |

> The `MYSCHEME_API_KEY` (`tYTy5eEhlu9rFjyxuCr7ra7ACp4dv1RH8gWuHTDc`) is a public anonymous key found in the portal's JavaScript bundles. It is not secret — it is embedded in client-side code and grants read-only access to public scheme data only.

---

## Known Limitations

- **State schemes not on myscheme.gov.in:** Some state-level priority schemes (e.g., Mukhyamantri Kanya Utthan Yojana, Lakshmir Bhandar) may return only partial data from the rules portal or be entirely unresolved. Their `data/structured/` files will have `"status": "pending_review"` and `_pipeline_meta.fetch_outcome: "partial"` or `"unresolved"`.
- **LLM structuring requires Gemini key:** Without `GEMINI_API_KEY`, eligibility is stored as raw text in `eligibility_notes` and structured only via the `rules.myscheme.gov.in` schema.
- **rules.myscheme.gov.in buildId:** The SSG build ID (`aYgpaMI9vyOh9OMY1LvTY`) is embedded at deploy time and may change when the site redeploys. If the rules endpoint returns 404, update `RULES_BUILD_ID` in `scraper.py`.
