"""
Module 5: Hybrid RAG Retrieval (retriever.py / rag.py)
Performs:
1. Document chunking of official scheme texts, eligibility criteria, benefits, and documents.
2. Semantic vector search using FAISS and TF-IDF / dense embeddings.
3. Metadata filtering dynamically by state, category, and scheme ID.
4. Hybrid scoring combining vector similarity, BM25 / token matching, and a cross-feature reranker.
"""

import json
import logging
import re
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
import numpy as np

try:
    import faiss
except ImportError:
    faiss = None

from sklearn.feature_extraction.text import TfidfVectorizer
from pydantic import BaseModel, Field

log = logging.getLogger("rag_retriever")

DATA_STRUCTURED_DIR = Path("data/structured")
CHUNKS_CACHE_DIR = Path("data/chunks")
FAISS_INDEX_PATH = CHUNKS_CACHE_DIR / "scheme_faiss.index"
CHUNKS_METADATA_PATH = CHUNKS_CACHE_DIR / "chunks_metadata.json"


class TextChunk(BaseModel):
    chunk_id: str
    scheme_id: str
    scheme_name: str
    category: str
    level: str
    state: Optional[str] = None
    section: str  # 'eligibility', 'benefits', 'documents', 'description'
    text: str
    metadata: Dict[str, Any] = Field(default_factory=dict)


class RetrievalResult(BaseModel):
    chunk: TextChunk
    vector_score: float
    keyword_score: float
    rerank_score: float
    combined_score: float
    reason: str


class HybridRetriever:
    """Hybrid RAG retriever combining FAISS vector search, metadata filters, and reranking."""

    def __init__(self, data_dir: Optional[Path] = None):
        self.data_dir = data_dir or DATA_STRUCTURED_DIR
        self.chunks: List[TextChunk] = []
        self.vectorizer: Optional[TfidfVectorizer] = None
        self.faiss_index = None
        self._build_or_load_index()

    def _chunk_scheme_file(self, file_path: Path) -> List[TextChunk]:
        """Extract clean chunks from a structured scheme JSON file."""
        try:
            data = json.loads(file_path.read_text(encoding="utf-8"))
        except Exception as e:
            log.warning("Could not read %s: %s", file_path, e)
            return []

        sid = data.get("scheme_id", file_path.stem)
        sname = data.get("scheme_name", sid)
        cat = data.get("category", "")
        level = data.get("level", "Central")
        state = data.get("state")

        chunks = []

        # 1. Eligibility Section
        elig_notes = data.get("eligibility_notes", "").strip()
        rules = data.get("eligibility_rules", [])
        rules_text = " ".join([f"{r.get('field')} {r.get('operator')} {r.get('value')}" for r in rules if isinstance(r, dict) and r.get('field') != 'unmapped'])
        
        full_elig = f"{sname}. Eligibility criteria: {elig_notes} {rules_text}".strip()
        if len(full_elig) > 20:
            chunks.append(TextChunk(
                chunk_id=f"{sid}_elig_0",
                scheme_id=sid,
                scheme_name=sname,
                category=cat,
                level=level,
                state=state,
                section="eligibility",
                text=full_elig[:800],
                metadata={"rules_count": len(rules)}
            ))

        # 2. Benefits Section
        benefits = data.get("benefits", {})
        b_type = benefits.get("type", "")
        b_amt = benefits.get("amount", "")
        b_details = " ".join(benefits.get("details", []))
        full_benefits = f"{sname}. Benefits ({b_type}): {b_amt}. {b_details}".strip()
        if len(full_benefits) > 20:
            chunks.append(TextChunk(
                chunk_id=f"{sid}_ben_0",
                scheme_id=sid,
                scheme_name=sname,
                category=cat,
                level=level,
                state=state,
                section="benefits",
                text=full_benefits[:800],
                metadata={"benefit_type": b_type, "amount": b_amt}
            ))

        # 3. Documents & Application Section
        docs = data.get("documents_required", [])
        app = data.get("application", {})
        full_docs = f"{sname}. Required documents: {', '.join(docs[:6])}. Application mode: {app.get('mode', 'offline')}.".strip()
        if len(full_docs) > 20:
            chunks.append(TextChunk(
                chunk_id=f"{sid}_docs_0",
                scheme_id=sid,
                scheme_name=sname,
                category=cat,
                level=level,
                state=state,
                section="documents",
                text=full_docs[:800],
                metadata={"documents_count": len(docs)}
            ))

        return chunks

    def _build_or_load_index(self):
        """Construct chunks from all structured JSON files and index with TF-IDF and FAISS."""
        CHUNKS_CACHE_DIR.mkdir(parents=True, exist_ok=True)

        self.chunks = []
        json_files = sorted(list(self.data_dir.glob("*.json")))
        for f in json_files:
            self.chunks.extend(self._chunk_scheme_file(f))

        if not self.chunks:
            log.warning("No chunks generated from %s", self.data_dir)
            return

        corpus = [f"{c.scheme_name} {c.category} {c.text}" for c in self.chunks]

        # Fit TF-IDF Vectorizer
        self.vectorizer = TfidfVectorizer(max_features=1024, stop_words="english", ngram_range=(1, 2))
        tfidf_matrix = self.vectorizer.fit_transform(corpus).toarray().astype("float32")

        # L2 normalize vectors for cosine similarity in FAISS Inner Product Index
        faiss.normalize_L2(tfidf_matrix)

        dim = tfidf_matrix.shape[1]
        self.faiss_index = faiss.IndexFlatIP(dim)
        self.faiss_index.add(tfidf_matrix)

        log.info("Built FAISS index over %d chunks across %d schemes (dim=%d)", len(self.chunks), len(json_files), dim)

    def retrieve(
        self,
        query: str,
        state_filter: Optional[str] = None,
        category_filter: Optional[str] = None,
        scheme_id_filter: Optional[str] = None,
        top_k: int = 5
    ) -> List[RetrievalResult]:
        """
        Hybrid search over scheme chunks:
        1. Query embedding + FAISS vector cosine search.
        2. Exact keyword / token overlap scoring.
        3. Dynamic metadata filtering (State, Category, Scheme ID).
        4. Cross-signal reranker.
        """
        if not self.chunks or self.faiss_index is None or self.vectorizer is None:
            return []

        # Vector search
        q_vec = self.vectorizer.transform([query]).toarray().astype("float32")
        faiss.normalize_L2(q_vec)
        
        # Retrieve candidate pool (full corpus if filtering by specific scheme, else top 50)
        pool_k = len(self.chunks) if scheme_id_filter else min(len(self.chunks), max(top_k * 5, 20))
        distances, indices = self.faiss_index.search(q_vec, pool_k)

        query_terms = set(re.findall(r"\w+", query.lower()))

        candidates = []
        for dist, idx in zip(distances[0], indices[0]):
            if idx < 0 or idx >= len(self.chunks):
                continue
            chunk = self.chunks[idx]

            # ── Metadata Filters ──────────────────────────────────────────────
            # State filter: keep Central schemes OR schemes matching specified state
            if state_filter:
                if chunk.state and chunk.state.lower() != state_filter.lower():
                    continue

            # Category filter: match if specified
            if category_filter:
                if chunk.category.lower() != category_filter.lower():
                    continue

            # Scheme ID filter: match if specified
            if scheme_id_filter:
                if chunk.scheme_id != scheme_id_filter:
                    continue

            # ── Keyword overlap score ─────────────────────────────────────────
            chunk_terms = set(re.findall(r"\w+", chunk.text.lower()))
            overlap = len(query_terms.intersection(chunk_terms))
            kw_score = min(overlap / max(len(query_terms), 1), 1.0)

            # ── Vector similarity score ───────────────────────────────────────
            vec_score = float(max(dist, 0.0))

            # ── Lightweight Reranker ──────────────────────────────────────────
            # Boost score if title or section directly answers query
            title_boost = 1.2 if any(t in chunk.scheme_name.lower() for t in query_terms if len(t) > 3) else 1.0
            rerank_score = (vec_score * 0.6 + kw_score * 0.4) * title_boost

            candidates.append(RetrievalResult(
                chunk=chunk,
                vector_score=vec_score,
                keyword_score=kw_score,
                rerank_score=rerank_score,
                combined_score=rerank_score,
                reason=f"Vector sim: {vec_score:.2f}, Keyword overlap: {kw_score:.2f}, Boost: {title_boost}x"
            ))

        # Sort by rerank score descending
        candidates.sort(key=lambda x: x.rerank_score, reverse=True)
        return candidates[:top_k]
