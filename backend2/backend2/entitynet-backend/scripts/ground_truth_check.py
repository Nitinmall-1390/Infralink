"""
INFRALINK - Ground Truth Checker
Known duplicate businesses ke liye pipeline ne kya decision liya, dekho.

Usage:
  py -3.11 scripts/ground_truth_check.py "Sharma Traders"
"""
import sqlite3
import sys

DB_PATH = "entitynet.db"


def main():
    if len(sys.argv) < 2:
        print('Usage: py -3.11 scripts/ground_truth_check.py "business name"')
        sys.exit(1)
    name = sys.argv[1]
    conn = sqlite3.connect(DB_PATH, timeout=30)
    cur = conn.cursor()

    # 1. Is naam ke records dhoondo
    recs = cur.execute(
        "SELECT id, name FROM business_records WHERE name LIKE ? LIMIT 50",
        (f"%{name}%",)).fetchall()
    print(f"'{name}' se {len(recs)} records mile:")
    for rid, rname in recs:
        print(f"  [{rid}] {rname}")
    if len(recs) < 2:
        print("\n2+ records nahi mile - thoda alag naam try karo")
        return

    # 2. In records ke beech ke match decisions
    ids = [r[0] for r in recs]
    ph = ",".join("?" * len(ids))
    print("\nIn records ke beech match_links decisions:")
    rows = cur.execute(
        f"""SELECT l.decision, ROUND(l.similarity_score,3), l.matched_fields,
                   a.name, b.name
            FROM match_links l
            JOIN business_records a ON a.id = l.record_1_id
            JOIN business_records b ON b.id = l.record_2_id
            WHERE l.record_1_id IN ({ph}) AND l.record_2_id IN ({ph})""",
        ids + ids).fetchall()
    if not rows:
        print("  -> KOI LINK NAHI - ye records candidate pair hi nahi bane")
        return
    for dec, score, fields, n1, n2 in rows:
        print(f"  {dec:15s} score={score}  {n1}  <->  {n2}")
        if fields:
            print(f"  {'':15s} matched: {fields}")


if __name__ == "__main__":
    main()