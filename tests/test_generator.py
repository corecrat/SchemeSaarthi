"""
Automated unit tests for SchemeSaarthi AI Module 7:
Generation & Explanation Layer (generator.py)
Tests:
- "Why Eligible / Why Not" criterion-by-criterion explanation generation
- Multilingual explanation formatting (Hindi, Tamil, Bengali, Telugu, Marathi, Hinglish, English)
- Scheme comparison table generator
- Application guidance generator with document cleaning and portal links
- Fallback guardrail activation for missing source evidence
"""

import unittest
from database import SessionLocal
from generator import (
    explain_why_eligible_or_not,
    ExplanationGenerator,
    SchemeComparisonGenerator,
    ApplicationGuidanceGenerator,
    CitationGuardrailMapper,
    clean_document_list,
    format_currency_amount,
    GUARDRAIL_FALLBACK_TEXT,
    SECTION_HEADERS,
    SchemeEligibilityExplanation,
    SchemeComparisonView,
    ApplicationGuidance
)
from engine import RuleEngine
from models import Scheme


class TestModule7Generator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.db = SessionLocal()

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_01_explain_why_eligible_pm_kisan(self):
        """Evaluate and explain an eligible farmer profile for PM-KISAN (AFW-001)."""
        farmer_profile = {
            "citizenship": True,
            "occupation": "farmer",
            "land_ownership": True,
            "is_institutional_landholder": False,
            "holds_constitutional_or_elected_post": False,
            "is_govt_employee_or_pensioner": False,
            "monthly_pension_amount": 0,
            "is_income_tax_payer": False,
            "is_registered_professional": False,
            "is_nri": False
        }

        explanation = explain_why_eligible_or_not("AFW-001", farmer_profile, language="English", db_session=self.db)
        
        self.assertIsInstance(explanation, SchemeEligibilityExplanation)
        self.assertEqual(explanation.scheme_id, "AFW-001")
        self.assertEqual(explanation.overall_status, "eligible")
        self.assertGreater(len(explanation.passed_criteria), 0)
        self.assertEqual(len(explanation.failed_criteria), 0)
        
        # Verify explanation text details
        first_pass = explanation.passed_criteria[0]
        self.assertTrue(len(first_pass.criterion_name) > 0)
        self.assertIn("meets requirement", first_pass.explanation)
        self.assertGreater(len(explanation.source_citations), 0)
        self.assertIn("Why You Qualify", explanation.formatted_response)

    def test_02_explain_why_ineligible_high_income_nmmss(self):
        """ES-001 (NMMSS) has annual_income <= 350000. Profile with 500,000 should fail."""
        high_income_student = {
            "annual_income": 500000.0,
            "student_status": True,
            "class_level": 8
        }

        explanation = explain_why_eligible_or_not("ES-001", high_income_student, language="English", db_session=self.db)
        
        self.assertEqual(explanation.scheme_id, "ES-001")
        self.assertEqual(explanation.overall_status, "ineligible")
        self.assertGreater(len(explanation.failed_criteria), 0)

        income_fail = next((f for f in explanation.failed_criteria if "income" in f.field), None)
        self.assertIsNotNone(income_fail, "Should have failed on annual income")
        self.assertIn("does not meet requirement", income_fail.explanation)
        self.assertIn("Why You Do Not Qualify", explanation.formatted_response)

    def test_03_explain_incomplete_profile_missing_criteria(self):
        """Profile with missing fields should explain which information is required."""
        sparse_profile = {
            "age": 22
        }

        explanation = explain_why_eligible_or_not("AFW-001", sparse_profile, language="English", db_session=self.db)
        self.assertEqual(explanation.overall_status, "incomplete_profile")
        self.assertGreater(len(explanation.missing_criteria), 0)

        missing_item = explanation.missing_criteria[0]
        self.assertEqual(missing_item.status, "missing")
        self.assertIn("Not specified in profile", missing_item.explanation)
        self.assertIn("Missing Information Needed", explanation.formatted_response)

    def test_04_multilingual_explanation_formatting(self):
        """Verify explanation generates native headers and field translations in Hindi and Tamil."""
        profile = {
            "annual_income": 200000.0,
            "student_status": True
        }

        # Hindi explanation
        hi_exp = explain_why_eligible_or_not("ES-001", profile, language="Hindi", db_session=self.db)
        self.assertEqual(hi_exp.language, "Hindi")
        self.assertIn("आप क्यों पात्र हैं", hi_exp.formatted_response)
        self.assertTrue(any("वार्षिक पारिवारिक आय" in p.criterion_name for p in hi_exp.passed_criteria))

        # Tamil explanation
        ta_exp = explain_why_eligible_or_not("ES-001", profile, language="Tamil", db_session=self.db)
        self.assertEqual(ta_exp.language, "Tamil")
        self.assertIn("நீங்கள் தகுதி பெறுவதற்கான காரணம்", ta_exp.formatted_response)
        self.assertTrue(any("குடும்ப ஆண்டு வருமானம்" in p.criterion_name for p in ta_exp.passed_criteria))

        # Bengali explanation
        bn_exp = explain_why_eligible_or_not("ES-001", profile, language="Bengali", db_session=self.db)
        self.assertEqual(bn_exp.language, "Bengali")
        self.assertIn("আপনি কেন যোগ্য", bn_exp.formatted_response)
        self.assertTrue(any("পারিবারিক বার্ষিক আয়" in p.criterion_name for p in bn_exp.passed_criteria))

        # Telugu explanation
        te_exp = explain_why_eligible_or_not("ES-001", profile, language="Telugu", db_session=self.db)
        self.assertEqual(te_exp.language, "Telugu")
        self.assertIn("మీరు ఎందుకు అర్హులు", te_exp.formatted_response)
        self.assertTrue(any("వార్షిక కుటుంబ ఆదాయం" in p.criterion_name for p in te_exp.passed_criteria))

        # Marathi explanation
        mr_exp = explain_why_eligible_or_not("ES-001", profile, language="Marathi", db_session=self.db)
        self.assertEqual(mr_exp.language, "Marathi")
        self.assertIn("तुम्ही का पात्र आहात", mr_exp.formatted_response)
        self.assertTrue(any("वार्षिक कौटुंबिक उत्पन्न" in p.criterion_name for p in mr_exp.passed_criteria))

        # Hinglish explanation
        hi_en_exp = explain_why_eligible_or_not("ES-001", profile, language="Hinglish", db_session=self.db)
        self.assertEqual(hi_en_exp.language, "Hinglish")
        self.assertIn("Aap kyu eligible hain", hi_en_exp.formatted_response)
        self.assertTrue(any("Annual Family Income" in p.criterion_name for p in hi_en_exp.passed_criteria))

    def test_05_scheme_comparison_generator(self):
        """Compare multiple schemes side-by-side in structured schema and markdown table."""
        view = SchemeComparisonGenerator.compare_schemes(["AFW-001", "ES-001"], db_session=self.db, language="English")
        
        self.assertIsInstance(view, SchemeComparisonView)
        self.assertEqual(len(view.schemes), 2)
        
        scheme_ids = [s.scheme_id for s in view.schemes]
        self.assertIn("AFW-001", scheme_ids)
        self.assertIn("ES-001", scheme_ids)

        # Check markdown table
        md = view.comparison_table_markdown
        self.assertIn("| Feature |", md)
        self.assertIn("Category", md)
        self.assertIn("Benefit Amount", md)
        self.assertIn("Application Mode", md)
        self.assertIn("Official Portal", md)

    def test_06_application_guidance_and_clean_documents(self):
        """Verify application guidance cleans duplicate document numbers and extracts portal links."""
        raw_docs = ["1. Aadhaar Card.", "1. Landholding papers.", "2. Landholding papers.", "3. Savings Bank Account."]
        cleaned = clean_document_list(raw_docs)
        
        # Should deduplicate and remove leading numbering
        self.assertEqual(cleaned, ["Aadhaar Card", "Landholding papers", "Savings Bank Account"])

        guidance = ApplicationGuidanceGenerator.generate_guidance("AFW-001", db_session=self.db, language="English")
        self.assertIsInstance(guidance, ApplicationGuidance)
        self.assertEqual(guidance.scheme_id, "AFW-001")
        self.assertGreater(len(guidance.documents_required), 0)
        self.assertGreater(len(guidance.steps), 0)
        self.assertIsNotNone(guidance.portal_url)
        self.assertIn("Application Mode", guidance.formatted_guide)
        self.assertIn("Required Documents", guidance.formatted_guide)

    def test_07_fallback_guardrail_activation(self):
        """Verify that missing official evidence triggers the fallback guardrail message."""
        notice_en = CitationGuardrailMapper.get_guardrail_notice("English")
        self.assertEqual(notice_en, GUARDRAIL_FALLBACK_TEXT)

        notice_hi = CitationGuardrailMapper.get_guardrail_notice("Hindi")
        self.assertIn("आधिकारिक", notice_hi)

        # Non-existent scheme guidance triggers fallback
        fake_guidance = ApplicationGuidanceGenerator.generate_guidance("FAKE-999", db_session=self.db, language="English")
        self.assertEqual(fake_guidance.guardrail_notice, GUARDRAIL_FALLBACK_TEXT)
        self.assertIn(GUARDRAIL_FALLBACK_TEXT, fake_guidance.formatted_guide)

    def test_08_currency_formatting(self):
        """Verify Indian currency formatting for amounts."""
        self.assertEqual(format_currency_amount(350000), "₹3.50 Lakh")
        self.assertEqual(format_currency_amount(10000000), "₹1.00 Crore")
        self.assertEqual(format_currency_amount(6000), "₹6,000")

    def test_09_claim_groundedness_check(self):
        """Verify evidence verification correctly distinguishes grounded claims from ungrounded ones."""
        evidence = [
            "All landholding farmers families which have cultivable land holding in their names are eligible.",
            "Financial Assistance: An amount of Rs 6,000 per year in 3 equal installments of Rs 2,000."
        ]
        # Grounded claim
        self.assertTrue(CitationGuardrailMapper.verify_groundedness("cultivable land holding farmer", evidence))
        # Grounded claim with benefit
        self.assertTrue(CitationGuardrailMapper.verify_groundedness("financial assistance installments", evidence))
        # Ungrounded claim
        self.assertFalse(CitationGuardrailMapper.verify_groundedness("cryptocurrency mining hardware reimbursement", evidence))


if __name__ == "__main__":
    unittest.main()
