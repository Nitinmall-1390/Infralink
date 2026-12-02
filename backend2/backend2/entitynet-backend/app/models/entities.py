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
)
from sqlalchemy.orm import declarative_base

Base = declarative_base()


class BusinessRecord(Base):
    """
    Core structured entity record loaded from department/jurisdiction sources.
    Supports multi-source ingestion with idempotent deduplication via (source_record_id, source_department).
    """
    __tablename__ = "business_records"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_record_id = Column(String, index=True, nullable=True)
    source_department = Column(String, index=True, nullable=False, default="Unknown")
    name = Column(String, nullable=False, index=True)
    normalized_name = Column(String, index=True, nullable=True)
    address = Column(Text, nullable=True)
    normalized_address = Column(Text, nullable=True)
    country = Column(String, index=True, nullable=True)
    name_key = Column(String(16), index=True, nullable=True)
    phonetic_key = Column(String(16), index=True, nullable=True)

    # Identifiers (null if not in source dataset - never fabricated)
    phone = Column(String, nullable=True)
    pan = Column(String, nullable=True)
    gst = Column(String, nullable=True)

    # Assigned canonical identity
    ubid = Column(String, index=True, nullable=True)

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
    )


class EntityProfile(Base):
    """
    Authoritative Unified Business Identification (UBID) profile ("Golden Record").
    Consolidates multiple department records under a single identifier.
    """
    __tablename__ = "ubid_profiles"

    ubid = Column(String, primary_key=True)
    canonical_name = Column(String, nullable=False)
    canonical_address = Column(Text, nullable=True)
    anchor_type = Column(String, default="HASH")  # PAN, GST, HASH, NAME
    anchor_value = Column(String, nullable=True)
    status = Column(String, default="INSUFFICIENT_TEMPORAL_DATA")  # ACTIVE, DORMANT, CLOSED, INSUFFICIENT_TEMPORAL_DATA
    risk_score = Column(Float, default=0.0)
    source_departments = Column(JSON, default=list)
    record_ids = Column(JSON, default=list)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow)


# Alias for backward-compatibility with existing routes
UBIDProfile = EntityProfile


class MatchLink(Base):
    """
    Pairwise similarity link evaluated between candidate business records.
    """
    __tablename__ = "match_links"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    record_1_id = Column(String, index=True, nullable=False)
    record_2_id = Column(String, index=True, nullable=False)
    similarity_score = Column(Float, nullable=False)
    decision = Column(String, nullable=False)  # AUTO_MERGE, PENDING_REVIEW, REJECTED, DEFERRED, SKIPPED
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
    )


class Event(Base):
    """
    Filing or activity event linked to an entity or orphaned.
    """
    __tablename__ = "events"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    ubid = Column(String, index=True, nullable=True)
    business_name = Column(String, nullable=True)
    department = Column(String, nullable=True)
    event_type = Column(String, nullable=True)
    event_date = Column(DateTime, nullable=True)
    description = Column(Text, nullable=True)
    raw_data = Column(JSON, nullable=True)


class AuditLog(Base):
    """
    Immutable compliance audit trail tracking all AI and human review actions.
    """
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True, autoincrement=True)
    entity_id = Column(String, index=True, nullable=False)
    action = Column(String, nullable=False)
    details = Column(JSON, nullable=True)
    actor = Column(String, default="SYSTEM")
    created_at = Column(DateTime, default=datetime.utcnow)


class Notification(Base):
    """
    Persistent system alert notifications.
    """
    __tablename__ = "notifications"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    type = Column(String, nullable=False)
    message = Column(Text, nullable=False)
    severity = Column(String, default="info")  # info, warning, critical
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)


class GraphEdge(Base):
    """
    Knowledge Graph edges connecting UBID profiles.
    
    Edge types:
    - SAME_AS: Two UBIDs represent the same entity (merged)
    - RELATED_TO: Business relationship (supplier, customer, subsidiary)
    - SHARES_ADDRESS: Entities sharing same address
    - SHARES_PHONE: Entities sharing same phone
    - SHARES_DIRECTOR: Entities sharing same director/officer
    - PARENT_OF: Corporate parent relationship
    - SUBSIDIARY_OF: Corporate subsidiary relationship
    - GUARANTOR_FOR: Financial guarantee relationship
    """
    __tablename__ = "graph_edges"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    source_ubid = Column(String, index=True, nullable=False)
    target_ubid = Column(String, index=True, nullable=False)
    edge_type = Column(String, nullable=False, index=True)  # SAME_AS, RELATED_TO, etc.
    weight = Column(Float, default=1.0)  # Confidence/strength 0-1
    evidence = Column(JSON, nullable=True)  # Supporting evidence
    source = Column(String, nullable=True)  # Source of this edge (MATCHER, CLUSTERER, MANUAL, EXTERNAL)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_graph_edge_source_target", "source_ubid", "target_ubid"),
        Index("ix_graph_edge_type", "edge_type"),
    )
