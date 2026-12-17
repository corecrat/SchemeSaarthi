"""
Unit tests for SchemeSaarthi AI Module 4:
Universal Multilingual Profile & Intent Extractor and RuleEngine Integration.
"""

import unittest
from extractor import (
    extract_user_profile,
    detect_language,
    evaluate_citizen_input,
    ProfileExtractionResult
)
from database import SessionLocal


class TestModule4Extractor(unittest.TestCase):

    def test_01_language_detection(self):
        """Test accurate script and vocabulary language detection across Indian languages."""
        self.assertEqual(detect_language("मेरी उम्र 22 साल है, बिहार से हूं"), "Hindi")
        self.assertEqual(detect_language("என் வயது 22, தமிழ்நாட்டைச் சேர்ந்த Bro"), "Tamil")
        self.assertEqual(detect_language("আমার বয়স ২৫ বছর, পশ্চিমবঙ্গ"), "Bengali")
        self.assertEqual(detect_language("నా వయస్సు 30 సంవత్సరాలు, ఆంధ్రప్రదేశ్"), "Telugu")
        self.assertEqual(detect_language("माझे वय ६० वर्षे आहे, महाराष्ट्र"), "Marathi")
        self.assertEqual(detect_language("Meri umar 24 saal hai aur annual income 1.5 lakh hai"), "Hinglish")
        self.assertEqual(detect_language("I am a 28 year old farmer from Rajasthan"), "English")

    def test_02_hindi_profile_extraction_complete(self):
        """Test extraction from free-text Hindi input with age, state, and income."""
        text = "मेरी उम्र 22 साल है, बिहार से हूं और परिवार की वार्षिक आय 1.5 लाख रुपये है। मैं एक छात्र हूं।"
        res = extract_user_profile(text)
        self.assertEqual(res.detected_language, "Hindi")
        self.assertEqual(res.normalized_profile.get("age"), 22)
        self.assertEqual(res.normalized_profile.get("state"), "Bihar")
        self.assertEqual(res.normalized_profile.get("annual_income"), 150000.0)
        self.assertEqual(res.normalized_profile.get("occupation"), "student")
        self.assertTrue(res.mandatory_fields_present)
        self.assertEqual(len(res.missing_mandatory_fields), 0)
        self.assertEqual(len(res.follow_up_questions), 0)

    def test_03_tamil_profile_extraction(self):
        """Test extraction from Tamil input."""
        text = "என் வயது 22, தமிழ்நாட்டைச் சேர்ந்த மாணவர், ஆண்டு வருமானம் 2 லட்சம்"
        res = extract_user_profile(text)
        self.assertEqual(res.detected_language, "Tamil")
        self.assertEqual(res.normalized_profile.get("age"), 22)
        self.assertEqual(res.normalized_profile.get("state"), "Tamil Nadu")
        self.assertEqual(res.normalized_profile.get("annual_income"), 200000.0)
        self.assertEqual(res.normalized_profile.get("occupation"), "student")
        self.assertTrue(res.mandatory_fields_present)

    def test_04_hinglish_missing_fields_and_followup(self):
        """Test Hinglish input with missing annual_income triggering Hindi/Hinglish follow-up question."""
        text = "Meri age 25 saal hai aur main Uttar Pradesh se hu, kisan hu."
        res = extract_user_profile(text)
        self.assertEqual(res.detected_language, "Hinglish")
        self.assertEqual(res.normalized_profile.get("age"), 25)
        self.assertEqual(res.normalized_profile.get("state"), "Uttar Pradesh")
        self.assertEqual(res.normalized_profile.get("occupation"), "farmer")
        self.assertFalse(res.mandatory_fields_present)
        self.assertIn("annual_income", res.missing_mandatory_fields)
        self.assertTrue(any("annual income" in q.lower() or "kamai" in q.lower() for q in res.follow_up_questions))

    def test_05_bengali_profile_extraction(self):
        """Test extraction from Bengali text."""
        text = "আমার বয়স ১৮ বছর, পশ্চিমবঙ্গ, বার্ষিক আয় ৫০ হাজার টাকা, মহিলা"
        res = extract_user_profile(text)
        self.assertEqual(res.detected_language, "Bengali")
        self.assertEqual(res.normalized_profile.get("age"), 18)
        self.assertEqual(res.normalized_profile.get("state"), "West Bengal")
        self.assertEqual(res.normalized_profile.get("annual_income"), 50000.0)
        self.assertEqual(res.normalized_profile.get("gender"), "female")
        self.assertTrue(res.mandatory_fields_present)

    def test_06_disability_and_category_normalization(self):
        """Test extraction of special categories and disability percentage."""
        text = "I am a 35 year old person with 60% disability from Rajasthan, OBC category, income 80000"
        res = extract_user_profile(text)
        self.assertEqual(res.normalized_profile.get("age"), 35)
        self.assertEqual(res.normalized_profile.get("state"), "Rajasthan")
        self.assertTrue(res.normalized_profile.get("disability_status"))
        self.assertEqual(res.normalized_profile.get("disability_percentage"), 60.0)
        self.assertEqual(res.normalized_profile.get("social_category"), "OBC")
        self.assertEqual(res.normalized_profile.get("annual_income"), 80000.0)

    def test_07_end_to_end_evaluation_incomplete(self):
        """Test evaluate_citizen_input returns follow-up questions when profile is incomplete."""
        db = SessionLocal()
        try:
            out = evaluate_citizen_input("I live in Maharashtra, age 30", db_session=db)
            self.assertEqual(out["status"], "incomplete_profile")
            self.assertIn("annual_income", out["missing_fields"])
            self.assertGreater(len(out["follow_up_questions"]), 0)
            self.assertEqual(out["eligible_schemes_count"], 0)
        finally:
            db.close()

    def test_08_end_to_end_evaluation_eligible_schemes(self):
        """Test evaluate_citizen_input evaluates against 114 seeded schemes and returns matches."""
        db = SessionLocal()
        try:
            # Complete profile: 15-year-old student from Tamil Nadu with annual income 1 lakh
            text = "என் வயது 15, தமிழ்நாடு, மாணவி (girl student), வருமானம் 1 lakh"
            out = evaluate_citizen_input(text, db_session=db)
            self.assertEqual(out["status"], "success")
            self.assertGreater(out["eligible_schemes_count"], 0)
            scheme_ids = [s["scheme_id"] for s in out["eligible_schemes"]]
            # Should match NMMSS (ES-001) and Pudhumai Penn (ES-029) or school schemes
            self.assertTrue(any(sid in ["ES-001", "ES-029", "WCD-021"] for sid in scheme_ids))
        finally:
            db.close()

    def test_09_zero_income_normalization(self):
        """Test zero-income statements across English, Hindi, Hinglish, and Tamil normalize to 0.0."""
        inputs = [
            ("I am 30 years old from UP, kisan hu, no income", 0.0),
            ("Age 25, Bihar, berozgar hu koi kamai nahi", 0.0),
            ("40 saal, Rajasthan, aamdani zero", 0.0),
            ("35 years old, Maharashtra, zero earnings", 0.0),
            ("என் வயது 25, தமிழ்நாடு, வருமானம் இல்லை", 0.0)
        ]
        for text, exp_inc in inputs:
            res = extract_user_profile(text)
            self.assertEqual(res.normalized_profile.get("annual_income"), exp_inc)
            self.assertEqual(res.normalized_profile.get("household_annual_income"), exp_inc)
            self.assertTrue(res.mandatory_fields_present)

    def test_10_informal_and_city_mapping(self):
        """Test informal phrasing, colloquial occupations, and city-level state mappings."""
        # Lucknow -> UP, kheti badi -> farmer
        res_up = extract_user_profile("Lucknow me rehta hu, 28 saal, kheti badi ka kaam karta hu, koi kamai nahi")
        self.assertEqual(res_up.normalized_profile.get("state"), "Uttar Pradesh")
        self.assertEqual(res_up.normalized_profile.get("occupation"), "farmer")
        self.assertEqual(res_up.normalized_profile.get("annual_income"), 0.0)

        # Patna -> Bihar, padhai -> student
        res_bihar = extract_user_profile("Patna student, 21 years old, nil income")
        self.assertEqual(res_bihar.normalized_profile.get("state"), "Bihar")
        self.assertEqual(res_bihar.normalized_profile.get("occupation"), "student")
        self.assertEqual(res_bihar.normalized_profile.get("annual_income"), 0.0)

        # Noida -> UP, auto driver -> driver
        res_driver = extract_user_profile("Noida auto driver, 32 yr old, income 1.2 lakh")
        self.assertEqual(res_driver.normalized_profile.get("state"), "Uttar Pradesh")
        self.assertEqual(res_driver.normalized_profile.get("occupation"), "driver")
        self.assertEqual(res_driver.normalized_profile.get("annual_income"), 120000.0)

    def test_11_missing_fields_recovery_payload(self):
        """Verify missing_fields array in extraction payload and follow-up questions."""
        res = extract_user_profile("I live in Lucknow, age 29")
        self.assertFalse(res.mandatory_fields_present)
        self.assertIn("annual_income", res.missing_mandatory_fields)
        self.assertIn("annual_income", res.missing_fields)
        self.assertGreater(len(res.follow_up_questions), 0)


if __name__ == "__main__":
    unittest.main()
