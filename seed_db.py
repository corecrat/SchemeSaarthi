"""
Database seeding script for SchemeSaarthi AI (Module 2).
Ingests all validated JSON scheme files from data/structured/ into SQLite/PostgreSQL.
Populates schemes, eligibility_rules, and extraction_audit_logs tables.
"""

import json
import logging
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List

from database import init_db, SessionLocal, engine
from models import Scheme, EligibilityRuleModel, ExtractionAuditLog

logging.basicConfig(level=logging.INFO, format="%(asctime)s  %(levelname)-8s %(message)s")
log = logging.getLogger("seed_db")

DATA_STRUCTURED_DIR = Path("data/structured")
MANIFEST_PATH = Path("data/manifest.json")


def _ingest_rule(
    db,
    scheme_id: str,
    rule_data: Dict[str, Any],
    order: int,
    parent_rule_id: int = None,
    branch_field: str = None,
    branch_name: str = None,
) -> int:
    """Recursively creates an EligibilityRuleModel and any nested branch child rules."""
    # Check if this is a branching rule container
    is_branch = "branch_field" in rule_data or "branches" in rule_data

    if is_branch:
        bf = rule_data.get("branch_field") or branch_field
        # Insert parent branching selector rule
        parent_model = EligibilityRuleModel(
            scheme_id=scheme_id,
            field=bf or "branch_selector",
            operator="branch_selector",
            value=list(rule_data.get("branches", {}).keys()),
            raw_question=rule_data.get("raw_question"),
            note=rule_data.get("note"),
            branch_field=bf,
            branch_name=None,
            parent_rule_id=parent_rule_id,
            rule_order=order,
        )
        db.add(parent_model)
        db.flush()

        # Ingest branch children
        child_order = 0
        total_inserted = 1
        for b_name, b_rules in rule_data.get("branches", {}).items():
            for child_r in b_rules:
                child_order += 1
                total_inserted += _ingest_rule(
                    db,
                    scheme_id=scheme_id,
                    rule_data=child_r,
                    order=child_order,
                    parent_rule_id=parent_model.id,
                    branch_field=bf,
                    branch_name=b_name,
                )
        return total_inserted

    # Normal rule or unmapped rule
    field = rule_data.get("field", "unmapped")
    operator = rule_data.get("operator")
    value = rule_data.get("value")
    raw_question = rule_data.get("raw_question")
    note = rule_data.get("note")

    model = EligibilityRuleModel(
        scheme_id=scheme_id,
        field=field,
        operator=operator,
        value=value,
        raw_question=raw_question,
        note=note,
        branch_field=branch_field,
        branch_name=branch_name,
        parent_rule_id=parent_rule_id,
        rule_order=order,
    )
    db.add(model)
    db.flush()
    return 1


def seed_database(db_session=None) -> Dict[str, int]:
    """
    Reads all JSON files in data/structured/ and writes them into the DB.
    Idempotent: updates existing schemes and replaces their rules.
    """
    db = db_session or SessionLocal()
    close_at_end = db_session is None

    try:
        init_db()

        # Load manifest if available
        manifest_data = {}
        if MANIFEST_PATH.exists():
            try:
                manifest_data = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
            except Exception as e:
                log.warning("Could not read manifest: %s", e)

        scheme_files = sorted(list(DATA_STRUCTURED_DIR.glob("*.json")))
        if not scheme_files:
            log.warning("No structured scheme files found in %s", DATA_STRUCTURED_DIR)
            return {"schemes": 0, "rules": 0}

        log.info("Found %d structured scheme files in %s", len(scheme_files), DATA_STRUCTURED_DIR)

        schemes_count = 0
        rules_count = 0

        for file_path in scheme_files:
            try:
                data = json.loads(file_path.read_text(encoding="utf-8"))
            except Exception as e:
                log.error("Failed to parse %s: %s", file_path, e)
                continue

            scheme_id = data.get("scheme_id")
            if not scheme_id:
                continue

            # Check if scheme exists
            scheme = db.query(Scheme).filter(Scheme.scheme_id == scheme_id).first()
            if not scheme:
                scheme = Scheme(scheme_id=scheme_id, scheme_name=data.get("scheme_name", scheme_id))
                db.add(scheme)

            # Update scheme metadata
            scheme.scheme_name = data.get("scheme_name", scheme_id)
            scheme.level = data.get("level")
            scheme.state = data.get("state")
            scheme.category = data.get("category")
            scheme.tier = data.get("tier")
            scheme.status = data.get("status", "unverified")
            scheme.eligibility_notes = data.get("eligibility_notes")
            scheme.benefits = data.get("benefits")
            scheme.documents_required = data.get("documents_required")
            scheme.application = data.get("application")
            scheme.source_urls = data.get("source_urls")
            scheme.last_verified = data.get("last_verified")
            scheme.pipeline_meta = data.get("_pipeline_meta")

            db.flush()

            # Remove existing rules for clean idempotent update
            db.query(EligibilityRuleModel).filter(EligibilityRuleModel.scheme_id == scheme_id).delete()
            db.flush()

            # Ingest rules
            order = 0
            for r_data in data.get("eligibility_rules", []):
                order += 1
                inserted = _ingest_rule(db, scheme_id, r_data, order=order)
                rules_count += inserted

            # Ingest audit log from manifest if present
            m_entry = manifest_data.get(scheme_id)
            if m_entry:
                audit_log = ExtractionAuditLog(
                    scheme_id=scheme_id,
                    timestamp=datetime.now(),
                    outcome=m_entry.get("outcome", "unknown"),
                    slug=m_entry.get("slug"),
                    schema_questions_count=m_entry.get("schema_questions_count", 0),
                    eligibility_rules_count=m_entry.get("eligibility_rules_count", 0),
                    unmapped_rules_count=m_entry.get("unmapped_rules_count", 0),
                    safety_checks=m_entry.get("safety_net_checks"),
                    notes=m_entry.get("notes"),
                )
                db.add(audit_log)

            schemes_count += 1

        db.commit()
        log.info("Database seeding complete! Ingested %d schemes and %d rules.", schemes_count, rules_count)
        return {"schemes": schemes_count, "rules": rules_count}

    except Exception as e:
        db.rollback()
        log.error("Database seeding failed: %s", e)
        raise
    finally:
        if close_at_end:
            db.close()


if __name__ == "__main__":
    seed_database()
