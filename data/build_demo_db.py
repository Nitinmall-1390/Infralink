"""Build a small demo SQLite DB from the full 7GB entitynet.db.

Non-destructive: reads the big DB, writes data/demo_entitynet.db.
Copies schema + a bounded sample (profiles, records, pending links,
audits) and synthesizes a few events/notifications for the dashboard demo.
"""
import json
import os
import sqlite3
import uuid
from datetime import datetime, timedelta

SRC = os.path.join(os.path.dirname(__file__), "..", "backend2", "backend2", "entitynet-backend", "entitynet.db")
DST = os.path.join(os.path.dirname(__file__), "demo_entitynet.db")

src = sqlite3.connect(SRC)
src.execute("PRAGMA query_only=1")
if os.path.exists(DST):
    os.remove(DST)
dst = sqlite3.connect(DST)

# 1. schema (tables + indexes)
for name, sql in src.execute("select name, sql from sqlite_master where sql is not null and name not like 'sqlite_%'"):
    dst.execute(sql)
dst.commit()

def copy_rows(table, rows, cols):
    if not rows:
        return
    ph = ",".join("?" * len(cols))
    dst.executemany(f"insert or ignore into {table} ({','.join(cols)}) values ({ph})", rows)
    dst.commit()

def cols_of(con, table):
    return [c[1] for c in con.execute(f"pragma table_info({table})").fetchall()]

# 2. pending review links (drives Entity Resolution + Reviewer Panel)
link_cols = cols_of(src, "match_links")
pending = src.execute(
    "select " + ",".join(link_cols) + " from match_links where decision='PENDING_REVIEW' limit 12"
).fetchall()
approved = src.execute(
    "select " + ",".join(link_cols) + " from match_links where decision='APPROVED' limit 18"
).fetchall()
copy_rows("match_links", pending + approved, link_cols)

record_ids = set()
for row in pending + approved:
    record_ids.add(row[link_cols.index("record_1_id")])
    record_ids.add(row[link_cols.index("record_2_id")])

# 3. records for those links, then profiles for those records
rec_cols = cols_of(src, "business_records")
id_ix = rec_cols.index("id")
records = []
for rid in record_ids:
    r = src.execute(
        "select " + ",".join(rec_cols) + " from business_records where id=?", (rid,)
    ).fetchone()
    if r:
        records.append(r)
copy_rows("business_records", records, rec_cols)

ubids = sorted({r[rec_cols.index("ubid")] for r in records if r[rec_cols.index("ubid")]})

# 4. extra profiles + their records for graph density
prof_cols = cols_of(src, "ubid_profiles")
extra = src.execute(
    "select " + ",".join(prof_cols) + " from ubid_profiles limit 60"
).fetchall()
copy_rows("ubid_profiles", extra, prof_cols)
ubids = list(dict.fromkeys(ubids + [p[prof_cols.index("ubid")] for p in extra]))[:80]

total_records = 0
for u in ubids:
    rows = src.execute(
        "select " + ",".join(rec_cols) + " from business_records where ubid=? limit 8", (u,)
    ).fetchall()
    copy_rows("business_records", rows, rec_cols)
    total_records += len(rows)

# 5. audit logs (real ones + synthesized for sample entities)
audit_cols = cols_of(src, "audit_logs")
audits = src.execute("select " + ",".join(audit_cols) + " from audit_logs limit 4").fetchall()
now = datetime.utcnow()
sample_ubids = ubids[:6]
for i, u in enumerate(sample_ubids[:2]):
    audits.append((
        None, u, "HUMAN_REVIEW_MERGE",
        json.dumps({
            "name_1": "Rajs Enterprises", "dept_1": "GST Department",
            "name_2": "Raj Enterprises", "dept_2": "Udyam Registration",
            "similarity_score": 0.94,
        }),
        "reviewer@infralink", (now - timedelta(days=3 - i)).isoformat(),
    ))
    audits.append((
        None, u, "ANOMALY_DETECTED_INACTIVITY",
        json.dumps({"type": "Inactivity", "details": "No compliance filings in 14 months — risk flag raised by AI scanner."}),
        "system", (now - timedelta(days=10 - i)).isoformat(),
    ))
copy_rows("audit_logs", audits, audit_cols)

# 6. synthetic events so profiles/analytics have signal
ev_cols = cols_of(src, "events")
events = []
etypes = [("Inspection", "Safety inspection passed — no violations recorded."),
          ("Renewal", "Trade license renewed for the current financial year."),
          ("Filing", "GSTR-3B filed on time.")]
for j, u in enumerate(sample_ubids):
    name = dst.execute("select canonical_name from ubid_profiles where ubid=?", (u,)).fetchone()
    bname = name[0] if name else u
    for k in range(3 if j % 2 == 0 else 2):  # a few entities miss one event type
        t, desc = etypes[k]
        events.append((
            str(uuid.uuid4()), u, bname, "GST Department", t,
            (now - timedelta(days=30 * (k + 1) + j)).isoformat(), desc, None,
        ))
copy_rows("events", events, ev_cols)

# 7. notifications
notif_cols = cols_of(src, "notifications")
notifs = [
    (str(uuid.uuid4()), "Risk Alert", "High-risk anomaly detected for a sampled entity", "critical", 0, (now - timedelta(hours=2)).isoformat()),
    (str(uuid.uuid4()), "Pipeline Complete", "AI matching finished — 3 pairs sent to human review", "info", 0, (now - timedelta(hours=5)).isoformat()),
]
copy_rows("notifications", notifs, notif_cols)

counts = {t: dst.execute(f"select count(*) from {t}").fetchone()[0]
          for t in ["ubid_profiles", "business_records", "match_links", "events", "audit_logs", "notifications"]}
print("demo DB:", DST)
print(counts)
print("pending links:", len(pending))
src.close()
dst.close()
