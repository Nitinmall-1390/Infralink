#!/usr/bin/env python3
"""
Task 7 - Final Sanity Validation Report
Run after ingestion + matching + clustering to verify end-to-end pipeline.

Usage:
  py -3.11 scripts/validate.py
"""
import sys
from pathlib import Path

SCRIPT_DIR  = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

from app.models.database import SessionLocal, engine
from app.models.entities import Base, BusinessRecord, UBIDProfile, MatchLink, Event
from app.services.siamese_model import SiameseMatcher
import sqlite3

Base.metadata.create_all(bind=engine)

PASS = "[PASS]"
FAIL = "[FAIL]"
WARN = "[WARN]"



def check(label, result, expected=None, warn_only=False):
    if expected is None:
        status = PASS if result else (WARN if warn_only else FAIL)
    else:
        status = PASS if result >= expected else (WARN if warn_only else FAIL)
    print(f"  {status}  {label}: {result}")
    return status in (PASS, WARN)


def main():
    print("=" * 70)
    print(">>> INFRALINK - PIPELINE SANITY VALIDATION REPORT")
    print("=" * 70)

    db = SessionLocal()
    all_pass = True

    # ── 1. Ingestion ──────────────────────────────────────────────────────
    print("\n[1] Ingestion")
    record_count = db.query(BusinessRecord).count()
    p = check("BusinessRecord rows",      record_count,  expected=1_000_000)
    all_pass = all_pass and p
    check("Records with normalized_name",
          db.query(BusinessRecord).filter(BusinessRecord.normalized_name.isnot(None)).count(),
          expected=int(record_count * 0.95))
    check("Records with name_key",
          db.query(BusinessRecord).filter(BusinessRecord.name_key.isnot(None)).count(),
          expected=int(record_count * 0.95))

    # ── 2. ML Matcher ─────────────────────────────────────────────────────
    print("\n[2] TF-IDF Matcher")
    m = SiameseMatcher()
    check("Model fitted (siamese_tfidf.pkl loaded)", m.is_fitted())
    score_same = m.predict_similarity("ABC Technologies Pvt Ltd", "ABC Technologies Private Limited")
    check(f"Same-entity score >= 0.70  (got {score_same:.3f})", score_same >= 0.70)
    score_diff = m.predict_similarity("Apple Inc", "Microsoft Corp")
    check(f"Different-entity score < 0.40  (got {score_diff:.3f})", score_diff < 0.40)

    # ── 3. Matching ───────────────────────────────────────────────────────
    print("\n[3] Entity Matching (MatchLinks)")
    total_links  = db.query(MatchLink).count()
    merge_links  = db.query(MatchLink).filter(MatchLink.decision == "AUTO_MERGE").count()
    review_links = db.query(MatchLink).filter(MatchLink.decision == "PENDING_REVIEW").count()
    print(f"  [INFO]   Total MatchLinks:  {total_links:,}")
    print(f"  [INFO]   AUTO_MERGE:        {merge_links:,}")
    print(f"  [INFO]   PENDING_REVIEW:    {review_links:,}")
    if total_links == 0:
        print(f"  {WARN}  No match links yet - run: py -3.11 scripts/run_matching.py")

    # ── 4. Clustering / UBIDs ─────────────────────────────────────────────
    print("\n[4] UBID Profiles")
    ubid_count = db.query(UBIDProfile).count()
    print(f"  [INFO]   UBID profiles: {ubid_count:,}")
    if ubid_count == 0:
        print(f"  {WARN}  No UBIDs yet - run: py -3.11 scripts/run_clustering.py")

    # ── 5. Lifecycle ──────────────────────────────────────────────────────
    print("\n[5] Lifecycle Module")
    event_count = db.query(Event).count()
    print(f"  [INFO]   Event rows: {event_count}")
    if event_count == 0:
        print(f"  {WARN}  No events - lifecycle will return INSUFFICIENT_TEMPORAL_DATA (expected)")

    # ── 6. Nullable fields (never fabricated) ────────────────────────────
    print("\n[6] Data Integrity - nullable fields not fabricated")
    check("phone is NULL (not fabricated)",
          db.query(BusinessRecord).filter(BusinessRecord.phone.isnot(None)).count() == 0)
    check("pan is NULL (not fabricated)",
          db.query(BusinessRecord).filter(BusinessRecord.pan.isnot(None)).count() == 0)
    check("gst is NULL (not fabricated)",
          db.query(BusinessRecord).filter(BusinessRecord.gst.isnot(None)).count() == 0)

    # ── Summary ───────────────────────────────────────────────────────────
    print("\n" + "=" * 70)
    if all_pass:
        print("[SUCCESS] All critical checks passed.")
    else:
        print("[WARNING] Some checks failed. See above for details.")
    print("=" * 70)

    db.close()


if __name__ == "__main__":
    main()
