"""
Infralink Database Models (SQLAlchemy 2.0 / PostgreSQL & SQLite compatible).
National-scale master business identity registry schema.
"""

import uuid
from datetime import datetime
from sqlalchemy import (
    Column,
    String,
    Float,
    DateTime,
    Integer,
    JSON,
    Text,
    Boolean,
    UniqueConstraint,
    Index,
    ForeignKey,
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class BusinessRecord(Base):
    """
    Department/Jurisdiction raw record ingested from GST, MCA, FSSAI, Tax Invoices, etc.
    """
    __tablename__ = "business_records"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_record_id = Column(String, index=True, nullable=True)
    source_department = Column(String, index=True, nullable=False, default="Unknown")
    name = Column(String, nullable=False, index=True)
    normalized_name = Column(String, index=True, nullable=True)
    address = Column(Text, nullable=True)
    normalized_address = Column(Text, nullable=True)
    country = Column(String, index=True, nullable=True, default="IN")
    name_key = Column(String(32), index=True, nullable=True)
    phonetic_key = Column(String(16), index=True, nullable=True)

    # Identifiers
    phone = Column(String(20), index=True, nullable=True)
    pan = Column(String(10), index=True, nullable=True)
    gst = Column(String(15), index=True, nullable=True)

    # Assigned National Canonical Identity
    ubid = Column(String(32), index=True, nullable=True)

    # Raw metadata & audit
    raw_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint(
            "source_record_id",
            "source_department",
            name="uq_source_record_dept",
        ),
        Index("ix_blocking_keys", "name_key", "phonetic_key"),
        Index("ix_phone_blocking", "phone"),
        Index("ix_pan_blocking", "pan"),
        Index("ix_gst_blocking", "gst"),
    )


class UBIDProfile(Base):
    """
    National Golden Record representing a single real-world business entity.
    Identified by national UBID (format: IN-XXXXXXXXXXXXC).
    """
    __tablename__ = "ubid_profiles"

    ubid = Column(String(32), primary_key=True)
    canonical_name = Column(String, nullable=False, index=True)
    canonical_address = Column(Text, nullable=True)
    anchor_type = Column(String(20), default="NAME")  # PAN, GST, CIN, FSSAI, NAME
    anchor_value = Column(String(64), index=True, nullable=True)
    status = Column(String(32), default="ACTIVE")  # ACTIVE, PROVISIONAL, DORMANT, MERGED, CLOSED
    risk_score = Column(Float, default=0.0)
    source_departments = Column(JSON, default=list)
    record_ids = Column(JSON, default=list)
    parent_ubid = Column(String(32), index=True, nullable=True)  # Cross-state legal entity link
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_profile_anchor", "anchor_type", "anchor_value"),
    )


# Alias EntityProfile for backwards compatibility
EntityProfile = UBIDProfile


class MatchLink(Base):
    """
    Pairwise similarity link evaluated between candidate business records.
    """
    __tablename__ = "match_links"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    record_1_id = Column(String, index=True, nullable=False)
    record_2_id = Column(String, index=True, nullable=False)
    similarity_score = Column(Float, nullable=False)
    decision = Column(String(32), index=True, nullable=False)  # AUTO_MERGE, PENDING_REVIEW, REJECTED, DEFERRED, SKIPPED
    decision_reason = Column(Text, nullable=True)
    matched_fields = Column(
        JSON,
        default=lambda: {
            "fields": ["name", "address"],
            "breakdown": {},
        },
    )
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_match_pairs", "record_1_id", "record_2_id"),
        Index("ix_match_decision", "decision"),
    )


class UBIDAlias(Base):
    """
    Canonical redirection table for merged UBIDs (never hard-delete).
    Resolves old_ubid -> canonical_ubid.
    """
    __tablename__ = "ubid_aliases"

    id = Column(Integer, primary_key=True, autoincrement=True)
    old_ubid = Column(String(32), unique=True, index=True, nullable=False)
    canonical_ubid = Column(String(32), index=True, nullable=False)
    merged_at = Column(DateTime, default=datetime.utcnow)
    merged_by = Column(String(64), default="SYSTEM")
    reason = Column(Text, nullable=True)


class EntityGraphEdge(Base):
    """
    Knowledge Graph edge between two businesses or between business & counterparty.
    """
    __tablename__ = "entity_graph_edges"

    id = Column(Integer, primary_key=True, autoincrement=True)
    source_ubid = Column(String(32), index=True, nullable=False)
    target_ubid = Column(String(32), index=True, nullable=False)
    relationship_type = Column(String(32), index=True, nullable=False)  # SHARED_DIRECTOR, SHARED_ADDRESS, SHARED_PHONE, SHARED_PAN, BUYER_SUPPLIER
    weight = Column(Float, default=1.0)
    evidence = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index("ix_graph_edge_pair", "source_ubid", "target_ubid"),
    )


class Event(Base):
    """
    Compliance filings, licenses, and tax events linked to an entity.
    """
    __tablename__ = "events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ubid = Column(String(32), index=True, nullable=True)
    business_name = Column(String, nullable=True)
    department = Column(String(64), index=True, nullable=True)
    event_type = Column(String(64), index=True, nullable=True)
    event_date = Column(DateTime, nullable=True)
    description = Column(Text, nullable=True)
    raw_data = Column(JSON, nullable=True)


class AuditLog(Base):
    """
    Immutable compliance audit trail tracking all AI and human resolution actions.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String(64), index=True, nullable=False)
    action = Column(String(64), nullable=False)
    details = Column(JSON, nullable=True)
    actor = Column(String(64), default="SYSTEM")
    created_at = Column(DateTime, default=datetime.utcnow)


class Notification(Base):
    """
    System and reviewer notifications.
    """
    __tablename__ = "notifications"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    type = Column(String(32), nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String(16), default="info")
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)
