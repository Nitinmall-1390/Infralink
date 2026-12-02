#!/usr/bin/env python3
"""
Assign UBIDs to matched entity clusters.

Usage:
  py -3.11 run_clustering.py

What this does:
  1. Reads all AUTO_MERGE MatchLink rows from the DB.
  2. Builds a graph and finds connected components (each = one real business).
  3. Upserts UBIDProfile records (idempotent — safe to re-run).
  4. Stamps each BusinessRecord with its resolved UBID.

Run AFTER: ingest.py → train_matcher.py → run_matching.py
"""

import logging
import sys
import time
from pathlib import Path

SCRIPT_DIR  = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

from app.models.database import SessionLocal, engine
from app.models.entities import Base
from app.services.clusterer import Clusterer

Base.metadata.create_all(bind=engine)


def main():
    print("=" * 65)
    print(">>> INFRALINK — UBID CLUSTERING")
    print("=" * 65)

    db = SessionLocal()
    try:
        start     = time.time()
        clusterer = Clusterer(db)
        profiles  = clusterer.assign_ubids()
        elapsed   = time.time() - start

        print("\n" + "=" * 65)
        print("[SUCCESS] CLUSTERING COMPLETED")
        print("=" * 65)
        print(f"Duration         : {elapsed:.1f}s  ({elapsed/60:.2f} min)")
        print(f"UBID profiles    : {len(profiles):,}")
        print("=" * 65)
        print("The platform is now ready. Start the API server with:")
        print("  uvicorn app.main:app --reload")

    except Exception as exc:
        logging.exception("Clustering failed: %s", exc)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
