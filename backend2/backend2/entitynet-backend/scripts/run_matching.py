#!/usr/bin/env python3
"""
Run entity matching on ingested records.

Usage:
  py -3.11 run_matching.py [--source S1] [--limit 50000]

Options:
  --source   Only match records from this source department (default: all).
  --limit    Max records to pull into the blocking index (useful for testing).
             Set to 0 for no limit.

What this does:
  1. Groups records by (name_key, phonetic_key) blocking keys.
  2. Compares pairs within each block.
  3. Persists AUTO_MERGE / PENDING_REVIEW MatchLink rows.
  4. Prints a summary.

After running, call run_clustering.py to assign UBIDs.
"""

import argparse
import logging
import sys
import time
from pathlib import Path

# Add backend root to path
SCRIPT_DIR  = Path(__file__).resolve().parent
BACKEND_DIR = SCRIPT_DIR.parent
sys.path.insert(0, str(BACKEND_DIR))

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)

from app.models.database import SessionLocal, engine
from app.models.entities import Base
from app.services.matcher import EntityMatcher

# Ensure tables exist
Base.metadata.create_all(bind=engine)


def main():
    parser = argparse.ArgumentParser(description="Run EntityNet blocking-based entity matching.")
    parser.add_argument("--source", "-s", default=None,
                        help="Restrict to a source department (e.g. S1). Default: all.")
    parser.add_argument("--limit", "-l", type=int, default=0,
                        help="Max records to load (0 = no limit). Useful for testing.")
    args = parser.parse_args()

    print("=" * 65)
    print(">>> INFRALINK — ENTITY MATCHING PIPELINE")
    print("=" * 65)
    if args.source:
        print(f"Source filter : {args.source}")
    if args.limit:
        print(f"Record limit  : {args.limit:,}")
    print("=" * 65)

    db = SessionLocal()
    try:
        matcher = EntityMatcher(db)
        fitted  = matcher.siamese.is_fitted()
        print(f"TF-IDF model  : {'LOADED' if fitted else 'NOT FITTED — using fuzzy fallback'}")
        if not fitted:
            print("  ↳ Run train_matcher.py first for best accuracy.")
        print()

        start = time.time()
        result = matcher.run_matching(source=args.source or None, limit=args.limit)
        elapsed = time.time() - start

        print("\n" + "=" * 65)
        print("[SUCCESS] MATCHING COMPLETED")
        print("=" * 65)
        print(f"Duration        : {elapsed:.1f}s  ({elapsed/60:.2f} min)")
        print(f"Total records   : {result['total']:,}")
        print(f"Pairs evaluated : {result['totalPairs']:,}")
        print(f"AUTO_MERGE      : {result['autoMerged']:,}")
        print(f"PENDING_REVIEW  : {result['pendingReview']:,}")
        print(f"Skipped (< 0.45): {result['skipped']:,}")
        print("=" * 65)
        print("Next step: py -3.11 scripts/run_clustering.py")

    except Exception as exc:
        logging.exception("Matching failed: %s", exc)
        sys.exit(1)
    finally:
        db.close()


if __name__ == "__main__":
    main()
