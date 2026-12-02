"""
INFRALINK - Matching Accuracy Validator
ML matching ke results statistically validate karne ke liye.

  1. 'sample' mode: AUTO_MERGE + SKIPPED me se random pairs ka CSV banata hai
  2. Tum CSV Excel/Sheets me khol ke verdict column bharo:
     CORRECT = dono records ek hi business hain
     WRONG   = dono alag business hain
     UNSURE  = pata nahi
  3. 'score' mode: verdicts padh ke precision/miss-rate report deta hai

Usage:
  py -3.11 scripts/validate_matching.py sample
  py -3.11 scripts/validate_matching.py score
"""
import csv
import os
import sqlite3
import sys

DB_PATH = "entitynet.db"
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
        print(f"ERROR: {REC_TABLE} me 'id' column nahi mila. Columns: {rec_cols}")
        sys.exit(1)
    show_cols = [c for c in rec_cols if c != "id"]
    r1_sel = ", ".join(f'r1."{c}" AS r1_{c}' for c in show_cols)
    r2_sel = ", ".join(f'r2."{c}" AS r2_{c}' for c in show_cols)

    jobs = [("AUTO_MERGE", N_AUTO, "validate_auto_merge.csv"),
            ("SKIPPED", N_SKIP, "validate_skipped.csv")]
    for decision, n, fname in jobs:
        print(f"\nSampling {n} '{decision}' pairs (1-3 min lag sakta hai)...")
        sql = (f'SELECT l.id, l.similarity_score, l.matched_fields, {r1_sel}, {r2_sel} '
               f'FROM {LINK_TABLE} l '
               f'LEFT JOIN {REC_TABLE} r1 ON r1.id = l.record_1_id '
               f'LEFT JOIN {REC_TABLE} r2 ON r2.id = l.record_2_id '
               f'WHERE l.decision = ? ORDER BY RANDOM() LIMIT ?')
        rows = cur.execute(sql, (decision, n)).fetchall()
        header = (["link_id", "similarity_score", "matched_fields", VERDICT_COL]
                  + [f"r1_{c}" for c in show_cols]
                  + [f"r2_{c}" for c in show_cols])
        with open(fname, "w", newline="", encoding="utf-8-sig") as f:
            w = csv.writer(f)
            w.writerow(header)
            w.writerows(rows)
        print(f"  -> {fname} ready ({len(rows)} rows)")

    print("\nScore stats by decision:")
    for dec, lo, avg, hi, cnt in cur.execute(
            f'SELECT decision, MIN(similarity_score), AVG(similarity_score), '
            f'MAX(similarity_score), COUNT(*) FROM {LINK_TABLE} '
            f'GROUP BY decision').fetchall():
        print(f"  {dec:15s} n={cnt:>10,}  min={lo:.3f}  avg={avg:.3f}  max={hi:.3f}")

    print("\nAb dono CSV kholo, verdict bharo (CORRECT/WRONG/UNSURE),")
    print("save karo, phir: py -3.11 scripts/validate_matching.py score")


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
    print("=== AUTO_MERGE sample: merge sahi tha? ===")
    c, empty, found = read_verdicts("validate_auto_merge.csv")
    if not found:
        print("  CSV nahi mila - pehle 'sample' mode chalao")
    else:
        judged = c["CORRECT"] + c["WRONG"]
        print(f"  CORRECT: {c['CORRECT']}  WRONG: {c['WRONG']}  UNSURE: {c['UNSURE']}  empty: {empty}")
        if judged:
            prec = c["CORRECT"] / judged * 100
            margin = 196 / (judged ** 0.5)
            print(f"  PRECISION: {prec:.1f}%  (+/- {margin:.0f}%, 95% confidence approx)")
            if prec >= 95:
                print("  Verdict: AUTO_MERGE bharosa-worthy hai ✅")
            elif prec >= 90:
                print("  Verdict: Chalega, par threshold upar karne pe socho")
            else:
                print("  Verdict: AUTO_MERGE threshold badhao (0.75 -> 0.85 jaisa) aur re-run")

    print("\n=== SKIPPED sample: koi duplicate miss to nahi hua? ===")
    c, empty, found = read_verdicts("validate_skipped.csv")
    if not found:
        print("  CSV nahi mila - pehle 'sample' mode chalao")
    else:
        judged = c["CORRECT"] + c["WRONG"]
        print(f"  CORRECT (same business = MISS): {c['CORRECT']}  "
              f"WRONG (alag = sahi skip): {c['WRONG']}  UNSURE: {c['UNSURE']}  empty: {empty}")
        if judged:
            miss = c["CORRECT"] / judged * 100
            print(f"  MISS-RATE: {miss:.1f}%  (SKIPPED me itne % actually duplicates nikle)")
            if miss <= 2:
                print("  Verdict: Recall achha hai — duplicates miss nahi ho rahe ✅")
            else:
                print("  Verdict: Kuch duplicates chhut rahe hain — review cutoff")
                print("  thoda kam karna padega (0.6986 -> 0.65 jaisa)")


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else ""
    if mode == "sample":
        conn = sqlite3.connect(DB_PATH, timeout=120)
        conn.execute("PRAGMA journal_mode=WAL")
        sample(conn)
    elif mode == "score":
        score()
    else:
        print("Usage: py -3.11 scripts/validate_matching.py sample|score")


if __name__ == "__main__":
    main()