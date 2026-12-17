"""
Module 6: Recommendation and Ranking Engine (ranker.py)
Combines signals from:
1. Module 2 Rule Engine (Eligibility Status: Eligible / Incomplete / Ineligible)
2. Module 5 Hybrid RAG Retriever (Semantic Similarity and Relevant Excerpts)
3. Benefit Value & Directness (Financial amount, cash transfer, pension, scholarship, loan)
4. Citizen Profile Context (State alignment, occupation relevance, target vulnerability category)
Outputs a sorted recommendation shortlist with explainable reasoning tags and matching scores.
"""

import re
from typing import List, Dict, Any, Optional, Tuple
from pydantic import BaseModel, Field

from engine import RuleEngine, EvaluationResult
from retriever import HybridRetriever, RetrievalResult
from models import Scheme


def detect_benefit_period(benefits: Dict[str, Any]) -> Optional[str]:
    """
    Returns 'year', 'month' or 'one_time' only when the official benefit text
    explicitly states the disbursal period; otherwise None (never guessed).
    """
    parts = [str(benefits.get("amount") or ""), str(benefits.get("disbursal") or "")]
    details = benefits.get("details") or []
    if isinstance(details, list):
        parts.extend(str(d) for d in details[:3])
    elif isinstance(details, str):
        parts.append(details)
    text = " ".join(parts).lower()

    if re.search(r"per\s+(year|annum)|\bp\.a\.|annually|yearly|every\s+year|/\s*year", text):
        return "year"
    if re.search(r"per\s+month|monthly|every\s+month|/\s*month|\bp\.m\.", text):
        return "month"
    if re.search(r"one[-\s]?time|lump\s*sum", text):
        return "one_time"
    return None


class SchemeRecommendation(BaseModel):
    scheme_id: str
    scheme_name: str
    category: str
    level: str
    state: Optional[str] = None
    eligibility_status: str  # 'eligible', 'incomplete_profile', 'unmapped_criteria', 'ineligible'
    final_score: float  # 0.0 to 100.0
    passed_criteria_count: int
    failed_criteria_count: int
    missing_criteria_count: int
    benefit_summary: str
    semantic_relevance_score: float
    reasoning_tags: List[str] = Field(default_factory=list)
    top_excerpts: List[str] = Field(default_factory=list)
    # Citizen Simple Mode (Jan Seva) display fields
    benefit_type: Optional[str] = None
    benefit_amount: Optional[str] = None
    benefit_period: Optional[str] = None  # 'year' | 'month' | 'one_time' | None
    official_portal: Optional[str] = None


class RecommendationRanker:
    """Ranks and sorts schemes combining Rule Evaluation and RAG Retrieval."""

    def __init__(self, retriever: Optional[HybridRetriever] = None):
        self.retriever = retriever or HybridRetriever()

    def rank_schemes(
        self,
        profile: Dict[str, Any],
        user_query: Optional[str] = None,
        db_session = None,
        top_k: int = 10
    ) -> List[SchemeRecommendation]:
        """
        Rank all database schemes for a citizen profile with hybrid signals:
        Score = RuleScore (50%) + BenefitScore (25%) + SemanticScore (25%)
        """
        from database import SessionLocal
        db = db_session or SessionLocal()
        close_at_end = db_session is None

        try:
            eng = RuleEngine(db_session=db)
            all_schemes = db.query(Scheme).all()

            user_state = profile.get("state")
            user_occ = profile.get("occupation")

            # Perform semantic RAG search if query provided, else search with user occupation/state
            effective_query = user_query or f"{user_occ or ''} schemes {user_state or ''} scholarship pension benefit".strip()
            rag_results = self.retriever.retrieve(
                query=effective_query,
                state_filter=user_state,
                top_k=len(all_schemes)
            )
            # Map scheme_id -> (best_score, best_chunk_text)
            rag_map: Dict[str, Tuple[float, str]] = {}
            for r in rag_results:
                sid = r.chunk.scheme_id
                if sid not in rag_map or r.rerank_score > rag_map[sid][0]:
                    rag_map[sid] = (r.rerank_score, r.chunk.text)

            recommendations = []

            for s in all_schemes:
                # ── State Compatibility Filter ────────────────────────────────
                if s.state and user_state and s.state.lower() != user_state.lower():
                    continue

                # ── 1. Rule Engine Evaluation ─────────────────────────────────
                eval_res = eng.evaluate_scheme_instance(s, profile)

                # Base Rule Score (Max 50 points)
                rule_score = 0.0
                tags = []

                if eval_res.status == "eligible":
                    rule_score = 50.0
                    tags.append("100% Eligible")
                elif eval_res.status == "unmapped_criteria":
                    rule_score = 40.0
                    tags.append("Conditionally Eligible (Manual Review)")
                elif eval_res.status == "incomplete_profile":
                    # Partial score proportional to passed vs total criteria
                    total_crit = len(eval_res.passed_criteria) + len(eval_res.missing_criteria)
                    ratio = len(eval_res.passed_criteria) / max(total_crit, 1)
                    rule_score = 25.0 * ratio
                    tags.append(f"Incomplete ({len(eval_res.missing_criteria)} details missing)")
                else:  # Ineligible
                    rule_score = 0.0
                    tags.append("Ineligible Criteria")

                # ── 2. Benefit Value & Type Score (Max 25 points) ─────────────
                benefit_score = 10.0  # Base
                b_info = s.benefits or {}
                b_type = b_info.get("type", "unknown").lower()
                b_amt = b_info.get("amount") or ""

                if b_type in ("cash_transfer", "pension", "scholarship"):
                    benefit_score += 10.0
                    tags.append("Direct Cash/Benefit")
                elif b_type in ("loan", "subsidy", "insurance_coverage"):
                    benefit_score += 7.0
                    tags.append("Financial Subsidies")

                if any(w in str(b_amt).lower() for w in ["lakh", "000", "crore", "₹"]):
                    benefit_score += 5.0

                benefit_score = min(benefit_score, 25.0)

                # ── 3. Semantic / Query Relevance Score (Max 25 points) ───────
                semantic_raw, excerpt = rag_map.get(s.scheme_id, (0.0, ""))
                semantic_score = min(semantic_raw * 25.0, 25.0)

                if semantic_score > 12.0:
                    tags.append("High Context Relevance")

                # ── Final Weighted Score (0 to 100) ───────────────────────────
                final_score = round(rule_score + benefit_score + semantic_score, 1)

                b_summary = f"{b_type.replace('_', ' ').title()}: {b_amt}" if b_amt else b_type.replace('_', ' ').title()
                excerpts = [excerpt[:300]] if excerpt else []

                app_info = s.application or {}
                portal = app_info.get("portal") or (
                    s.source_urls[0] if s.source_urls and isinstance(s.source_urls, list) else None
                )

                recommendations.append(SchemeRecommendation(
                    scheme_id=s.scheme_id,
                    scheme_name=s.scheme_name,
                    category=s.category or "General",
                    level=s.level or "Central",
                    state=s.state,
                    eligibility_status=eval_res.status,
                    final_score=final_score,
                    passed_criteria_count=len(eval_res.passed_criteria),
                    failed_criteria_count=len(eval_res.failed_criteria),
                    missing_criteria_count=len(eval_res.missing_criteria),
                    benefit_summary=b_summary,
                    semantic_relevance_score=round(semantic_raw, 2),
                    reasoning_tags=tags,
                    top_excerpts=excerpts,
                    benefit_type=b_type.replace('_', ' ').title() if b_type else None,
                    benefit_amount=str(b_amt) if b_amt else None,
                    benefit_period=detect_benefit_period(b_info),
                    official_portal=portal
                ))

            # Sort: Eligible first, then descending by final score
            recommendations.sort(
                key=lambda x: (
                    1 if x.eligibility_status in ("eligible", "unmapped_criteria") else (0 if x.eligibility_status == "incomplete_profile" else -1),
                    x.final_score
                ),
                reverse=True
            )

            return recommendations[:top_k]

        finally:
            if close_at_end:
                db.close()
