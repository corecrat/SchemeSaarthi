"""
Automated unit tests for SchemeSaarthi AI Modules 8 & 9:
FastAPI Backend Layer (main.py) & Document-Specific Q&A (qa.py).
Tests:
- GET /health: Health check, database schemes count, FAISS index metrics
- POST /profile/extract: Multilingual profile extraction & validation
- POST /recommend: Rule + RAG hybrid recommendations from profile or raw text
- POST /eligibility/check: Why eligible / why not criterion breakdown with citations
- POST /compare: Side-by-side scheme comparison
- POST /scheme/{id}/qa: Scoped document-specific Q&A & fallback guardrails
- GET /scheme/{id}/guidance: Step-by-step application guidance
"""

import unittest
from fastapi.testclient import TestClient
from main import app


class TestSchemeSaarthiAPI(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Create TestClient instance."""
        cls.client = TestClient(app)

    def test_01_health_check(self):
        """Verify service health and indexed metrics."""
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "healthy")
        self.assertEqual(data["service"], "SchemeSaarthi AI")
        self.assertGreaterEqual(data["database_schemes_count"], 114)
        self.assertGreaterEqual(data.get("active_rules_count", 0), 381)
        self.assertGreater(data["indexed_chunks_count"], 200)

    def test_02_profile_extract_endpoint(self):
        """Verify extraction from Hindi input."""
        payload = {
            "text": "मेरी उम्र 24 साल है और मैं उत्तर प्रदेश से हूं। मेरी वार्षिक आय 1.5 लाख रुपये है।"
        }
        response = self.client.post("/profile/extract", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["detected_language"], "Hindi")
        self.assertEqual(data["normalized_profile"].get("age"), 24)
        self.assertEqual(data["normalized_profile"].get("state"), "Uttar Pradesh")
        self.assertEqual(data["normalized_profile"].get("annual_income"), 150000.0)

        # Empty text error handling
        bad_resp = self.client.post("/profile/extract", json={"text": "   "})
        self.assertEqual(bad_resp.status_code, 400)

    def test_03_recommend_with_profile(self):
        """Verify recommendation endpoint returning scored schemes."""
        payload = {
            "profile": {
                "age": 35,
                "gender": "male",
                "state": "Uttar Pradesh",
                "occupation": "farmer",
                "annual_income": 90000.0
            },
            "user_query": "financial assistance for farming",
            "top_k": 5
        }
        response = self.client.post("/recommend", json=payload)
        self.assertEqual(response.status_code, 200)
        recs = response.json()
        self.assertIsInstance(recs, list)
        self.assertGreater(len(recs), 0)
        
        top = recs[0]
        self.assertIn("scheme_id", top)
        self.assertIn("final_score", top)
        self.assertIn("reasoning_tags", top)
        self.assertGreater(top["final_score"], 0)

    def test_04_recommend_with_raw_text(self):
        """Verify recommendation endpoint accepting free-text directly."""
        payload = {
            "text": "I am a 20 year old student from Tamil Nadu with annual income 80000 looking for scholarship",
            "top_k": 5
        }
        response = self.client.post("/recommend", json=payload)
        self.assertEqual(response.status_code, 200)
        recs = response.json()
        self.assertIsInstance(recs, list)
        self.assertGreater(len(recs), 0)

    def test_05_eligibility_check_endpoint(self):
        """Verify detailed criterion breakdown for a specific scheme."""
        payload = {
            "scheme_id": "AFW-001",
            "profile": {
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
            },
            "language": "English"
        }
        response = self.client.post("/eligibility/check", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["scheme_id"], "AFW-001")
        self.assertEqual(data["overall_status"], "eligible")
        self.assertGreater(len(data["passed_criteria"]), 0)
        self.assertIn("Why You Qualify", data["formatted_response"])

        # Test non-existent scheme
        bad_resp = self.client.post("/eligibility/check", json={"scheme_id": "NON-EXISTENT-999", "profile": {}})
        self.assertEqual(bad_resp.status_code, 404)

    def test_06_compare_schemes_endpoint(self):
        """Verify side-by-side comparative table endpoint."""
        payload = {
            "scheme_ids": ["AFW-001", "ES-001"],
            "language": "English"
        }
        response = self.client.post("/compare", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["schemes"]), 2)
        self.assertIn("comparison_table_markdown", data)
        self.assertIn("| Feature |", data["comparison_table_markdown"])

    def test_07_scheme_qa_grounded(self):
        """Verify scoped document-specific Q&A returns verified information."""
        payload = {
            "question": "What is the financial assistance amount under this scheme?",
            "language": "English"
        }
        response = self.client.post("/scheme/AFW-001/qa", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["scheme_id"], "AFW-001")
        self.assertIn("6,000", data["answer"])
        self.assertGreater(len(data["citations"]), 0)
        self.assertIsNone(data["guardrail_notice"])

    def test_08_scheme_qa_ungrounded_fallback(self):
        """Verify ungrounded questions trigger fallback guardrail."""
        payload = {
            "question": "Does this scheme provide lunar exploration spacecraft licenses?",
            "language": "English"
        }
        response = self.client.post("/scheme/AFW-001/qa", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNotNone(data["guardrail_notice"])
        self.assertIn("Information not explicitly found in official guidelines", data["answer"])

    def test_09_scheme_guidance_endpoint(self):
        """Verify application guidance endpoint."""
        response = self.client.get("/scheme/AFW-001/guidance")
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["scheme_id"], "AFW-001")
        self.assertGreater(len(data["documents_required"]), 0)
        self.assertGreater(len(data["steps"]), 0)
        self.assertIn("formatted_guide", data)

    def test_10_app_endpoint_serves_html(self):
        """Verify GET /app serves the single-page SchemeSaarthi AI UI."""
        response = self.client.get("/app")
        self.assertEqual(response.status_code, 200)
        self.assertIn("text/html", response.headers.get("content-type", ""))
        content = response.text
        self.assertIn("SchemeSaarthi", content)
        self.assertIn("jan-seva-mode", content)
        self.assertIn("first-visit-lang-modal", content)
        self.assertIn("Know Your Schemes", content)
        self.assertIn("Built around your life", content)
        self.assertIn("Ask about this scheme", content)

    def test_11_static_css_endpoint(self):
        """Verify static CSS asset is properly served."""
        response = self.client.get("/static/style.css")
        self.assertEqual(response.status_code, 200)
        self.assertIn("--teal-primary", response.text)

    def test_12_static_js_endpoint(self):
        """Verify static JS application bundle is properly served."""
        response = self.client.get("/static/app.js")
        self.assertEqual(response.status_code, 200)
        self.assertIn("initTelemetryAndHealth", response.text)

    def test_13_schemes_catalog_endpoint(self):
        """Verify GET /schemes returns list of all indexed schemes."""
        response = self.client.get("/schemes")
        self.assertEqual(response.status_code, 200)
        schemes = response.json()
        self.assertIsInstance(schemes, list)
        self.assertGreaterEqual(len(schemes), 114)
        sample = schemes[0]
        self.assertIn("scheme_id", sample)
        self.assertIn("scheme_name", sample)
        self.assertIn("category", sample)

    def test_14_schemes_catalog_contains_expected_schemes(self):
        """Verify schemes catalog contains foundational schemes AFW-001 and ES-001."""
        response = self.client.get("/schemes")
        self.assertEqual(response.status_code, 200)
        schemes = response.json()
        ids = {s["scheme_id"] for s in schemes}
        self.assertIn("AFW-001", ids)
        self.assertIn("ES-001", ids)

    def test_15_profile_extract_persona_farmer(self):
        """Verify UP Small Farmer persona extraction."""
        payload = {"text": "I am a 35-year-old farmer from Uttar Pradesh with 2 acres of cultivable land and an annual income of 90,000 rupees."}
        response = self.client.post("/profile/extract", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        norm = data["normalized_profile"]
        self.assertEqual(norm.get("age"), 35)
        self.assertEqual(norm.get("state"), "Uttar Pradesh")
        self.assertEqual(norm.get("occupation"), "farmer")
        self.assertEqual(norm.get("annual_income"), 90000.0)

    def test_16_profile_extract_persona_student(self):
        """Verify TN Student persona extraction."""
        payload = {"text": "I am a 20-year-old female college student from Tamil Nadu pursuing higher education with an annual household income of 80,000 rupees."}
        response = self.client.post("/profile/extract", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        norm = data["normalized_profile"]
        self.assertEqual(norm.get("age"), 20)
        self.assertEqual(norm.get("state"), "Tamil Nadu")
        self.assertEqual(norm.get("gender"), "female")
        self.assertEqual(norm.get("occupation"), "student")

    def test_17_profile_extract_persona_artisan(self):
        """Verify Bengal Artisan persona extraction."""
        payload = {"text": "I am a 42-year-old handicraft artisan from West Bengal earning 60,000 rupees annually."}
        response = self.client.post("/profile/extract", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        norm = data["normalized_profile"]
        self.assertEqual(norm.get("age"), 42)
        self.assertEqual(norm.get("state"), "West Bengal")
        self.assertEqual(norm.get("occupation"), "artisan")
        self.assertEqual(norm.get("annual_income"), 60000.0)

    def test_18_profile_extract_persona_rural_woman(self):
        """Verify Maharashtra Rural Woman persona extraction."""
        payload = {"text": "I am a 28-year-old rural woman from Maharashtra with a family annual income of 45,000 rupees seeking self-help livelihood schemes."}
        response = self.client.post("/profile/extract", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        norm = data["normalized_profile"]
        self.assertEqual(norm.get("age"), 28)
        self.assertEqual(norm.get("state"), "Maharashtra")
        self.assertEqual(norm.get("gender"), "female")
        self.assertEqual(norm.get("annual_income"), 45000.0)

    def test_19_compare_multiple_schemes(self):
        """Verify comparing multiple schemes in matrix."""
        payload = {
            "scheme_ids": ["AFW-001", "ES-001", "AFW-002"],
            "language": "English"
        }
        response = self.client.post("/compare", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(len(data["schemes"]), 3)
        self.assertIn("comparison_table_markdown", data)

    def test_20_translate_endpoint_single_and_batch(self):
        """Verify POST /translate endpoint handles both single and batch requests."""
        # Single translation
        res_single = self.client.post("/translate", json={
            "text": "Benefit",
            "target_language": "Hindi"
        })
        self.assertEqual(res_single.status_code, 200)
        self.assertIn("लाभ", res_single.json()["translated_text"])

        # Batch translation
        res_batch = self.client.post("/translate", json={
            "texts": ["Benefit", "Documents", "Eligibility"],
            "target_language": "Tamil"
        })
        self.assertEqual(res_batch.status_code, 200)
        batch_data = res_batch.json()["translated_texts"]
        self.assertEqual(len(batch_data), 3)

    def test_21_multilingual_input_detection_tamil_bengali_marathi_punjabi(self):
        """Verify input script auto-detection across diverse Indian scripts."""
        # Tamil
        res_ta = self.client.post("/profile/extract", json={
            "text": "நான் தமிழ்நாட்டைச் சேர்ந்த 20 வயது மாணவி, ஆண்டு வருமானம் 80000 ரூபாய்."
        })
        self.assertEqual(res_ta.status_code, 200)
        self.assertEqual(res_ta.json()["detected_language"], "Tamil")

        # Bengali
        res_bn = self.client.post("/profile/extract", json={
            "text": "আমি পশ্চিমবঙ্গের একজন ৪২ বছর বয়সী হস্তশিল্পী, বার্ষিক আয় ৬০,০০০ টাকা।"
        })
        self.assertEqual(res_bn.status_code, 200)
        self.assertEqual(res_bn.json()["detected_language"], "Bengali")

        # Marathi
        res_mr = self.client.post("/profile/extract", json={
            "text": "मी महाराष्ट्रातील २८ वर्षांची महिला आहे, कुटुंबाचे वार्षिक उत्पन्न ४५,००० रुपये आहे."
        })
        self.assertEqual(res_mr.status_code, 200)
        self.assertEqual(res_mr.json()["detected_language"], "Marathi")

        # Punjabi
        res_pa = self.client.post("/profile/extract", json={
            "text": "ਮੈਂ ਪੰਜਾਬ ਦਾ 35 ਸਾਲਾ ਕਿਸਾਨ ਹਾਂ, ਸਾਲਾਨਾ ਆਮਦਨ 90,000 ਰੁਪਏ ਹੈ।"
        })
        self.assertEqual(res_pa.status_code, 200)
        self.assertEqual(res_pa.json()["detected_language"], "Punjabi")

    def test_22_scheme_qa_conversational_language_mirroring_hindi(self):
        """Verify Module 4 QA mirrors conversational input language when asked in Hindi."""
        payload = {
            "question": "इस योजना में वित्तीय सहायता कितनी राशि मिलती है?",
            "language": "Hindi"
        }
        response = self.client.post("/scheme/AFW-001/qa", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("6,000", data["answer"])
        self.assertIn("योजना लाभ", data["answer"])

    def test_23_scheme_qa_conversational_language_mirroring_tamil(self):
        """Verify Module 4 QA mirrors conversational input language when asked in Tamil."""
        payload = {
            "question": "இந்த திட்டத்தின் கீழ் எவ்வளவு நிதி உதவி வழங்கப்படுகிறது?",
            "language": "Tamil"
        }
        response = self.client.post("/scheme/AFW-001/qa", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIn("6,000", data["answer"])
        self.assertIn("திட்ட நன்மை", data["answer"])

    def test_24_scheme_qa_multilingual_guardrail_fallback(self):
        """Verify ungrounded adversarial queries in Hindi trigger Hindi guardrail notice."""
        payload = {
            "question": "क्या यह योजना अंतरिक्ष यान और रॉकेट का लाइसेंस देती है?",
            "language": "Hindi"
        }
        response = self.client.post("/scheme/AFW-001/qa", json=payload)
        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertIsNotNone(data["guardrail_notice"])
        self.assertIn("आधिकारिक दिशा-निर्देशों में यह जानकारी स्पष्ट रूप से उपलब्ध नहीं है", data["guardrail_notice"])

    def test_25_profile_extract_zero_income_and_missing_fields(self):
        """Verify POST /profile/extract returns 0.0 income and explicit missing_fields payload."""
        # Incomplete profile with missing annual income
        resp_missing = self.client.post("/profile/extract", json={"text": "I live in Lucknow, age 29"})
        self.assertEqual(resp_missing.status_code, 200)
        data_missing = resp_missing.json()
        self.assertFalse(data_missing["mandatory_fields_present"])
        self.assertIn("annual_income", data_missing["missing_fields"])
        self.assertIn("annual_income", data_missing["missing_mandatory_fields"])
        self.assertGreater(len(data_missing["follow_up_questions"]), 0)

        # Zero income normalization
        resp_zero = self.client.post("/profile/extract", json={"text": "I live in Lucknow, age 29, kisan hu, no income"})
        self.assertEqual(resp_zero.status_code, 200)
        data_zero = resp_zero.json()
        self.assertEqual(data_zero["normalized_profile"].get("annual_income"), 0.0)
        self.assertEqual(data_zero["normalized_profile"].get("state"), "Uttar Pradesh")
        self.assertEqual(data_zero["normalized_profile"].get("occupation"), "farmer")
        self.assertTrue(data_zero["mandatory_fields_present"])

    def test_26_scheme_qa_out_of_scope_guardrail(self):
        """Verify out-of-scope and ambiguous queries trigger guardrail notice immediately."""
        queries = [
            "Can I buy a luxury sports car with this scheme?",
            "Does this scheme offer lottery jackpots or casino betting?",
            "???"
        ]
        for q in queries:
            response = self.client.post("/scheme/AFW-001/qa", json={"question": q, "language": "English"})
            self.assertEqual(response.status_code, 200)
            data = response.json()
            self.assertIsNotNone(data["guardrail_notice"], f"Guardrail notice should be set for query: {q}")
            self.assertIn("Information not explicitly found", data["answer"])

    def test_27_multi_turn_conversational_intake_loop(self):
        """Verify step-by-step 4-turn conversational intake loop with session state."""
        # Turn 1: Citizen provides age
        r1 = self.client.post("/profile/extract", json={"text": "I am 22 years old"})
        self.assertEqual(r1.status_code, 200)
        d1 = r1.json()
        self.assertEqual(d1["extracted_profile"]["age"], 22)
        self.assertFalse(d1["mandatory_fields_present"])
        self.assertEqual(d1["missing_fields"], ["state", "occupation", "annual_income"])
        self.assertIn("state", d1["next_prompt"].lower())

        # Turn 2: Citizen responds with state
        r2 = self.client.post("/profile/extract", json={
            "text": "Bihar",
            "current_profile": d1["normalized_profile"]
        })
        self.assertEqual(r2.status_code, 200)
        d2 = r2.json()
        self.assertEqual(d2["normalized_profile"]["age"], 22)
        self.assertEqual(d2["normalized_profile"]["state"], "Bihar")
        self.assertEqual(d2["missing_fields"], ["occupation", "annual_income"])
        self.assertIn("What do you do for work or studies", d2["next_prompt"])

        # Turn 3: Citizen responds with occupation
        r3 = self.client.post("/profile/extract", json={
            "text": "student",
            "current_profile": d2["normalized_profile"]
        })
        self.assertEqual(r3.status_code, 200)
        d3 = r3.json()
        self.assertEqual(d3["normalized_profile"]["occupation"], "student")
        self.assertEqual(d3["missing_fields"], ["annual_income"])
        self.assertIn("household income", d3["next_prompt"].lower())

        # Turn 4: Citizen responds with zero income
        r4 = self.client.post("/profile/extract", json={
            "text": "no income",
            "current_profile": d3["normalized_profile"]
        })
        self.assertEqual(r4.status_code, 200)
        d4 = r4.json()
        self.assertEqual(d4["normalized_profile"]["annual_income"], 0.0)
        self.assertEqual(d4["missing_fields"], [])
        self.assertTrue(d4["mandatory_fields_present"])
        self.assertIsNone(d4["next_prompt"])

    def test_28_inclusive_occupation_prompts_12_languages(self):
        """Verify inclusive occupation prompt is returned across localized languages."""
        from extractor import FOLLOW_UP_TEMPLATES

        expected_tokens = {
            "English": "student, farmer, daily worker, artisan, or homemaker",
            "Hindi": "छात्र, किसान, दैनिक मजदूर, कारीगर या गृहणी",
            "Tamil": "மாணவர், விவசாயி",
            "Bengali": "ছাত্র, কৃষক",
            "Telugu": "విద్యార్థి, రైతు",
            "Marathi": "विद्यार्थी, शेतकरी",
            "Gujarati": "વિદ્યાર્થી, ખેડૂત",
            "Punjabi": "ਵਿਦਿਆਰਥੀ, ਕਿਸਾਨ",
            "Kannada": "ವಿದ್ಯಾರ್ಥಿ, ರೈತ",
            "Malayalam": "വിദ്യാർത്ഥി, കർഷകൻ",
            "Odia": "ଛାତ୍ର, କୃଷକ",
            "Hinglish": "student, kisan, daily worker"
        }

        for lang, token in expected_tokens.items():
            self.assertIn(lang, FOLLOW_UP_TEMPLATES)
            occ_prompt = FOLLOW_UP_TEMPLATES[lang]["occupation"]
            self.assertIn(token, occ_prompt, f"Missing token '{token}' in {lang} prompt")


if __name__ == "__main__":
    unittest.main()
