"""
Automated unit tests for SchemeSaarthi AI Module 2.
Tests:
- Database initialization and schema creation
- Data ingestion and seeding from data/structured/
- Deterministic Rule Engine evaluations on mock user profiles:
  * NMMSS (ES-001): income threshold pass/fail, missing attributes
  * IGNWPS (SSP-004): multi-field evaluation (age between, gender, marital_status, poverty_line_status)
  * PM-KISAN (AFW-001): boolean exclusion checks
  * Ayushman Bharat (HW-001): branching evaluation (rural vs urban)
  * Pudhumai Penn (ES-029): advisory/unmapped criteria handling
- Extraction audit logs verification
"""

import unittest
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
from models import Scheme, EligibilityRuleModel, UserProfile, ExtractionAuditLog
from seed_db import seed_database
from engine import RuleEngine, evaluate_single_rule, RuleEvaluationDetail


class TestModule2(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        """Set up an isolated in-memory SQLite database for testing."""
        cls.test_engine = create_engine("sqlite:///:memory:", echo=False)
        cls.TestSession = sessionmaker(bind=cls.test_engine)
        Base.metadata.create_all(bind=cls.test_engine)

        cls.db = cls.TestSession()
        # Seed test DB using existing data/structured
        cls.seed_stats = seed_database(db_session=cls.db)
        cls.rule_engine = RuleEngine(db_session=cls.db)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()
        Base.metadata.drop_all(bind=cls.test_engine)

    def test_01_database_tables_and_seeding(self):
        """Assert database was seeded with schemes and rules from data/structured/."""
        self.assertGreater(self.seed_stats["schemes"], 0, "Should have seeded schemes")
        self.assertGreater(self.seed_stats["rules"], 0, "Should have seeded eligibility rules")

        scheme_count = self.db.query(Scheme).count()
        rules_count = self.db.query(EligibilityRuleModel).count()
        audit_count = self.db.query(ExtractionAuditLog).count()

        self.assertEqual(scheme_count, self.seed_stats["schemes"])
        self.assertEqual(rules_count, self.seed_stats["rules"])
        self.assertGreater(audit_count, 0, "Should have seeded audit logs from manifest")

    def test_02_evaluate_nmmss_eligible(self):
        """ES-001 (NMMSS) has annual_income <= 350000. Profile with 200,000 should pass."""
        profile = {
            "annual_income": 200000,
        }
        res = self.rule_engine.evaluate_scheme("ES-001", profile)
        self.assertTrue(res.eligible)
        self.assertEqual(res.status, "eligible")
        self.assertEqual(len(res.passed_criteria), 1)
        self.assertEqual(res.passed_criteria[0].field, "annual_income")
        self.assertEqual(len(res.failed_criteria), 0)
        self.assertGreater(len(res.unmapped_criteria), 0, "Should list advisory/unmapped criteria")

    def test_03_evaluate_nmmss_ineligible(self):
        """ES-001 (NMMSS) profile with annual_income 400,000 should fail."""
        profile = {
            "annual_income": 400000,
        }
        res = self.rule_engine.evaluate_scheme("ES-001", profile)
        self.assertFalse(res.eligible)
        self.assertEqual(res.status, "ineligible")
        self.assertEqual(len(res.failed_criteria), 1)
        self.assertEqual(res.failed_criteria[0].field, "annual_income")
        self.assertIn("exceeds maximum allowed", res.failed_criteria[0].reason)

    def test_04_evaluate_nmmss_missing_attribute(self):
        """ES-001 (NMMSS) profile with empty dict should report missing attribute."""
        profile = {}
        res = self.rule_engine.evaluate_scheme("ES-001", profile)
        self.assertFalse(res.eligible)
        self.assertEqual(res.status, "incomplete_profile")
        self.assertEqual(len(res.missing_criteria), 1)
        self.assertEqual(res.missing_criteria[0].field, "annual_income")

    def test_05_evaluate_ignwps_eligible(self):
        """SSP-004 (Widow Pension): female, widowed, age between 40-79, BPL."""
        profile = {
            "gender": "female",
            "marital_status": "widowed",
            "age": 55,
            "poverty_line_status": "BPL",
        }
        res = self.rule_engine.evaluate_scheme("SSP-004", profile)
        self.assertTrue(res.eligible)
        self.assertEqual(res.status, "eligible")
        self.assertEqual(len(res.passed_criteria), 4)
        self.assertEqual(len(res.failed_criteria), 0)
        self.assertEqual(len(res.missing_criteria), 0)

    def test_06_evaluate_ignwps_ineligible_criteria(self):
        """SSP-004 (Widow Pension): male applicant or under 40 or APL should fail."""
        # Male applicant
        res_male = self.rule_engine.evaluate_scheme(
            "SSP-004",
            {"gender": "male", "marital_status": "widowed", "age": 50, "poverty_line_status": "BPL"}
        )
        self.assertFalse(res_male.eligible)
        self.assertEqual(res_male.status, "ineligible")
        self.assertTrue(any(c.field == "gender" for c in res_male.failed_criteria))

        # Too young (age 30 < 40)
        res_young = self.rule_engine.evaluate_scheme(
            "SSP-004",
            {"gender": "female", "marital_status": "widowed", "age": 30, "poverty_line_status": "BPL"}
        )
        self.assertFalse(res_young.eligible)
        self.assertTrue(any(c.field == "age" for c in res_young.failed_criteria))

        # APL instead of BPL
        res_apl = self.rule_engine.evaluate_scheme(
            "SSP-004",
            {"gender": "female", "marital_status": "widowed", "age": 50, "poverty_line_status": "APL"}
        )
        self.assertFalse(res_apl.eligible)
        self.assertTrue(any(c.field == "poverty_line_status" for c in res_apl.failed_criteria))

    def test_07_evaluate_pmkisan_user_profile_model(self):
        """AFW-001 (PM-KISAN) with UserProfile model instance."""
        u = UserProfile(
            name="Ramesh Kumar",
            occupation="farmer",
            profile_data={
                "citizenship": True,
                "land_ownership": True,
                "is_institutional_landholder": False,
                "holds_constitutional_or_elected_post": False,
                "is_govt_employee_or_pensioner": False,
                "monthly_pension_amount": 0,
                "is_income_tax_payer": False,
                "is_registered_professional": False,
                "is_nri": False,
            }
        )
        res = self.rule_engine.evaluate_scheme("AFW-001", u)
        self.assertTrue(res.eligible)
        self.assertEqual(res.status, "eligible")
        self.assertEqual(len(res.passed_criteria), 10)

    def test_08_evaluate_pmkisan_disqualifying_condition(self):
        """AFW-001 (PM-KISAN) fails if applicant is an income tax payer."""
        u = UserProfile(
            name="Suresh",
            occupation="farmer",
            profile_data={
                "citizenship": True,
                "land_ownership": True,
                "is_institutional_landholder": False,
                "holds_constitutional_or_elected_post": False,
                "is_govt_employee_or_pensioner": False,
                "monthly_pension_amount": 0,
                "is_income_tax_payer": True,  # Disqualifying!
                "is_registered_professional": False,
                "is_nri": False,
            }
        )
        res = self.rule_engine.evaluate_scheme("AFW-001", u)
        self.assertFalse(res.eligible)
        self.assertEqual(res.status, "ineligible")
        failed_fields = [c.field for c in res.failed_criteria]
        self.assertIn("is_income_tax_payer", failed_fields)

    def test_09_evaluate_branching_ayushman_bharat(self):
        """HW-001 (Ayushman Bharat) branching on area_of_residence (rural vs urban)."""
        # Rural user matching auto-inclusion and deprivation criteria
        rural_profile = {
            "area_of_residence": "rural",
            "auto_inclusion_criteria": ["destitute_living_on_alms"],
            "deprivation_criteria": ["sc_st_households"],
            "exclusion_criteria": [],
        }
        res_rural = self.rule_engine.evaluate_scheme("HW-001", rural_profile)
        self.assertEqual(res_rural.branch_evaluated, "rural")
        self.assertTrue(res_rural.eligible)

        # Urban user matching qualifying occupation
        urban_profile = {
            "area_of_residence": "urban",
            "occupation": "street_vendor_cobbler_hawker",
            "exclusion_criteria": [],
        }
        res_urban = self.rule_engine.evaluate_scheme("HW-001", urban_profile)
        self.assertEqual(res_urban.branch_evaluated, "urban")
        self.assertTrue(res_urban.eligible)

        # Missing area_of_residence
        no_area_profile = {
            "occupation": "street_vendor_cobbler_hawker",
        }
        res_no_area = self.rule_engine.evaluate_scheme("HW-001", no_area_profile)
        self.assertEqual(res_no_area.status, "incomplete_profile")
        self.assertTrue(any(c.field == "area_of_residence" for c in res_no_area.missing_criteria))

    def test_10_evaluate_unmapped_only_scheme(self):
        """ES-029 (Pudhumai Penn) has unmapped/manual questions. Should evaluate cleanly to unmapped_criteria."""
        profile = {"state": "Tamil Nadu"}
        res = self.rule_engine.evaluate_scheme("ES-029", profile)
        self.assertTrue(res.eligible)
        self.assertEqual(res.status, "unmapped_criteria")
        self.assertGreater(len(res.unmapped_criteria), 0)

    def test_11_single_rule_operator_suite(self):
        """Unit test every operator supported by evaluate_single_rule."""
        # >=
        self.assertTrue(evaluate_single_rule({"field": "age", "operator": ">=", "value": 18}, {"age": 18}).passed)
        self.assertFalse(evaluate_single_rule({"field": "age", "operator": ">=", "value": 18}, {"age": 17}).passed)

        # <=
        self.assertTrue(evaluate_single_rule({"field": "income", "operator": "<=", "value": 100}, {"income": 100}).passed)
        self.assertFalse(evaluate_single_rule({"field": "income", "operator": "<=", "value": 100}, {"income": 101}).passed)

        # in_any with string list and user list
        r_in_any = {"field": "tags", "operator": "in_any", "value": ["a", "b", "c"]}
        self.assertTrue(evaluate_single_rule(r_in_any, {"tags": ["b", "x"]}).passed)
        self.assertFalse(evaluate_single_rule(r_in_any, {"tags": ["y", "z"]}).passed)
        # in_any with user scalar
        self.assertTrue(evaluate_single_rule(r_in_any, {"tags": "a"}).passed)
        self.assertFalse(evaluate_single_rule(r_in_any, {"tags": "d"}).passed)

        # between
        r_btw = {"field": "score", "operator": "between", "value": [10, 20]}
        self.assertTrue(evaluate_single_rule(r_btw, {"score": 15}).passed)
        self.assertTrue(evaluate_single_rule(r_btw, {"score": 10}).passed)
        self.assertTrue(evaluate_single_rule(r_btw, {"score": 20}).passed)
        self.assertFalse(evaluate_single_rule(r_btw, {"score": 9}).passed)
        self.assertFalse(evaluate_single_rule(r_btw, {"score": 21}).passed)

        # none_of
        r_none = {"field": "excl", "operator": "none_of", "value": ["tax_payer", "govt_employee"]}
        self.assertTrue(evaluate_single_rule(r_none, {"excl": ["student"]}).passed)
        self.assertFalse(evaluate_single_rule(r_none, {"excl": ["tax_payer"]}).passed)


if __name__ == "__main__":
    unittest.main()
