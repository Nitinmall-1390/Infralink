"""
INFRALINK - Review Queue Pruner v2 (auto-detect schema)
match_links me se sirf top 5,000 highest-score review pairs rakhta hai.
Baaki review pairs SKIPPED-status me jaate hain (DELETE nahi hota).
Confirmation prompt ke saath - galat detection pe 'n' dabao.
"""
import sqlite3
import sys
import time

DB_PATH = "entitynet.db"
LINK_TABLE = "match_links"
KEEP_TOP = 5_000
BATCH_ROWIDS = 500_000

STATUS_EXACT = ("status", "link_status", "match_status", "decision", "state")
STATUS_SUBSTR = ("status", "decision", "state", "type", "kind")
SCORE_SUBSTR = ("score", "confidence", "similarity", "weight")


def pick_col(cols, candidates, exact=True):
    for c in cols:
        lc = c.lower()
        if exact and lc in candidates:
            return c
        if not exact and any(k in lc for k in candidates):
            return c
    return None


def main():
    conn = sqlite3.connect(DB_PATH, timeout=120)
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")
    cur = conn.cursor()

    # DB lock guard
    try:
        conn.execute("BEGIN IMMEDIATE")
        conn.rollback()
    except sqlite3.OperationalError:
        print("ERROR: DB locked - backend/clustering chal raha hai kya? Band karo.")
        sys.exit(1)

    cols = [r[1] for r in cur.execute(f'PRAGMA table_info("{LINK_TABLE}")').fetchall()]
    if not cols:
        print(f"ERROR: '{LINK_TABLE}' table nahi mili")
        sys.exit(1)
    total_rows = cur.execute(f'SELECT COUNT(*) FROM "{LINK_TABLE}"').fetchone()[0]
    print(f"[1/6] {LINK_TABLE}: {total_rows:,} rows")
    print(f"      Columns: {cols}")

    # ---- Status column auto-detect ----
    status_col = pick_col(cols, STATUS_EXACT) or pick_col(cols, STATUS_SUBSTR, exact=False)
    if not status_col:
        print("ERROR: status-jaisi column nahi mili - upar wali columns paste karo")
        sys.exit(1)

    print(f"[2/6] '{status_col}' ke distinct values nikal raha hoon (1-2 min)...")
    values = [r[0] for r in cur.execute(
        f'SELECT DISTINCT "{status_col}" FROM "{LINK_TABLE}"').fetchall()]
    print(f"      Values: {values}")

    review_val = next((v for v in values if v and
                       any(k in str(v).lower() for k in ("review", "pending"))), None)
    skip_val = next((v for v in values if v and
                     any(k in str(v).lower() for k in ("skip", "low", "reject", "discard"))), None)
    if not review_val:
        print("ERROR: review-jaisa value nahi mila - upar wali values paste karo")
        sys.exit(1)
    if not skip_val:
        skip_val = "SKIPPED"

    score_col = pick_col(cols, SCORE_SUBSTR, exact=False)
    if not score_col:
        print("ERROR: score-jaisi column nahi mili - upar wali columns paste karo")
        sys.exit(1)

    pending = cur.execute(
        f'SELECT COUNT(*) FROM "{LINK_TABLE}" WHERE "{status_col}" = ?',
        (review_val,)).fetchone()[0]
    print(f"[3/6] Detection summary:")
    print(f"      status column : {status_col}")
    print(f"      review value  : {review_val}  ({pending:,} rows)")
    print(f"      skip value    : {skip_val}")
    print(f"      score column  : {score_col}")

    if pending <= KEEP_TOP:
        print("\nQueue pehle se chhoti hai - kuch karne ki zaroorat nahi.")
        return

    ans = input(f"\nTop {KEEP_TOP:,} rakh kar baaki {pending - KEEP_TOP:,} ko "
                f"'{skip_val}' me daal dun? (y/n): ").strip().lower()
    if ans != "y":
        print("Cancelled - koi change nahi hua.")
        return

    # ---- Cutoff score ----
    cutoff = cur.execute(
        f'SELECT MIN("{score_col}") FROM (SELECT "{score_col}" FROM "{LINK_TABLE}" '
        f'WHERE "{status_col}" = ? ORDER BY "{score_col}" DESC LIMIT {KEEP_TOP})',
        (review_val,)).fetchone()[0]
    if cutoff is None:
        print("ERROR: score values NULL hain")
        sys.exit(1)
    print(f"[4/6] Cutoff: {cutoff:.4f} - isse upar wale {KEEP_TOP:,} review me rahenge")

    # ---- Prune in batches ----
    print("[5/6] Pruning... 10-20 min lag sakte hain")
    t0 = time.time()
    min_id, max_id = cur.execute(
        f'SELECT MIN(rowid), MAX(rowid) FROM "{LINK_TABLE}"').fetchone()
    done = 0
    for start in range(min_id, max_id + 1, BATCH_ROWIDS):
        cur.execute(
            f'UPDATE "{LINK_TABLE}" SET "{status_col}" = ? '
            f'WHERE rowid >= ? AND rowid < ? AND "{status_col}" = ? AND "{score_col}" < ?',
            (skip_val, start, start + BATCH_ROWIDS, review_val, cutoff))
        done += cur.rowcount
        conn.commit()
        print(f"      {done:,} rows -> {skip_val}  ({time.time() - t0:.0f}s)")

    # ---- Index + final counts ----
    print("[6/6] Status index bana raha hoon (2-5 min)...")
    cur.execute(f'CREATE INDEX IF NOT EXISTS idx_prune_status ON "{LINK_TABLE}"("{status_col}")')
    conn.commit()

    print("\nFinal breakdown:")
    for status, cnt in cur.execute(
            f'SELECT "{status_col}", COUNT(*) FROM "{LINK_TABLE}" '
            f'GROUP BY "{status_col}"').fetchall():
        print(f"  {str(status):25s} {cnt:,}")
    print("\nPRUNE COMPLETE - review queue dashboard-ready hai")


if __name__ == "__main__":
    main()