"""
SQLAlchemy ORM models for SchemeSaarthi AI.
Defines tables:
- schemes
- eligibility_rules
- user_profiles
- extraction_audit_logs
"""

import uuid
from datetime import datetime
from sqlalchemy import (
    Column,
    String,
    Integer,
    Float,
    Boolean,
    Text,
    DateTime,
    ForeignKey,
    JSON,
    Index,
)
from sqlalchemy.orm import relationship

from database import Base


class Scheme(Base):
    __tablename__ = "schemes"

    scheme_id = Column(String(50), primary_key=True, index=True)
    scheme_name = Column(String(255), nullable=False, index=True)
    level = Column(String(50), nullable=True)  # Central / State
    state = Column(String(100), nullable=True, index=True)
    category = Column(String(100), nullable=True, index=True)
    tier = Column(String(50), nullable=True)  # priority / extended
    status = Column(String(50), nullable=True, default="unverified")
    
    eligibility_notes = Column(Text, nullable=True)
    benefits = Column(JSON, nullable=True)
    documents_required = Column(JSON, nullable=True)
    application = Column(JSON, nullable=True)
    source_urls = Column(JSON, nullable=True)
    last_verified = Column(String(50), nullable=True)
    pipeline_meta = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    # Relationships
    rules = relationship("EligibilityRuleModel", back_populates="scheme", cascade="all, delete-orphan", order_by="EligibilityRuleModel.rule_order")
    audit_logs = relationship("ExtractionAuditLog", back_populates="scheme", cascade="all, delete-orphan")

    def __repr__(self):
        return f"<Scheme(id='{self.scheme_id}', name='{self.scheme_name}')>"


class EligibilityRuleModel(Base):
    __tablename__ = "eligibility_rules"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_id = Column(String(50), ForeignKey("schemes.scheme_id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Rule definition
    field = Column(String(100), nullable=False, index=True)  # e.g. age, annual_income, unmapped
    operator = Column(String(50), nullable=True)  # >=, <=, equals, in_any, between, etc.
    value = Column(JSON, nullable=True)  # Can store number, string, array, or bool
    raw_question = Column(Text, nullable=True)
    note = Column(Text, nullable=True)
    
    # Branching rule support
    branch_field = Column(String(100), nullable=True)  # e.g. application_type, area_of_residence
    branch_name = Column(String(150), nullable=True)  # e.g. rural, urban, new_enterprise
    parent_rule_id = Column(Integer, ForeignKey("eligibility_rules.id", ondelete="CASCADE"), nullable=True)

    rule_order = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Relationships
    scheme = relationship("Scheme", back_populates="rules")
    parent_rule = relationship("EligibilityRuleModel", remote_side=[id], backref="child_rules")

    __table_args__ = (
        Index("ix_rules_scheme_field", "scheme_id", "field"),
    )

    def __repr__(self):
        return f"<EligibilityRule(id={self.id}, scheme='{self.scheme_id}', field='{self.field}', op='{self.operator}')>"


class UserProfile(Base):
    __tablename__ = "user_profiles"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    external_user_id = Column(String(100), unique=True, nullable=True, index=True)
    name = Column(String(200), nullable=True)
    
    # Core demographic columns for indexing / fast querying
    age = Column(Integer, nullable=True, index=True)
    gender = Column(String(50), nullable=True, index=True)
    state = Column(String(100), nullable=True, index=True)
    annual_income = Column(Float, nullable=True, index=True)
    occupation = Column(String(100), nullable=True, index=True)
    social_category = Column(String(50), nullable=True, index=True)
    marital_status = Column(String(50), nullable=True)
    disability_status = Column(Boolean, nullable=True)
    disability_percentage = Column(Float, nullable=True)
    
    # Flexible JSON storage for all canonical profile attributes defined in config/profile_schema.json
    profile_data = Column(JSON, nullable=False, default=dict)

    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)

    def get_attr(self, field_name: str):
        """Retrieve an attribute from direct column or nested profile_data dict."""
        if hasattr(self, field_name) and getattr(self, field_name) is not None and field_name not in ("id", "profile_data", "created_at", "updated_at"):
            return getattr(self, field_name)
        if isinstance(self.profile_data, dict):
            # Support dot notation e.g. "family_deceased_breadwinner.occurred"
            if "." in field_name:
                parts = field_name.split(".")
                curr = self.profile_data
                for p in parts:
                    if isinstance(curr, dict) and p in curr:
                        curr = curr[p]
                    else:
                        return None
                return curr
            return self.profile_data.get(field_name)
        return None

    def __repr__(self):
        return f"<UserProfile(id='{self.id}', name='{self.name}')>"


class ExtractionAuditLog(Base):
    __tablename__ = "extraction_audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    scheme_id = Column(String(50), ForeignKey("schemes.scheme_id", ondelete="CASCADE"), nullable=False, index=True)
    timestamp = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    outcome = Column(String(50), nullable=False)  # success, partial, unresolved, failed
    slug = Column(String(150), nullable=True)
    
    schema_questions_count = Column(Integer, default=0)
    eligibility_rules_count = Column(Integer, default=0)
    unmapped_rules_count = Column(Integer, default=0)
    
    safety_checks = Column(JSON, nullable=True)  # coverage_gap, ungrounded_values, etc.
    notes = Column(JSON, nullable=True)

    # Relationships
    scheme = relationship("Scheme", back_populates="audit_logs")

    def __repr__(self):
        return f"<ExtractionAuditLog(scheme='{self.scheme_id}', outcome='{self.outcome}')>"
