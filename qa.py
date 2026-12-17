"""
Module 8: Document-Specific Q&A (qa.py)
Enables scoped question answering strictly within a selected scheme's
official guidelines, rules, benefits, documents, and application processes.

Public Components:
- SchemeQARequest, SchemeQAResponse
- SchemeQAEngine
- answer_scheme_question() convenience function
"""

import re
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field

from database import SessionLocal
from models import Scheme
from retriever import HybridRetriever, RetrievalResult
from extractor import detect_language
from translator import global_translator
from generator import (
    clean_document_list,
    format_currency_amount,
    CitationGuardrailMapper,
    GUARDRAIL_FALLBACK_TEXT,
    GUARDRAIL_LOCALIZED,
    SECTION_HEADERS
)


class SchemeQARequest(BaseModel):
    scheme_id: str
    question: str
    language: Optional[str] = "English"


class SchemeQAResponse(BaseModel):
    scheme_id: str
    scheme_name: str
    question: str
    answer: str
    confidence_score: float
    relevant_section: Optional[str] = None
    excerpts: List[str] = Field(default_factory=list)
    citations: List[str] = Field(default_factory=list)
    guardrail_notice: Optional[str] = None


class SchemeQAEngine:
    """Scoped Q&A Engine that restricts search strictly to a target scheme document."""

    def __init__(self, retriever: Optional[HybridRetriever] = None):
        self.retriever = retriever or HybridRetriever()

    def answer_question(
        self,
        scheme_id: str,
        question: str,
        language: str = "English",
        db_session=None
    ) -> SchemeQAResponse:
        """
        Answer questions strictly grounded in the official scheme documentation.
        If information is ungrounded or absent, triggers the fallback guardrail.
        """
        db = db_session or SessionLocal()
        close_at_end = db_session is None

        try:
            scheme = db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()

            # Automatic Conversational Language Mirroring:
            # If citizen typed query in a regional script or language, detect and mirror it
            detected_q_lang = detect_language(question)
            if language and language not in ("English", "Auto", None):
                target_lang = language
            elif detected_q_lang and detected_q_lang != "English":
                target_lang = detected_q_lang
            else:
                target_lang = language or "English"

            fallback_msg = CitationGuardrailMapper.get_guardrail_notice(target_lang)

            if not scheme:
                return SchemeQAResponse(
                    scheme_id=scheme_id,
                    scheme_name=f"Scheme {scheme_id}",
                    question=question,
                    answer=f"{fallback_msg}: Scheme '{scheme_id}' was not found in the official registry.",
                    confidence_score=0.0,
                    guardrail_notice=fallback_msg
                )

            citations = CitationGuardrailMapper.map_citations(scheme)
            q_lower = question.lower()

            # 1. Scoped RAG search restricted exclusively to this scheme
            scoped_results = self.retriever.retrieve(
                query=question,
                scheme_id_filter=scheme_id,
                top_k=3
            )

            # Check if query terms have any grounding in scheme
            scheme_evidence = [
                scheme.scheme_name,
                scheme.eligibility_notes or "",
                str(scheme.benefits or {}),
                " ".join(scheme.documents_required or []),
                str(scheme.application or {})
            ]
            if scoped_results:
                scheme_evidence.extend([r.chunk.text for r in scoped_results])
            is_grounded = CitationGuardrailMapper.verify_groundedness(question, scheme_evidence)

            # Strict guardrails for ambiguous, too short, or out-of-scope queries
            if len(question.strip()) < 4:
                is_grounded = False
            elif scoped_results and scoped_results[0].rerank_score < 0.15 and not any(k in q_lower for k in [
                "benefit", "amount", "money", "document", "apply", "eligible", "eligibility",
                "सहायता", "लाभ", "दस्तावेज", "आवेदन", "पात्रता", "உதவி", "நன்மை", "ஆவணங்கள்", "விண்ணப்பம்"
            ]):
                is_grounded = False

            # If ungrounded, ambiguous, or zero scoped chunks
            if not is_grounded or not scoped_results:
                if target_lang == "English":
                    fallback_answer = f"{fallback_msg}. The official guidelines for {scheme.scheme_name} do not contain verified details answering this specific query."
                else:
                    fallback_answer = f"{fallback_msg}। {scheme.scheme_name} के आधिकारिक दिशानिर्देशों में इस प्रश्न का कोई सत्यापित विवरण नहीं है।"
                    fallback_answer = global_translator.translate_text(fallback_answer, target_lang)

                return SchemeQAResponse(
                    scheme_id=scheme.scheme_id,
                    scheme_name=scheme.scheme_name,
                    question=question,
                    answer=fallback_answer,
                    confidence_score=0.1,
                    citations=citations[:2],
                    guardrail_notice=fallback_msg
                )

            top_result = scoped_results[0]
            confidence = min(round(top_result.rerank_score, 2), 1.0)
            excerpts = [r.chunk.text for r in scoped_results]
            section = top_result.chunk.section

            # 2. Extract targeted grounded answer based on query intent & section
            answer = ""
            guardrail_notice = None

            # Intent A: Benefits & Financial Assistance
            if any(k in q_lower for k in [
                "benefit", "amount", "money", "rupees", "kitna", "paisa", "financial",
                "सहायता", "लाभ", "राशि",
                "ரூபாய்", "உதவி", "நிதி", "தொகை",
                "টাকা", "সুবিধা", "অনুদান",
                "రూపాయలు", "సహాయం", "మొత్తం",
                "લાભ", "સહાય", "રકમ",
                "ਲਾਭ", "ਸਹਾਇਤਾ", "ਰਕਮ",
                "ನೆರವು", "ಮೊತ್ತ",
                "ആനുകൂല്യം", "സഹായം",
                "ସହାୟତା", "ରାଶି"
            ]):
                b_info = scheme.benefits or {}
                b_type = b_info.get("type", "benefit").replace("_", " ").title()
                b_amt = b_info.get("amount") or ""
                b_details = b_info.get("details") or []
                details_str = " ".join(b_details) if b_details else ""

                if b_amt or details_str:
                    if target_lang == "English":
                        answer = f"**Benefit ({b_type}):** {b_amt}. {details_str}".strip()
                    elif target_lang == "Hindi":
                        answer = f"**योजना लाभ ({b_type}):** {b_amt}। {details_str}".strip()
                    elif target_lang == "Tamil":
                        answer = f"**திட்ட நன்மை ({b_type}):** {b_amt}. {details_str}".strip()
                    elif target_lang == "Bengali":
                        answer = f"**প্রকল্পের সুবিধা ({b_type}):** {b_amt}। {details_str}".strip()
                    elif target_lang == "Telugu":
                        answer = f"**పథకం ప్రయోజనం ({b_type}):** {b_amt}. {details_str}".strip()
                    elif target_lang == "Marathi":
                        answer = f"**योजनेचे लाभ ({b_type}):** {b_amt}। {details_str}".strip()
                    else:
                        answer = f"**Benefit ({b_type}):** {b_amt}. {details_str}".strip()
                        answer = global_translator.translate_text(answer, target_lang)
                else:
                    answer = f"{scheme.scheme_name} provides {b_type} assistance. {top_result.chunk.text}"
                    if target_lang != "English":
                        answer = global_translator.translate_text(answer, target_lang)

            # Intent B: Documents Required
            elif any(k in q_lower for k in ["document", "paper", "proof", "aadhaar", "praman", "दस्तावेज", "कागजात", "சான்றிதழ்", "কাগজ"]):
                cleaned_docs = clean_document_list(scheme.documents_required or [])
                headers = SECTION_HEADERS.get(target_lang, SECTION_HEADERS["English"])
                doc_title = headers.get("documents", "Required Documents")
                if cleaned_docs:
                    answer = f"**{doc_title} ({scheme.scheme_name}):**\n" + "\n".join(f"{i}. {d}" for i, d in enumerate(cleaned_docs, 1))
                else:
                    answer = f"**{doc_title}:** {fallback_msg}. Please check the official portal."
                    guardrail_notice = fallback_msg

            # Intent C: Application Process & Official Portal
            elif any(k in q_lower for k in ["apply", "portal", "website", "online", "link", "form", "आवेदन", "பதிவு", "আবেদন"]):
                app_info = scheme.application or {}
                mode = app_info.get("mode", "offline").title()
                portal = app_info.get("portal") or (citations[0] if citations else "Offline")
                steps = app_info.get("steps") or []
                headers = SECTION_HEADERS.get(target_lang, SECTION_HEADERS["English"])
                app_steps_title = headers.get("application_steps", "Application Process")
                portal_title = headers.get("official_sources", "Official Portal")
                steps_str = "\n".join(f"- {s}" for s in steps) if steps else f"Submit your application through the official portal: {portal}"
                answer = f"**{app_steps_title}:** {mode}\n**{portal_title}:** {portal}\n\n**Steps:**\n{steps_str}"
                if target_lang != "English":
                    answer = global_translator.translate_text(answer, target_lang)

            # Intent D: Eligibility Criteria (Age, Income, Occupation)
            elif any(k in q_lower for k in ["eligible", "eligibility", "age", "income", "who can", "पात्रता", "उम्र", "आय", "தகுதி", "যোগ্য"]):
                rules_summary = []
                for r in scheme.rules:
                    if r.field != "unmapped":
                        rules_summary.append(f"- {r.field.replace('_', ' ').title()}: {r.operator} {r.required_value}")
                
                rules_text = "\n".join(rules_summary) if rules_summary else top_result.chunk.text
                headers = SECTION_HEADERS.get(target_lang, SECTION_HEADERS["English"])
                qual_title = headers.get("why_qualify", "Eligibility Guidelines")
                answer = f"**{qual_title} ({scheme.scheme_name}):**\n{rules_text}"
                if target_lang != "English":
                    answer = global_translator.translate_text(answer, target_lang)

            # General Grounded Response from Scoped Chunk
            else:
                answer = f"According to official guidelines for **{scheme.scheme_name}** ({section.title()} section):\n{top_result.chunk.text}"
                if target_lang != "English":
                    answer = global_translator.translate_text(answer, target_lang)

            # Multilingual Localization header prefix if non-English
            if target_lang != "English":
                answer = f"**{scheme.scheme_name}**\n\n{answer}"

            return SchemeQAResponse(
                scheme_id=scheme.scheme_id,
                scheme_name=scheme.scheme_name,
                question=question,
                answer=answer,
                confidence_score=confidence,
                relevant_section=section,
                excerpts=[e[:250] + "..." if len(e) > 250 else e for e in excerpts[:2]],
                citations=citations[:3],
                guardrail_notice=guardrail_notice
            )

        finally:
            if close_at_end:
                db.close()


def answer_scheme_question(
    scheme_id: str,
    question: str,
    language: str = "English",
    db_session=None
) -> SchemeQAResponse:
    """Convenience function for document-specific Q&A."""
    engine = SchemeQAEngine()
    return engine.answer_question(scheme_id, question, language, db_session)
