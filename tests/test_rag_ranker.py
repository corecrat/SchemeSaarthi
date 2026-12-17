"""
Unit tests for SchemeSaarthi AI Modules 5 & 6:
- Module 5: Hybrid RAG Retrieval (FAISS vector search, keyword matching, metadata filters, reranker)
- Module 6: Recommendation and Ranking Engine (Rule engine integration, benefit valuation, explainability tags)
"""

import unittest
from retriever import HybridRetriever, RetrievalResult
from ranker import RecommendationRanker, SchemeRecommendation
from database import SessionLocal
from models import Scheme


class TestRAGAndRanker(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Initialize hybrid retriever and database session."""
        cls.retriever = HybridRetriever()
        cls.ranker = RecommendationRanker(retriever=cls.retriever)
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_01_retriever_chunking_and_faiss_index(self):
        """Verify that official scheme files are properly chunked and FAISS index is populated."""
        self.assertGreater(len(self.retriever.chunks), 200, "Should have created > 200 chunks across 114 schemes")
        self.assertIsNotNone(self.retriever.faiss_index, "FAISS index should be initialized")
        self.assertEqual(self.retriever.faiss_index.ntotal, len(self.retriever.chunks))

        # Check chunk structure
        sample_chunk = self.retriever.chunks[0]
        self.assertTrue(hasattr(sample_chunk, "scheme_id"))
        self.assertTrue(hasattr(sample_chunk, "section"))
        self.assertTrue(len(sample_chunk.text) > 0)

    def test_02_semantic_retrieval_scholarship(self):
        """Verify semantic retrieval returns relevant scholarship schemes for a student query."""
        results = self.retriever.retrieve(query="scholarship for school students financial support", top_k=5)
        self.assertGreater(len(results), 0, "Should return at least one result")
        
        top_result = results[0]
        self.assertIsInstance(top_result, RetrievalResult)
        self.assertGreater(top_result.rerank_score, 0.0)
        self.assertGreater(top_result.vector_score, 0.0)

        # Check if education / scholarship scheme is surfaced
        surfaced_schemes = [r.chunk.scheme_name.lower() + " " + r.chunk.text.lower() for r in results]
        found_relevant = any("scholarship" in s or "student" in s or "education" in s for s in surfaced_schemes)
        self.assertTrue(found_relevant, "Expected scholarship/education content in top results")

    def test_03_metadata_filtering_state_and_category(self):
        """Verify metadata filtering by state and category excludes mismatched schemes."""
        # 1. State filter: Tamil Nadu
        tn_results = self.retriever.retrieve(
            query="girl student financial assistance higher education",
            state_filter="Tamil Nadu",
            top_k=5
        )
        for r in tn_results:
            # Must be either Central (state is None) or Tamil Nadu
            if r.chunk.state is not None:
                self.assertEqual(r.chunk.state.lower(), "tamil nadu", f"Expected Tamil Nadu, got {r.chunk.state}")

        # 2. Category filter: Agriculture, Rural & Environment
        agri_results = self.retriever.retrieve(
            query="financial support subsidy",
            category_filter="Agriculture, Rural & Environment",
            top_k=5
        )
        for r in agri_results:
            self.assertEqual(r.chunk.category.lower(), "agriculture, rural & environment")

    def test_04_recommendation_ranking_eligible_farmer(self):
        """Verify ranking engine prioritizes eligible schemes for a farmer in Uttar Pradesh."""
        farmer_profile = {
            "age": 35,
            "gender": "male",
            "state": "Uttar Pradesh",
            "occupation": "farmer",
            "annual_income": 80000.0,
            "category": "General",
            "landholding_acres": 2.5
        }

        recs = self.ranker.rank_schemes(
            profile=farmer_profile,
            user_query="Kisan samman financial support for agriculture",
            db_session=self.db,
            top_k=5
        )

        self.assertGreater(len(recs), 0, "Should return scheme recommendations")
        top_rec = recs[0]
        self.assertIsInstance(top_rec, SchemeRecommendation)
        self.assertGreater(top_rec.final_score, 0.0)

        # Top recommendation should have reasoning tags
        self.assertIsInstance(top_rec.reasoning_tags, list)
        self.assertGreater(len(top_rec.reasoning_tags), 0)

        # Confirm eligible schemes rank higher than ineligible ones
        eligible_statuses = ("eligible", "unmapped_criteria", "incomplete_profile")
        self.assertIn(top_rec.eligibility_status, eligible_statuses)

    def test_05_state_isolation_in_ranker(self):
        """Ensure state-specific schemes from other states are excluded during ranking."""
        bihar_profile = {
            "age": 20,
            "gender": "female",
            "state": "Bihar",
            "occupation": "student",
            "annual_income": 50000.0
        }

        recs = self.ranker.rank_schemes(
            profile=bihar_profile,
            user_query="girl student scholarship",
            db_session=self.db,
            top_k=15
        )

        for rec in recs:
            if rec.state is not None:
                self.assertEqual(rec.state.lower(), "bihar", f"Found scheme from different state: {rec.state} for Bihar citizen")

    def test_06_ineligible_criteria_penalization(self):
        """Ensure schemes where profile fails criteria are ranked at the bottom."""
        high_income_profile = {
            "age": 30,
            "gender": "female",
            "state": "Delhi",
            "occupation": "software engineer",
            "annual_income": 5000000.0,  # 50 Lakhs (far exceeds BPL/income caps)
            "poverty_line_status": "APL"
        }

        recs = self.ranker.rank_schemes(
            profile=high_income_profile,
            user_query="pension and financial support",
            db_session=self.db,
            top_k=10
        )

        ineligible_recs = [r for r in recs if r.eligibility_status == "ineligible"]
        eligible_recs = [r for r in recs if r.eligibility_status in ("eligible", "unmapped_criteria")]

        if ineligible_recs and eligible_recs:
            avg_eligible_score = sum(r.final_score for r in eligible_recs) / len(eligible_recs)
            avg_ineligible_score = sum(r.final_score for r in ineligible_recs) / len(ineligible_recs)
            self.assertGreater(avg_eligible_score, avg_ineligible_score, "Eligible schemes must score higher than ineligible")


if __name__ == "__main__":
    unittest.main()
