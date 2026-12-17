"""
Module 9: FastAPI Backend Layer (main.py)
Exposes production-ready REST API endpoints for SchemeSaarthi AI:
- POST /profile/extract: Universal multilingual citizen profile extraction
- POST /recommend: Rule + RAG hybrid recommendation across 114 schemes
- POST /eligibility/check: Granular 'Why Eligible / Why Not' explanation breakdown
- POST /compare: Side-by-side scheme comparison
- POST /scheme/{scheme_id}/qa: Scoped document-specific Q&A with citations & guardrails
- GET /scheme/{scheme_id}/guidance: Step-by-step application guidance and documents
- GET /scheme/{scheme_id}: Full scheme metadata for the in-app detail view
- GET /health: Service health and indexed scheme metrics
"""

from typing import List, Dict, Any, Optional
from pathlib import Path
from contextlib import asynccontextmanager
from fastapi import FastAPI, Depends, HTTPException, Query, Path as FastApiPath
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from database import SessionLocal
from models import Scheme, EligibilityRuleModel
from extractor import extract_user_profile, ProfileExtractionResult
from ranker import RecommendationRanker, SchemeRecommendation
from retriever import HybridRetriever
from generator import (
    explain_why_eligible_or_not,
    SchemeEligibilityExplanation,
    SchemeComparisonGenerator,
    SchemeComparisonView,
    ApplicationGuidanceGenerator,
    ApplicationGuidance,
    clean_document_list
)
from qa import SchemeQAEngine, SchemeQAResponse, SchemeQARequest
from translator import global_translator


# ── Dependency Injection & Singletons ─────────────────────────────────────────
global_retriever: Optional[HybridRetriever] = None
global_ranker: Optional[RecommendationRanker] = None
global_qa_engine: Optional[SchemeQAEngine] = None


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Load FAISS index and ranking engines once at startup."""
    global global_retriever, global_ranker, global_qa_engine
    global_retriever = HybridRetriever()
    global_ranker = RecommendationRanker(retriever=global_retriever)
    global_qa_engine = SchemeQAEngine(retriever=global_retriever)
    yield


app = FastAPI(
    title="SchemeSaarthi AI Backend API",
    description="Multilingual Citizen Welfare Discovery & Deterministic Rule Engine API",
    version="1.0.0",
    lifespan=lifespan
)

# Enable CORS for frontend integration
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

STATIC_DIR = Path(__file__).resolve().parent / "static"
STATIC_DIR.mkdir(parents=True, exist_ok=True)
app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")


@app.get("/app", response_class=FileResponse, tags=["Frontend"])
def serve_ui():
    """Serves the SchemeSaarthi AI single-page application interface."""
    index_file = STATIC_DIR / "index.html"
    if not index_file.exists():
        raise HTTPException(status_code=404, detail="Frontend application not found.")
    return FileResponse(str(index_file))


def get_db():
    """Database session dependency."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_retriever() -> HybridRetriever:
    global global_retriever
    if global_retriever is None:
        global_retriever = HybridRetriever()
    return global_retriever


def get_ranker() -> RecommendationRanker:
    global global_ranker
    if global_ranker is None:
        global_ranker = RecommendationRanker(retriever=get_retriever())
    return global_ranker


def get_qa_engine() -> SchemeQAEngine:
    global global_qa_engine
    if global_qa_engine is None:
        global_qa_engine = SchemeQAEngine(retriever=get_retriever())
    return global_qa_engine


# ── Pydantic Request & Response Schemas ────────────────────────────────────────
MANDATORY_ATTRIBUTES = ["age", "state", "occupation", "annual_income"]


class ProfileExtractRequest(BaseModel):
    text: str = Field(..., description="Natural language citizen input in any Indian language or script")
    current_profile: Optional[Dict[str, Any]] = Field(default=None, description="Cumulative profile state from previous conversation turns")
    language: Optional[str] = Field(default=None, description="Optional target language override")


class RecommendRequest(BaseModel):
    profile: Optional[Dict[str, Any]] = Field(None, description="Structured user profile attributes")
    text: Optional[str] = Field(None, description="Optional raw text to extract profile from if profile is omitted")
    user_query: Optional[str] = Field(None, description="Optional search intent (e.g. 'scholarship for daughter')")
    top_k: int = Field(10, ge=1, le=50, description="Maximum recommendations to return")


class EligibilityCheckRequest(BaseModel):
    scheme_id: str = Field(..., description="Target scheme ID (e.g. 'AFW-001', 'ES-001')")
    profile: Dict[str, Any] = Field(..., description="User profile attributes")
    language: Optional[str] = Field("English", description="Target response language (English, Hindi, Tamil, etc.)")


class CompareRequest(BaseModel):
    scheme_ids: List[str] = Field(..., min_items=1, max_items=5, description="List of 2 to 5 scheme IDs to compare")
    language: Optional[str] = Field("English", description="Target comparison table language")


class QABody(BaseModel):
    question: str = Field(..., description="User query specifically regarding this scheme document")
    language: Optional[str] = Field("English", description="Preferred response language")


class TranslateRequest(BaseModel):
    text: Optional[str] = Field(None, description="Single text string to translate")
    texts: Optional[List[str]] = Field(None, description="Batch of text strings to translate")
    target_language: str = Field("English", description="Target language (e.g., Hindi, Tamil, Telugu, etc.)")


class TranslateResponse(BaseModel):
    target_language: str
    translated_text: Optional[str] = None
    translated_texts: Optional[List[str]] = None


# ── API Endpoints ─────────────────────────────────────────────────────────────

@app.get("/", tags=["System"])
@app.get("/health", tags=["System"])
def health_check(db: Session = Depends(get_db)):
    """Health check endpoint reporting database scheme metrics and RAG index status."""
    scheme_count = db.query(Scheme).count()
    rule_count = db.query(EligibilityRuleModel).count()
    retriever = get_retriever()
    return {
        "status": "healthy",
        "service": "SchemeSaarthi AI",
        "version": "1.0.0",
        "database_schemes_count": scheme_count,
        "active_rules_count": rule_count,
        "indexed_chunks_count": len(retriever.chunks) if retriever else 0
    }


@app.post("/profile/extract", response_model=ProfileExtractionResult, tags=["Profile"])
def extract_profile(payload: ProfileExtractRequest):
    """
    Extracts structured citizen attributes (age, state, occupation, income, etc.)
    from raw text in any Indian language with automatic multi-turn session state merge,
    priority-ordered missing fields, and conversational next_prompt follow-up.
    """
    if not payload.text or not payload.text.strip():
        raise HTTPException(status_code=400, detail="Input text cannot be empty.")
    
    return extract_user_profile(
        user_text=payload.text,
        current_profile=payload.current_profile,
        mandatory_fields=MANDATORY_ATTRIBUTES,
        target_language=payload.language
    )


@app.post("/recommend", response_model=List[SchemeRecommendation], tags=["Recommendation"])
def recommend_schemes(
    payload: RecommendRequest,
    db: Session = Depends(get_db),
    ranker: RecommendationRanker = Depends(get_ranker)
):
    """
    Evaluates citizen profile against all database schemes using the Module 2 Rule Engine
    and Module 5 Hybrid RAG retriever to return sorted recommendations with explainability tags.
    """
    profile = payload.profile
    if not profile and payload.text:
        extracted = extract_user_profile(payload.text)
        profile = extracted.normalized_profile

    if not profile:
        raise HTTPException(
            status_code=400,
            detail="Either 'profile' dict or 'text' string must be provided for recommendation."
        )

    recommendations = ranker.rank_schemes(
        profile=profile,
        user_query=payload.user_query or payload.text,
        db_session=db,
        top_k=payload.top_k
    )
    return recommendations


@app.post("/eligibility/check", response_model=SchemeEligibilityExplanation, tags=["Eligibility"])
def check_eligibility(
    payload: EligibilityCheckRequest,
    db: Session = Depends(get_db)
):
    """
    Performs a deterministic criterion-by-criterion eligibility evaluation of a specific scheme
    and generates a detailed 'Why Eligible / Why Not' explanation with source citations.
    """
    scheme = db.query(Scheme).filter(Scheme.scheme_id == payload.scheme_id).first()
    if not scheme:
        raise HTTPException(
            status_code=404,
            detail=f"Scheme '{payload.scheme_id}' not found in database."
        )

    return explain_why_eligible_or_not(
        scheme_id=payload.scheme_id,
        profile=payload.profile,
        language=payload.language or "English",
        db_session=db
    )


@app.post("/compare", response_model=SchemeComparisonView, tags=["Comparison"])
def compare_schemes_endpoint(
    payload: CompareRequest,
    db: Session = Depends(get_db)
):
    """
    Generates a side-by-side comparative matrix and markdown table for multiple selected schemes.
    """
    return SchemeComparisonGenerator.compare_schemes(
        scheme_ids=payload.scheme_ids,
        db_session=db,
        language=payload.language or "English"
    )


@app.post("/scheme/{scheme_id}/qa", response_model=SchemeQAResponse, tags=["Document Q&A"])
def scheme_qa_endpoint(
    scheme_id: str = FastApiPath(..., description="Target scheme ID"),
    payload: QABody = ...,
    db: Session = Depends(get_db),
    qa_engine: SchemeQAEngine = Depends(get_qa_engine)
):
    """
    Scoped document-specific Q&A: Restricts search strictly to official guidelines
    and details of the specified scheme ID with fallback guardrails for ungrounded claims.
    """
    return qa_engine.answer_question(
        scheme_id=scheme_id,
        question=payload.question,
        language=payload.language or "English",
        db_session=db
    )


@app.get("/scheme/{scheme_id}/guidance", response_model=ApplicationGuidance, tags=["Guidance"])
def scheme_guidance_endpoint(
    scheme_id: str = FastApiPath(..., description="Target scheme ID"),
    language: Optional[str] = Query("English", description="Language of response"),
    db: Session = Depends(get_db)
):
    """
    Returns step-by-step application guidance, required documents, and official portal links.
    """
    scheme = db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()
    if not scheme:
        raise HTTPException(
            status_code=404,
            detail=f"Scheme '{scheme_id}' not found in database."
        )

    return ApplicationGuidanceGenerator.generate_guidance(
        scheme_id=scheme_id,
        db_session=db,
        language=language
    )


@app.get("/scheme/{scheme_id}", tags=["Schemes"])
def scheme_detail_endpoint(
    scheme_id: str = FastApiPath(..., description="Target scheme ID"),
    db: Session = Depends(get_db)
):
    """
    Returns full scheme metadata (benefit breakdown, documents, application mode,
    official portal, source URLs) for the in-app Scheme Detail view.
    """
    scheme = db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()
    if not scheme:
        raise HTTPException(
            status_code=404,
            detail=f"Scheme '{scheme_id}' not found in database."
        )

    benefits = scheme.benefits or {}
    application = scheme.application or {}
    source_urls = scheme.source_urls if isinstance(scheme.source_urls, list) else []
    portal = application.get("portal") or (source_urls[0] if source_urls else None)

    raw_details = benefits.get("details") or []
    if isinstance(raw_details, str):
        raw_details = [raw_details]
    benefit_details = [
        d.strip().lstrip("-•* ").strip()
        for d in raw_details
        if isinstance(d, str) and d.strip()
    ]

    return {
        "scheme_id": scheme.scheme_id,
        "scheme_name": scheme.scheme_name,
        "category": scheme.category or "General",
        "level": scheme.level or "Central",
        "state": scheme.state,
        "benefit_type": (benefits.get("type") or "general").replace("_", " ").title(),
        "benefit_amount": benefits.get("amount"),
        "benefit_disbursal": benefits.get("disbursal"),
        "benefit_details": benefit_details,
        "documents_required": clean_document_list(scheme.documents_required or []),
        "application_mode": (application.get("mode") or "offline").title(),
        "official_portal": portal,
        "source_urls": source_urls,
        "eligibility_notes": scheme.eligibility_notes,
        "last_verified": scheme.last_verified,
        "rules_count": len(scheme.rules or [])
    }


@app.get("/schemes", tags=["Schemes"])
def list_schemes(db: Session = Depends(get_db)):
    """
    Returns a catalog of indexed schemes for UI selectors, filters, and dropdowns.
    """
    schemes = db.query(Scheme).order_by(Scheme.scheme_id).all()
    return [
        {
            "scheme_id": s.scheme_id,
            "scheme_name": s.scheme_name,
            "category": s.category or "General",
            "level": s.level or "Central",
            "state": s.state,
            "tier": s.tier,
            "status": s.status
        }
        for s in schemes
    ]


@app.post("/translate", response_model=TranslateResponse, tags=["Translation"])
def translate_endpoint(payload: TranslateRequest):
    """
    Translates text or batches of UI strings and explanations into any regional Indian language.
    Leverages Gemini LLM when configured, with high-accuracy deterministic fallback dictionary.
    """
    if payload.text is not None:
        translated_single = global_translator.translate_text(payload.text, payload.target_language)
        return TranslateResponse(
            target_language=payload.target_language,
            translated_text=translated_single
        )
    elif payload.texts is not None:
        translated_batch = global_translator.translate_batch(payload.texts, payload.target_language)
        return TranslateResponse(
            target_language=payload.target_language,
            translated_texts=translated_batch
        )
    else:
        raise HTTPException(status_code=400, detail="Either 'text' or 'texts' must be provided.")


