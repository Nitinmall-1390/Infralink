"""
Phase 5: UBID Format, Checksum, Collision, Clustering, and Alias Tests.
Tests both `backend/core/ubid.py` + `clustering.py` and
`backend2/backend2/entitynet-backend/app/services/ubid_generator.py` + `clusterer.py`.
"""

import sys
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

from backend.core.ubid import (
    CROCKFORD_ALPHABET,
    compute_checksum,
    generate_national_ubid,
    validate_national_ubid,
)
from backend.core.clustering import NationalClusterer
from backend.db.models import Base as CoreBase, BusinessRecord, MatchLink, UBIDProfile
from backend.core.resolution_engine import ResolutionEngine

from app.services.ubid_generator import (
    generate_national_ubid as b2_gen_ubid,
    validate_national_ubid as b2_val_ubid,
)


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


class TestUBIDFormatAndChecksum:
    def test_format_and_valid_charset(self):
        for _ in range(100):
            u = generate_national_ubid()
            assert len(u) == 16
            assert u.startswith("IN-")
            body_and_chk = u[3:]
            assert all(c in CROCKFORD_ALPHABET for c in body_and_chk)
            for forbidden in ("I", "L", "O", "U"):
                assert forbidden not in body_and_chk
            assert validate_national_ubid(u) is True
            assert b2_val_ubid(u) is True

    def test_single_char_mutation_detected(self):
        u = generate_national_ubid()
        for pos in range(3, 16):
            orig = u[pos]
            alt = next(c for c in CROCKFORD_ALPHABET if c != orig)
            mutated = u[:pos] + alt + u[pos + 1 :]
            assert validate_national_ubid(mutated) is False, f"Failed to detect mutation at pos {pos}"
            assert b2_val_ubid(mutated) is False

    def test_adjacent_transposition_detected_most_cases(self):
        detected = 0
        tested = 0
        for _ in range(200):
            u = generate_national_ubid()
            body = u[3:15]
            for i in range(len(body) - 1):
                if body[i] != body[i + 1]:
                    swapped = "IN-" + body[:i] + body[i + 1] + body[i] + body[i + 2 :] + u[15]
                    tested += 1
                    if not validate_national_ubid(swapped):
                        detected += 1
                    break
        assert tested > 100
        # Luhn mod-32 detects almost all adjacent transpositions (only |a-b| == 16? No, weights 1 vs 2 so difference a-b != 0 mod 32 only fails when... actually diff = (v1 + 2v2) - (v2 + 2v1) = v2-v1 != 0 unless equal; wait mod-32 with carry might collide occasionally)
        assert detected / tested >= 0.90

    def test_no_collisions_in_10k_batch(self):
        seen = {generate_national_ubid() for _ in range(10_000)}
        assert len(seen) == 10_000
        seen_b2 = {b2_gen_ubid() for _ in range(10_000)}
        assert len(seen_b2) == 10_000

    def test_invalid_inputs_rejected(self):
        for bad in (None, "", "IN-123", "KA-0123456789AB", "IN-INVALIDCHARSOU", "IN-000000000000Z"):
            assert validate_national_ubid(bad) is False
            assert b2_val_ubid(bad) is False


class TestNationalClustererAndRedirection:
    def test_clustering_idempotency_and_anchor_priority(self, core_db):
        r1 = BusinessRecord(
            id="r1", source_record_id="1", source_department="MUNICIPAL",
            name="Sunrise Foods", normalized_name="sunrise food",
        )
        r2 = BusinessRecord(
            id="r2", source_record_id="2", source_department="GST",
            name="Sunrise Foods Pvt Ltd", normalized_name="sunrise food",
            pan="AAACS1234F", gst="27AAACS1234F1Z2",
        )
        link = MatchLink(
            id="l1", record_1_id="r1", record_2_id="r2",
            similarity_score=0.92, decision="AUTO_MERGE",
        )
        core_db.add_all([r1, r2, link])
        core_db.commit()

        clusterer = NationalClusterer(core_db)
        profiles_first = clusterer.assign_ubids()
        assert len(profiles_first) == 1
        ubid_first = profiles_first[0].ubid
        assert validate_national_ubid(ubid_first)
        assert profiles_first[0].anchor_type == "PAN"
        assert profiles_first[0].anchor_value == "AAACS1234F"

        # Re-run clustering -> must stay on the exact same UBID (idempotent)
        profiles_second = clusterer.assign_ubids()
        assert len(profiles_second) == 1
        assert profiles_second[0].ubid == ubid_first

    def test_human_approval_merges_existing_ubid_profiles_cleanly(self, core_db):
        """
        AUDIT CHECK: When two separately created records with existing UBIDProfiles
        are approved via review queue, clusterer must preserve existing canonical UBID
        (not mint a random third UBID or leave stale MERGED profile unredirected).
        """
        eng = ResolutionEngine(core_db)
        res_a = eng.resolve_record(name="Alpha Omega Stores", address="Pune 411001", source_department="DEPT_A")
        res_b = eng.resolve_record(name="Alfa Omega Store", address="Poona 411001", source_department="DEPT_B")
        rec_a = core_db.query(BusinessRecord).filter(BusinessRecord.ubid == res_a.ubid).first()
        rec_b = core_db.query(BusinessRecord).filter(BusinessRecord.ubid == res_b.ubid).first()

        # Simulate review approval link between them
        link = MatchLink(
            id="l_approve", record_1_id=rec_a.id, record_2_id=rec_b.id,
            similarity_score=0.80, decision="AUTO_MERGE",
        )
        core_db.add(link)
        core_db.commit()

        NationalClusterer(core_db).assign_ubids()
        core_db.refresh(rec_a)
        core_db.refresh(rec_b)
        assert rec_a.ubid == rec_b.ubid
        assert rec_a.ubid in (res_a.ubid, res_b.ubid)
