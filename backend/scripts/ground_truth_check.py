#!/usr/bin/env python3
"""
Infralink Ground Truth Checker.
Validates decisions and UBIDs assigned to known duplicate business names.

Usage:
  py -3.11 backend/scripts/ground_truth_check.py "Sharma Traders"
"""

import sys
import sqlite3
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT_DIR / "backend2" / "backend2" / "entitynet-backend" / "entitynet.db"
if not DB_PATH.exists():
    DB_PATH = ROOT_DIR / "entitynet.db"


def main():
    if len(sys.argv) < 2:
        print('Usage: py -3.11 backend/scripts/ground_truth_check.py "business name"')
        sys.exit(1)

    name = sys.argv[1]
    conn = sqlite3.connect(str(DB_PATH), timeout=30)
    cur = conn.cursor()

    print("=" * 70)
    print(f">>> GROUND TRUTH CHECK FOR: '{name}'")
    print("=" * 70)

    # 1. Search matching business records
    recs = cur.execute(
        "SELECT id, name, source_department, ubid FROM business_records WHERE name LIKE ? LIMIT 50",
        (f"%{name}%",)
    ).fetchall()

    print(f"Found {len(recs)} matching records:")
    for rid, rname, rdept, rubid in recs:
        print(f"  [{rid[:8]}] {rname:40s} | Dept: {rdept:10s} | UBID: {rubid or 'NONE'}")

    if len(recs) < 2:
        print("\nFewer than 2 records found; try a broader search query.")
        conn.close()
        return

    # 2. Check MatchLink pairs between these records
    ids = [r[0] for r in recs]
    ph = ",".join("?" * len(ids))
    sql = f"""
        SELECT l.decision, ROUND(l.similarity_score, 3), l.matched_fields,
               a.name, b.name
        FROM match_links l
        JOIN business_records a ON a.id = l.record_1_id
        JOIN business_records b ON b.id = l.record_2_id
        WHERE l.record_1_id IN ({ph}) AND l.record_2_id IN ({ph})
    """
    rows = cur.execute(sql, ids + ids).fetchall()
    print("\nPairwise MatchLink Decisions:")
    if not rows:
        print("  -> No MatchLink pairs evaluated between these specific records.")
    for dec, score, fields, n1, n2 in rows:
        print(f"  {dec:16s} score={score:.3f} | '{n1}' <-> '{n2}'")

    # 3. Check Canonical UBID profile grouping
    ubids = set(r[3] for r in recs if r[3])
    print(f"\nAssigned Canonical UBIDs ({len(ubids)} distinct):")
    for u in ubids:
        prof = cur.execute("SELECT canonical_name, source_departments, anchor_type FROM ubid_profiles WHERE ubid = ?", (u,)).fetchone()
        if prof:
            print(f"  {u} -> '{prof[0]}' (Anchor: {prof[2]}, Depts: {prof[1]})")

    conn.close()


if __name__ == "__main__":
    main()
