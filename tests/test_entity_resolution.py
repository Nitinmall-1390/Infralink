"""
Phase 4: Comprehensive Entity Resolution Edge-Case Audit Suite.
Tests BOTH `backend/core/resolution_engine.py` AND
`backend2/backend2/entitynet-backend/app/services/matcher.py` + `resolution_engine.py`.
"""

import json
import sys
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

REPO_ROOT = Path(__file__).resolve().parent.parent
BACKEND2_DIR = REPO_ROOT / "backend2" / "backend2" / "entitynet-backend"

if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))
if str(BACKEND2_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND2_DIR))

from backend.db.models import Base as CoreBase, BusinessRecord as CoreRecord, UBIDProfile as CoreProfile, MatchLink as CoreLink, UBIDAlias, AuditLog as CoreAudit
from backend.core.resolution_engine import ResolutionEngine as CoreResolutionEngine

from app.models.entities import Base as B2Base, BusinessRecord as B2Record, UBIDProfile as B2Profile, MatchLink as B2Link
from app.services.matcher import EntityMatcher as B2Matcher, MERGE_THRESHOLD as B2_MERGE_THRESHOLD
from app.services.resolution_engine import ResolutionEngine as B2ResolutionEngine, ResolutionDecision


@pytest.fixture()
def core_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    CoreBase.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = Session()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


@pytest.fixture()
def b2_db():
    engine = create_engine("sqlite:///:memory:", connect_args={"check_same_thread": False})
    B2Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autocommit=False, autoflush=False)
    db = Session()
    try:
        yield db
    finally:
        db.close()
        engine.dispose()


class TestCoreResolutionEngine:
    """Edge cases A-K against backend/core/resolution_engine.py"""

    def test_exact_identifier_resolution_gst_pan_cin(self, core_db):
        engine = CoreResolutionEngine(core_db)

        r1 = engine.resolve_record(
            name="TechSolutions Private Limited",
            address="12th Floor, Cyber Towers, HITEC City, Hyderabad 500081",
            gstin="36AAACT1234F1Z5",
            phone="+91-9876543210",
            source_department="GST",
            source_record_id="GST-001",
        )
        assert r1.status == "NEW"
        assert r1.ubid.startswith("IN-")

        # Same business from Labour dept with only PAN + slight name variation -> RESOLVED
        r2 = engine.resolve_record(
            name="Tech Solutions Pvt. Ltd.",
            address="Cyber Towers, HITEC City, Hyderabad 500081",
            pan="AAACT1234F",
            source_department="LABOUR",
            source_record_id="LAB-009",
        )
        assert r2.status == "RESOLVED"
        assert r2.ubid == r1.ubid
        assert r2.confidence == 1.0

    def test_idempotency_after_stage1_and_stage2_matches(self, core_db):
        """
        AUDIT CHECK: Re-submitting the SAME source_record_id + source_department
        MUST hit IDEMPOTENT_SOURCE_RECORD_MATCH even when originally matched in Stage 1 or 2
        (not create duplicate BusinessRecord rows).
        """
        engine = CoreResolutionEngine(core_db)
        r1 = engine.resolve_record(
            name="Bharat Engineering Works",
            address="Phase 2 Pimpri Pune 411018",
            pan="AAACB1111C",
            source_department="GST",
            source_record_id="G-100",
        )
        r2 = engine.resolve_record(
            name="Bharat Engg Works",
            address="Pimpri Pune 411018",
            pan="AAACB1111C",
            source_department="LABOUR",
            source_record_id="L-200",
        )
        assert r2.status == "RESOLVED"
        assert r2.ubid == r1.ubid

        # Re-submit L-200 from LABOUR -> must be idempotent & keep record count = 2
        r2_repeat = engine.resolve_record(
            name="Bharat Engg Works",
            address="Pimpri Pune 411018",
            pan="AAACB1111C",
            source_department="LABOUR",
            source_record_id="L-200",
        )
        assert r2_repeat.ubid == r1.ubid
        assert r2_repeat.decision_path == "IDEMPOTENT_SOURCE_RECORD_MATCH", (
            f"Expected IDEMPOTENT_SOURCE_RECORD_MATCH, got {r2_repeat.decision_path}"
        )
        count = core_db.query(CoreRecord).count()
        assert count == 2, f"Expected 2 records after idempotent replay, got {count}"

    def test_conflicting_hard_ids_never_merge(self, core_db):
        """Test B: Same name & exact same address, DIFFERENT PAN/GSTIN -> must NEVER merge."""
        engine = CoreResolutionEngine(core_db)
        r1 = engine.resolve_record(
            name="Sharma Electronics Pvt Ltd",
            address="124 Brigade Road, Bangalore 560001",
            gstin="29AAAAA1111A1Z5",
            source_department="GST",
        )
        r2 = engine.resolve_record(
            name="Sharma Electronics Pvt Ltd",
            address="124 Brigade Road, Bangalore 560001",
            gstin="29BBBBB2222B1Z6",
            source_department="MUNICIPAL",
        )
        assert r2.ubid != r1.ubid
        assert r2.status == "NEW"

    def test_internal_pan_gstin_mismatch_rejected(self, core_db):
        """Self-contradictory input where supplied PAN != PAN embedded in GSTIN."""
        engine = CoreResolutionEngine(core_db)
        with pytest.raises(ValueError):
            engine.resolve_record(
                name="Mismatch Corp",
                pan="AAAAA1111A",
                gstin="29BBBBB2222B1Z5",
            )

    def test_different_cities_pincodes_with_similar_name_must_not_auto_merge(self, core_db):
        """
        Test B (False-positive prevention from real DB evidence):
        'Anupama Group' in Theni (625531) vs 'Anupam Group' in Bangalore (560084)
        or 'My Industries Pvt Ltd' Mumbai (400063) vs 'My Traders Pvt Ltd' Delhi (110076)
        must NEVER auto-merge into one UBID!
        """
        engine = CoreResolutionEngine(core_db)
        r1 = engine.resolve_record(
            name="My Industries Private Limited",
            address="2/7 Goregaon West, Mumbai, Maharashtra 400063",
            source_department="MCA",
        )
        r2 = engine.resolve_record(
            name="My Traders Private Limited",
            address="435 Pkt A Sarita Vihar, New Delhi 110076",
            source_department="GST",
        )
        assert r2.status != "RESOLVED" and r2.ubid != r1.ubid, (
            f"False positive merge across Mumbai vs Delhi: status={r2.status}, evidence={r2.match_evidence}"
        )

    def test_different_numbered_entities_must_not_auto_merge(self, core_db):
        """
        Numbered branches/units/locals ('Unit 1' vs 'Unit 2', 'Local 882' vs 'Local 860')
        must NOT auto-merge even when names look textually very similar.
        """
        engine = CoreResolutionEngine(core_db)
        r1 = engine.resolve_record(
            name="Ironworkers Local Union 882",
            address="2452 Harding Avenue, Chicago 60647",
            source_department="S1",
        )
        r2 = engine.resolve_record(
            name="Ironworkers Local Union 860 LLC",
            address="785 Boyer Street, Dubuque 52001",
            source_department="S1",
        )
        assert r2.status != "RESOLVED" and r2.ubid != r1.ubid

    def test_same_name_empty_address_must_not_blindly_auto_merge(self, core_db):
        """
        When addresses and hard IDs are both missing, two homonyms in different states/depts
        should at most go to NEEDS_REVIEW, NOT silently AUTO_MERGE at 100%.
        """
        engine = CoreResolutionEngine(core_db)
        r1 = engine.resolve_record(
            name="National Traders",
            address=None,
            source_department="MUNICIPAL_KA",
        )
        r2 = engine.resolve_record(
            name="National Traders",
            address=None,
            source_department="MUNICIPAL_MH",
        )
        assert r2.status != "RESOLVED", (
            f"Ambiguous empty-address homonym blindly auto-merged without evidence: {r2.to_dict()}"
        )

    def test_transliteration_plus_same_pincode_resolves(self, core_db):
        """Test C: Spelling/transliteration variant at same street & pincode should link."""
        engine = CoreResolutionEngine(core_db)
        r1 = engine.resolve_record(
            name="Sharma Electronics Private Limited",
            address="124 Brigade Road, Bangalore 560001",
            source_department="GST",
        )
        r2 = engine.resolve_record(
            name="Sarma Electronics Pvt. Ltd.",
            address="124 Brigade Rd, Bengaluru 560001",
            source_department="LABOUR",
        )
        assert r2.ubid == r1.ubid or r2.status in ("RESOLVED", "NEEDS_REVIEW")

    def test_missing_name_raises_value_error(self, core_db):
        engine = CoreResolutionEngine(core_db)
        with pytest.raises(ValueError):
            engine.resolve_record(name="   ")


class TestEntityNetBackend2MatcherAndThresholds:
    """Tests for backend2/backend2/entitynet-backend matcher & thresholds."""

    def test_threshold_alignment_with_thresholds_json(self):
        """
        AUDIT CHECK (Test H): data/thresholds.json specifies auto_merge = 0.85,
        pending_review_min = 0.70. Verify backend2 matcher aligns with thresholds.json!
        """
        cfg = json.loads((REPO_ROOT / "data" / "thresholds.json").read_text(encoding="utf-8"))
        expected_auto_merge = cfg["thresholds"]["auto_merge"]
        assert B2_MERGE_THRESHOLD >= expected_auto_merge, (
            f"EntityNet matcher MERGE_THRESHOLD={B2_MERGE_THRESHOLD} disagrees with "
            f"data/thresholds.json auto_merge={expected_auto_merge} (causes massive false-positive merges)"
        )

    def test_b2_matcher_rejects_cross_city_false_positive(self, b2_db):
        """
        Reproduces the exact real-DB false positive bug:
        Anupama Group (Theni, TN) vs Anupam Industries Group (Laxmi Colony, Rajasthan).
        Must NEVER score >= AUTO_MERGE!
        """
        matcher = B2Matcher(b2_db)
        r1 = B2Record(
            id="r1",
            name="Anupama Group",
            normalized_name="anupama group",
            address="Jawahar Main Road, No.14, Theni, Tamil Nadu",
            normalized_address="jawahar main road no 14 theni tamil nadu",
            name_key="anu",
            phonetic_key="A515",
            source_department="S1",
        )
        r2 = B2Record(
            id="r2",
            name="Anupam Industries Group",
            normalized_name="anupam industry group",
            address="501, Mohini Homes, Laxmi Colony, Nr Bharatpur, Rajasthan",
            normalized_address="501 mohini homes laxmi colony near bharatpur rajasthan",
            name_key="anu",
            phonetic_key="A515",
            source_department="S1",
        )
        score = matcher.calculate_similarity(r1, r2)
        assert score < 0.70, (
            f"False positive score={score} >= 0.70 for completely unrelated cross-state companies!"
        )

    def test_b2_resolution_engine_persists_new_and_review_records(self, b2_db):
        """
        AUDIT CHECK: backend2 ResolutionEngine must persist NEW_UBID entities to DB
        so calling resolve() twice does NOT mint two different random UBIDs, AND
        PENDING_REVIEW must NOT insert literal record_1_id='temp' into match_links!
        """
        eng = B2ResolutionEngine(b2_db)
        res1 = eng.resolve(
            name="Apex Precision Gears Pvt Ltd",
            address="Plot 10 MIDC Bhosari Pune 411026",
            source_department="GST",
        )
        assert res1.ubid is not None

        res2 = eng.resolve(
            name="Apex Precision Gears Pvt Ltd",
            address="Plot 10 MIDC Bhosari Pune 411026",
            source_department="MUNICIPAL",
        )
        assert res2.ubid == res1.ubid, (
            f"B2 ResolutionEngine failed to persist first entity: second call returned different UBID "
            f"{res2.ubid} vs {res1.ubid} (decision={res2.decision})"
        )

        # Ensure no orphaned match_links with literal 'temp' exist
        temp_links = b2_db.query(B2Link).filter(B2Link.record_1_id == "temp").count()
        assert temp_links == 0
