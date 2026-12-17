"""
Deterministic Rule Evaluator for SchemeSaarthi AI (Module 2).
Evaluates scheme eligibility rules against a citizen profile.
Returns structured evaluation detailing passed criteria, failed criteria, and missing profile attributes.
"""

from typing import Dict, Any, List, Optional, Union
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from models import Scheme, EligibilityRuleModel, UserProfile


class RuleEvaluationDetail(BaseModel):
    rule_id: Optional[int] = None
    field: str
    operator: Optional[str] = None
    required_value: Any = None
    user_value: Any = None
    passed: bool
    missing_attribute: bool = False
    raw_question: Optional[str] = None
    reason: str


class EvaluationResult(BaseModel):
    scheme_id: str
    scheme_name: str
    eligible: bool
    status: str  # "eligible", "ineligible", "incomplete_profile", "unmapped_criteria"
    passed_criteria: List[RuleEvaluationDetail] = Field(default_factory=list)
    failed_criteria: List[RuleEvaluationDetail] = Field(default_factory=list)
    missing_criteria: List[RuleEvaluationDetail] = Field(default_factory=list)
    unmapped_criteria: List[RuleEvaluationDetail] = Field(default_factory=list)
    branch_evaluated: Optional[str] = None
    summary: str


def _get_user_attribute(profile: Union[Dict[str, Any], UserProfile], field_name: str) -> Any:
    """Safely fetch field value from a dict or UserProfile object (supports dot-notation and cross-field fallbacks)."""
    if isinstance(profile, UserProfile):
        val = profile.get_attr(field_name)
    elif not isinstance(profile, dict):
        return None
    elif "." in field_name:
        parts = field_name.split(".")
        curr = profile
        for p in parts:
            if isinstance(curr, dict) and p in curr:
                curr = curr[p]
            else:
                curr = None
                break
        val = curr
    else:
        val = profile.get(field_name)
    
    # Fallback cross-mapping for income fields so zero-income or general income passes
    if val is None:
        if field_name == "household_annual_income":
            val = profile.get("annual_income") if isinstance(profile, dict) else profile.get_attr("annual_income")
        elif field_name == "individual_annual_income":
            val = profile.get("annual_income") if isinstance(profile, dict) else profile.get_attr("annual_income")
        elif field_name == "annual_income":
            if isinstance(profile, dict):
                val = profile.get("household_annual_income") if profile.get("household_annual_income") is not None else profile.get("individual_annual_income")
            else:
                val = profile.get_attr("household_annual_income") if profile.get_attr("household_annual_income") is not None else profile.get_attr("individual_annual_income")

    return val


def evaluate_single_rule(
    rule: Union[EligibilityRuleModel, Dict[str, Any]],
    profile: Union[Dict[str, Any], UserProfile],
) -> RuleEvaluationDetail:
    """
    Evaluates a single rule condition against the user profile.
    Supports operators: '>=', '<=', '>', '<', 'equals', 'in_any', 'in', 'between', 'contains', 'none_of'.
    """
    if isinstance(rule, EligibilityRuleModel):
        rule_id = rule.id
        field = rule.field
        operator = rule.operator
        req_val = rule.value
        raw_question = rule.raw_question
    else:
        rule_id = rule.get("id")
        field = rule.get("field", "unmapped")
        operator = rule.get("operator")
        req_val = rule.get("value")
        raw_question = rule.get("raw_question")

    # If field is unmapped or operator is missing, record as unmapped
    if field == "unmapped" or operator is None:
        return RuleEvaluationDetail(
            rule_id=rule_id,
            field=field,
            operator=operator,
            required_value=req_val,
            user_value=None,
            passed=True,  # Neutral/advisory, does not disqualify
            missing_attribute=False,
            raw_question=raw_question,
            reason=f"Unmapped criterion requires manual document review: '{raw_question or field}'",
        )

    user_val = _get_user_attribute(profile, field)

    # Missing profile attribute check
    if user_val is None:
        return RuleEvaluationDetail(
            rule_id=rule_id,
            field=field,
            operator=operator,
            required_value=req_val,
            user_value=None,
            passed=False,
            missing_attribute=True,
            raw_question=raw_question,
            reason=f"User profile is missing required attribute '{field}'",
        )

    passed = False
    reason = ""

    op_norm = operator.strip().lower()

    try:
        if op_norm in (">=", "gte"):
            passed = float(user_val) >= float(req_val)
            reason = f"{field} ({user_val}) >= required ({req_val})" if passed else f"{field} ({user_val}) is below minimum {req_val}"

        elif op_norm in ("<=", "lte"):
            passed = float(user_val) <= float(req_val)
            reason = f"{field} ({user_val}) <= maximum ({req_val})" if passed else f"{field} ({user_val}) exceeds maximum allowed {req_val}"

        elif op_norm in (">", "gt"):
            passed = float(user_val) > float(req_val)
            reason = f"{field} ({user_val}) > required ({req_val})" if passed else f"{field} ({user_val}) is not greater than {req_val}"

        elif op_norm in ("<", "lt"):
            passed = float(user_val) < float(req_val)
            reason = f"{field} ({user_val}) < required ({req_val})" if passed else f"{field} ({user_val}) is not less than {req_val}"

        elif op_norm in ("equals", "eq", "=="):
            if isinstance(user_val, str) and isinstance(req_val, str):
                passed = user_val.strip().lower() == req_val.strip().lower()
            elif isinstance(user_val, bool) or isinstance(req_val, bool):
                passed = bool(user_val) == bool(req_val)
            elif isinstance(user_val, (int, float)) and isinstance(req_val, (int, float)):
                passed = float(user_val) == float(req_val)
            else:
                passed = user_val == req_val
            reason = f"{field} matches '{req_val}'" if passed else f"{field} '{user_val}' does not match required '{req_val}'"

        elif op_norm in ("in_any", "in", "in_list"):
            # req_val is typically a list of allowed values
            # user_val can be a single item or a list
            req_list = req_val if isinstance(req_val, list) else [req_val]
            # normalize strings for case-insensitive comparison
            req_set = {str(x).strip().lower() for x in req_list}

            if isinstance(user_val, list):
                user_set = {str(x).strip().lower() for x in user_val}
                common = user_set.intersection(req_set)
                passed = len(common) > 0
                reason = f"{field} has matching options ({list(common)})" if passed else f"None of {user_val} match required {req_list}"
            else:
                u_str = str(user_val).strip().lower()
                passed = u_str in req_set
                reason = f"{field} ('{user_val}') is in accepted list {req_list}" if passed else f"{field} ('{user_val}') not in accepted list {req_list}"

        elif op_norm == "between":
            # req_val should be a 2-item list/tuple [min, max]
            if isinstance(req_val, (list, tuple)) and len(req_val) == 2:
                low, high = float(req_val[0]), float(req_val[1])
                u_num = float(user_val)
                passed = low <= u_num <= high
                reason = f"{field} ({user_val}) between [{low}, {high}]" if passed else f"{field} ({user_val}) outside range [{low}, {high}]"
            else:
                passed = False
                reason = f"Invalid between specification for {field}: {req_val}"

        elif op_norm == "contains":
            # user_val is a list or string containing req_val
            if isinstance(user_val, list):
                passed = any(str(req_val).strip().lower() == str(item).strip().lower() for item in user_val)
            else:
                passed = str(req_val).strip().lower() in str(user_val).strip().lower()
            reason = f"{field} contains required '{req_val}'" if passed else f"{field} does not contain '{req_val}'"

        elif op_norm in ("none_of", "not_in"):
            req_list = req_val if isinstance(req_val, list) else [req_val]
            req_set = {str(x).strip().lower() for x in req_list}
            if isinstance(user_val, list):
                user_set = {str(x).strip().lower() for x in user_val}
                common = user_set.intersection(req_set)
                passed = len(common) == 0
                reason = f"{field} contains no prohibited values" if passed else f"{field} contains prohibited values ({list(common)})"
            else:
                passed = str(user_val).strip().lower() not in req_set
                reason = f"{field} is not in prohibited list" if passed else f"{field} matches prohibited value '{user_val}'"

        else:
            passed = False
            reason = f"Unsupported operator '{operator}' for field {field}"

    except (ValueError, TypeError) as e:
        passed = False
        reason = f"Type conversion error evaluating {field} with {operator} {req_val}: {e}"

    return RuleEvaluationDetail(
        rule_id=rule_id,
        field=field,
        operator=operator,
        required_value=req_val,
        user_value=user_val,
        passed=passed,
        missing_attribute=False,
        raw_question=raw_question,
        reason=reason,
    )


class RuleEngine:
    """Evaluates scheme eligibility rules against citizen profiles."""

    def __init__(self, db_session: Optional[Session] = None):
        self.db = db_session

    def evaluate_scheme(
        self,
        scheme_id: str,
        profile: Union[Dict[str, Any], UserProfile],
    ) -> EvaluationResult:
        """
        Evaluate eligibility for a single scheme by scheme_id using rules from the DB.
        Handles flat rules and branching rule hierarchies.
        """
        if not self.db:
            raise ValueError("RuleEngine requires an active database session for DB evaluations.")

        scheme = self.db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()
        if not scheme:
            raise ValueError(f"Scheme '{scheme_id}' not found in database.")

        return self.evaluate_scheme_instance(scheme, profile)

    def evaluate_scheme_instance(
        self,
        scheme: Scheme,
        profile: Union[Dict[str, Any], UserProfile],
    ) -> EvaluationResult:
        """Evaluates an already loaded Scheme model instance."""
        rules = scheme.rules

        passed_criteria: List[RuleEvaluationDetail] = []
        failed_criteria: List[RuleEvaluationDetail] = []
        missing_criteria: List[RuleEvaluationDetail] = []
        unmapped_criteria: List[RuleEvaluationDetail] = []

        branch_evaluated: Optional[str] = None

        # Check if there are branching rules
        # Branch selectors are rules where branch_field is not None and parent_rule_id is None
        branch_selectors = [r for r in rules if r.branch_field and r.parent_rule_id is None]
        active_branch_parent_id = None

        if branch_selectors:
            # We evaluate which branch applies based on profile
            for selector in branch_selectors:
                b_field = selector.branch_field
                user_b_val = _get_user_attribute(profile, b_field)
                if user_b_val is None:
                    missing_criteria.append(
                        RuleEvaluationDetail(
                            rule_id=selector.id,
                            field=b_field,
                            operator="branch_selector",
                            required_value="branch selection",
                            user_value=None,
                            passed=False,
                            missing_attribute=True,
                            raw_question=selector.raw_question,
                            reason=f"Profile missing branching field '{b_field}' to determine applicable criteria",
                        )
                    )
                else:
                    # Find child rules matching user's branch
                    # Children have parent_rule_id == selector.id
                    u_val_str = str(user_b_val).strip().lower()
                    active_branch_parent_id = selector.id
                    branch_evaluated = u_val_str

        # Filter rules to evaluate
        for rule in rules:
            # If this is the branch selector itself, record it and continue
            if rule.branch_field and rule.parent_rule_id is None:
                continue

            # If this rule belongs to a branch:
            if rule.parent_rule_id is not None:
                # Only evaluate if it belongs to the active branch selected by user
                if active_branch_parent_id and rule.parent_rule_id == active_branch_parent_id:
                    if branch_evaluated:
                        # Match branch_name (e.g. 'rural' vs 'urban')
                        rule_b_name = (rule.branch_name or "").strip().lower()
                        if rule_b_name and rule_b_name != branch_evaluated:
                            continue
                else:
                    # Skip other branches
                    continue

            eval_res = evaluate_single_rule(rule, profile)

            if eval_res.field == "unmapped" or eval_res.operator is None:
                unmapped_criteria.append(eval_res)
            elif eval_res.missing_attribute:
                missing_criteria.append(eval_res)
            elif eval_res.passed:
                passed_criteria.append(eval_res)
            else:
                failed_criteria.append(eval_res)

        # Determine overall eligibility
        if failed_criteria:
            eligible = False
            status = "ineligible"
            summary = f"Ineligible: Failed {len(failed_criteria)} criteria ({', '.join(c.field for c in failed_criteria[:3])})."
        elif missing_criteria:
            eligible = False
            status = "incomplete_profile"
            summary = f"Incomplete profile: Missing {len(missing_criteria)} attributes ({', '.join(c.field for c in missing_criteria[:3])})."
        elif unmapped_criteria and not passed_criteria:
            eligible = True
            status = "unmapped_criteria"
            summary = f"Conditional: {len(unmapped_criteria)} criteria require manual review (no deterministic rules found)."
        else:
            eligible = True
            status = "eligible"
            extra = f" ({len(unmapped_criteria)} advisory checks)" if unmapped_criteria else ""
            summary = f"Eligible: Passed all {len(passed_criteria)} deterministic criteria{extra}."

        return EvaluationResult(
            scheme_id=scheme.scheme_id,
            scheme_name=scheme.scheme_name,
            eligible=eligible,
            status=status,
            passed_criteria=passed_criteria,
            failed_criteria=failed_criteria,
            missing_criteria=missing_criteria,
            unmapped_criteria=unmapped_criteria,
            branch_evaluated=branch_evaluated,
            summary=summary,
        )

    def evaluate_all_schemes(
        self,
        profile: Union[Dict[str, Any], UserProfile],
    ) -> List[EvaluationResult]:
        """Evaluate citizen profile against all registered schemes in the DB."""
        if not self.db:
            raise ValueError("RuleEngine requires an active database session.")

        schemes = self.db.query(Scheme).all()
        return [self.evaluate_scheme_instance(s, profile) for s in schemes]
