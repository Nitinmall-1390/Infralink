#!/usr/bin/env python3
"""
Infralink National UBID Clustering CLI.
Assigns collision-free national UBIDs (IN-XXXXXXXXXXXXC) across all matched records.

Usage:
  py -3.11 backend/scripts/run_clustering.py
"""

import sys
import time
import logging
from pathlib import Path

# Add project root to sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")

from backend.db.connection import SessionLocal, init_db
from backend.core.clustering import NationalClusterer

def main():
    print("=" * 70)
    print(">>> INFRALINK — NATIONAL UBID CLUSTERING PIPELINE")
    print("=" * 70)

    init_db()
    db = SessionLocal()
    try:
        start = time.time()
        clusterer = NationalClusterer(db)
        profiles = clusterer.assign_ubids()
        elapsed = time.time() - start

        print("\n" + "=" * 70)
        print("[SUCCESS] NATIONAL CLUSTERING COMPLETED")
        print("=" * 70)
        print(f"Duration               : {elapsed:.2f}s ({elapsed/60:.2f} mins)")
        print(f"Updated UBID Profiles  : {len(profiles):,}")
        print("=" * 70)

    except Exception as exc:
        logging.exception("Clustering failed: %s", exc)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
