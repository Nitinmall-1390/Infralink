#!/usr/bin/env python3
"""
Infralink Matching Accuracy Statistical Validator.
Validates ML matching results statistically against ground truth.

Commands:
  py -3.11 backend/scripts/validate_matching.py sample
  py -3.11 backend/scripts/validate_matching.py score
"""

import csv
import os
import sqlite3
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
DB_PATH = ROOT_DIR / "backend2" / "backend2" / "entitynet-backend" / "entitynet.db"
if not DB_PATH.exists():
    DB_PATH = ROOT_DIR / "entitynet.db"

REC_TABLE = "business_records"
LINK_TABLE = "match_links"
N_AUTO = 200
N_SKIP = 100
VERDICT_COL = "verdict"
VALID = {"CORRECT", "WRONG", "UNSURE"}


def sample(conn):
    cur = conn.cursor()
    rec_cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{REC_TABLE}")').fetchall()]
    if not rec_cols or "id" not in rec_cols:
        print(f"ERROR: {REC_TABLE} table missing 'id'. Columns: {rec_cols}")
        sys.exit(1)

    show_cols = [c for c in rec_cols if c != "id"]
    r1_sel = ", ".join(f'r1."{c}" AS r1_{c}' for c in show_cols)
    r2_sel = ", ".join(f'r2."{c}" AS r2_{c}' for c in show_cols)

    jobs = [
        ("AUTO_MERGE", N_AUTO, "validate_auto_merge.csv"),
        ("SKIPPED", N_SKIP, "validate_skipped.csv"),
    ]
    for decision, n, fname in jobs:
        print(f"\nSampling {n} '{decision}' pairs...")
        sql = (
            f'SELECT l.id, l.similarity_score, l.matched_fields, {r1_sel}, {r2_sel} '
            f'FROM {LINK_TABLE} l '
            f'LEFT JOIN {REC_TABLE} r1 ON r1.id = l.record_1_id '
            f'LEFT JOIN {REC_TABLE} r2 ON r2.id = l.record_2_id '
            f'WHERE l.decision = ? ORDER BY RANDOM() LIMIT ?'
        )
        rows = cur.execute(sql, (decision, n)).fetchall()
        header = (
            ["link_id", "similarity_score", "matched_fields", VERDICT_COL]
            + [f"r1_{c}" for c in show_cols]
            + [f"r2_{c}" for c in show_cols]
        )
        with open(fname, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        print(f"  -> {fname} generated ({len(rows)} rows)")

    print("\nScore statistics by decision tier:")
    for dec, lo, avg, hi, cnt in cur.execute(
        f'SELECT decision, MIN(similarity_score), AVG(similarity_score), '
        f'MAX(similarity_score), COUNT(*) FROM {LINK_TABLE} '
        f'GROUP BY decision'
    ).fetchall():
        print(f"  {dec:16s} n={cnt:>10,}  min={lo:.3f}  avg={avg:.3f}  max={hi:.3f}")


def read_verdicts(fname):
    counts = {v: 0 for v in VALID}
    empty = 0
    if not os.path.exists(fname):
        return counts, empty, False
    with open(fname, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            v = (row.get(VERDICT_COL) or "").strip().upper()
            if v in VALID:
                counts[v] += 1
            else:
                empty += 1
    return counts, empty, True


def score():
    print("=" * 70)
    print(">>> STATISTICAL ACCURACY & PRECISION REPORT")
    print("=" * 70)
    print("=== [1] AUTO_MERGE Sample: Precision Evaluation ===")
    c, empty, found = read_verdicts("validate_auto_merge.csv")
    if not found:
        print("  CSV not found — run 'sample' mode first.")
    else:
        judged = c["CORRECT"] + c["WRONG"]
        print(f"  CORRECT: {c['CORRECT']} | WRONG: {c['WRONG']} | UNSURE: {c['UNSURE']} | Unlabeled: {empty}")
        if judged:
            prec = c["CORRECT"] / judged * 100
            margin = 196 / (judged ** 0.5)
            print(f"  PRECISION: {prec:.2f}% (± {margin:.1f}%, 95% Confidence Interval)")
            if prec >= 95:
                print("  STATUS: AUTO_MERGE precision satisfies national enterprise benchmark (>= 95%) [PASS]")
            else:
                print("  STATUS: Precision below 95% target. Adjust auto_merge threshold in thresholds.json.")

    print("\n=== [2] SKIPPED Sample: Miss-Rate / Recall Evaluation ===")
    c, empty, found = read_verdicts("validate_skipped.csv")
    if not found:
        print("  CSV not found — run 'sample' mode first.")
    else:
        judged = c["CORRECT"] + c["WRONG"]
        print(f"  CORRECT (True duplicate = MISS): {c['CORRECT']} | WRONG (Distinct = Correct skip): {c['WRONG']}")
        if judged:
            miss = c["CORRECT"] / judged * 100
            print(f"  MISS-RATE: {miss:.2f}% (Skipped pairs that were actually duplicates)")
            if miss <= 2.0:
                print("  STATUS: High recall confirmed (miss rate <= 2%) [PASS]")
            else:
                print("  STATUS: Miss rate elevated. Consider lowering review threshold to catch edge cases.")
    print("=" * 70)


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "sample":
        conn = sqlite3.connect(str(DB_PATH), timeout=120)
        sample(conn)
        conn.close()
    elif mode == "score":
        score()
    else:
        print("Usage: py -3.11 backend/scripts/validate_matching.py [sample | score]")


if __name__ == "__main__":
    main()
