"""
test_pilot_remediation.py
Unit tests verifying the pilot remediation phase:
1. Title mismatch & verified alias matching without threshold lowering
2. Explicit HTTP 202 challenge handling
3. School/institution types not mapped to occupation
4. Preservation of unsupported questions as unmapped
5. Preservation of comparison operators, amounts, and polarity
"""

import unittest
from unittest.mock import MagicMock, patch
from rapidfuzz import fuzz

import scraper
from scraper import load_scheme_aliases, google_site_search_slug, slug_candidates
import rule_structurer
from rule_structurer import _map_question_to_rules, parse_numeric_threshold, EligibilityRule


class TestTitleAndAliasResolution(unittest.TestCase):
    def test_verified_alias_loaded(self):
        aliases = load_scheme_aliases()
        self.assertIn("ES-029", aliases)
        self.assertIn("Moovalur Ramamirtham Ammaiyar Higher Education Assurance Scheme", aliases["ES-029"])

    def test_es029_title_match_with_alias(self):
        seed_name = "Pudhumai Penn Scheme"
        fetched_title = "Moovalur Ramamirtham Ammaiyar Higher Education Assurance Scheme"
        
        # Raw similarity without alias is < 70
        raw_sim = fuzz.token_sort_ratio(seed_name, fetched_title)
        self.assertLess(raw_sim, 70.0)

        # With verified alias, similarity meets threshold (100.0 >= 70.0)
        aliases = load_scheme_aliases().get("ES-029", [])
        all_titles = [seed_name] + aliases
        best_sim = max(fuzz.token_sort_ratio(t, fetched_title) for t in all_titles)
        self.assertGreaterEqual(best_sim, 70.0)

    def test_unrelated_title_rejected(self):
        seed_name = "Pudhumai Penn Scheme"
        fetched_title = "Completely Unrelated Other Scheme"
        aliases = load_scheme_aliases().get("ES-029", [])
        all_titles = [seed_name] + aliases
        best_sim = max(fuzz.token_sort_ratio(t, fetched_title) for t in all_titles)
        self.assertLess(best_sim, 70.0)


class TestHttp202ChallengeHandling(unittest.TestCase):
    @patch("scraper._retry_get")
    def test_http_202_returns_challenge_note(self, mock_retry):
        mock_resp = MagicMock()
        mock_resp.status_code = 202
        mock_retry.return_value = mock_resp

        slug, note = google_site_search_slug("Test Scheme")
        self.assertIsNone(slug)
        self.assertIsNotNone(note)
        self.assertIn("search_challenge_blocked", note)
        self.assertIn("202", note)

    @patch("scraper._rate_limited_get")
    @patch("scraper.robots_allowed", return_value=True)
    def test_retry_get_halts_immediately_on_202(self, mock_robots, mock_get):
        mock_resp = MagicMock()
        mock_resp.status_code = 202
        mock_get.return_value = mock_resp

        resp = scraper._retry_get("https://example.com/test")
        self.assertEqual(resp.status_code, 202)
        # Verify it halted on attempt 1 without retrying 3 times
        self.assertEqual(mock_get.call_count, 1)


class TestCandidateSlugPriorities(unittest.TestCase):
    def test_source_url_prioritized(self):
        cands = slug_candidates("TEST-001", "Test Scheme Name", source_url="https://www.myscheme.gov.in/schemes/my-target-slug")
        self.assertEqual(cands[0], "my-target-slug")

    def test_capital_acronym_generation(self):
        cands = slug_candidates("ESD-011", "Deendayal Antyodaya Yojana - NRLM (Rural)")
        self.assertIn("day", cands)


class TestSemanticRuleMapping(unittest.TestCase):
    def test_school_type_not_mapped_to_occupation(self):
        q = {
            "key": "isYour",
            "type": "string",
            "title": "Is your school one of the following?",
            "enum": ["Yes", "No"],
            "points": [
                "Government School",
                "Government-aided School",
                "Local Body School"
            ]
        }
        rules = _map_question_to_rules(q)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].field, "unmapped")
        self.assertNotEqual(rules[0].field, "occupation")

    def test_studying_in_school_unmapped(self):
        q = {
            "key": "areYouStudying",
            "type": "string",
            "title": "Are you studying in one of these Schools?",
            "enum": ["Yes", "No"],
            "points": [
                "Kendriya Vidyalayas and Jawahar Navodaya Vidyalayas",
                "Residential School run by the Centre/State Government"
            ]
        }
        rules = _map_question_to_rules(q)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].field, "unmapped")
        self.assertNotEqual(rules[0].field, "occupation")

    def test_occupation_question_correctly_mapped(self):
        q = {
            "key": "isYour",
            "type": "string",
            "title": "Is your occupation one of the following?",
            "enum": ["Yes", "No"],
            "points": [
                "Ragpicker",
                "Beggar",
                "Domestic Worker"
            ]
        }
        rules = _map_question_to_rules(q)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].field, "occupation")
        self.assertEqual(rules[0].operator, "in_any")
        self.assertIn("ragpicker", rules[0].value)

    def test_parental_income_preserves_operator_and_polarity(self):
        q = {
            "key": "isThe",
            "type": "string",
            "title": "Is the income of your parents, from all sources, less than or equal to ₹3,50,000 per annum?",
            "enum": ["Yes", "No"],
            "points": []
        }
        rules = _map_question_to_rules(q)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].field, "annual_income")
        self.assertEqual(rules[0].operator, "<=")
        self.assertEqual(rules[0].value, 350000)

    def test_academic_marks_preserved_as_unmapped(self):
        q = {
            "key": "haveYou",
            "type": "string",
            "title": "Have you obtained atleast 50% marks (or an equivalent grade) in Class 7th?",
            "enum": ["Yes", "No"],
            "points": []
        }
        rules = _map_question_to_rules(q)
        self.assertEqual(len(rules), 1)
        self.assertEqual(rules[0].field, "unmapped")


if __name__ == "__main__":
    unittest.main()
