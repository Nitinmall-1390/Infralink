#!/usr/bin/env python3
"""
Infralink SQLite to PostgreSQL Streaming Migration Tool.
Migrates master registry (1.7M - 80M records) from SQLite to PostgreSQL in chunks.

Usage:
  py -3.11 backend/scripts/migrate_to_postgres.py --pg-url "postgresql://postgres:password@localhost:5432/infralink"
"""

import argparse
import sys
import time
import sqlite3
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Add root
ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.db.models import Base, BusinessRecord, UBIDProfile, MatchLink, UBIDAlias, EntityGraphEdge, Event, AuditLog, Notification


def migrate(sqlite_path: str, pg_url: str, chunk_size: int = 10000):
    print("=" * 70)
    print(">>> INFRALINK — SQLITE TO POSTGRESQL STREAMING MIGRATOR")
    print("=" * 70)
    print(f"Source SQLite DB   : {sqlite_path}")
    print(f"Target Postgres DB : {pg_url}")
    print(f"Stream Chunk Size  : {chunk_size:,} rows")
    print("=" * 70)

    # 1. Connect SQLite
    s_conn = sqlite3.connect(sqlite_path)
    s_conn.execute("PRAGMA journal_mode=WAL")
    s_cur = s_conn.cursor()

    # 2. Connect PostgreSQL & create tables
    pg_engine = create_engine(pg_url, pool_pre_ping=True)
    print("\n[1/4] Ensuring PostgreSQL schema exists...")
    Base.metadata.create_all(bind=pg_engine)
    PgSession = sessionmaker(bind=pg_engine)
    pg_session = PgSession()

    tables = ["ubid_profiles", "business_records", "match_links", "ubid_aliases", "entity_graph_edges", "events", "audit_logs", "notifications"]

    for table in tables:
        # Check source count
        try:
            s_cur.execute(f'SELECT COUNT(*) FROM "{table}"')
            src_count = s_cur.fetchone()[0]
        except Exception:
            continue

        if src_count == 0:
            print(f"  [-] Table '{table}': 0 rows (skipping)")
            continue

        print(f"\n[Migrating] '{table}' ({src_count:,} rows)...")
        cols = [r[1] for r in s_cur.execute(f'PRAGMA table_info("{table}")').fetchall()]
        col_names = ", ".join(f'"{c}"' for c in cols)
        placeholders = ", ".join(["%s"] * len(cols))
        insert_sql = f'INSERT INTO "{table}" ({col_names}) VALUES ({placeholders}) ON CONFLICT DO NOTHING'

        t0 = time.time()
        offset = 0
        migrated = 0

        # Stream from SQLite via cursor
        s_cur.execute(f'SELECT {col_names} FROM "{table}"')
        while True:
            rows = s_cur.fetchmany(chunk_size)
            if not rows:
                break

            # Execute batch insert via raw pg connection
            with pg_engine.begin() as conn:
                raw_conn = conn.connection
                with raw_conn.cursor() as cur:
                    cur.executemany(insert_sql, rows)

            migrated += len(rows)
            rate = migrated / (time.time() - t0)
            print(f"    Migrated {migrated:,} / {src_count:,} rows ({rate:,.0f} rows/s)...", flush=True)

        print(f"  [✓] Table '{table}' migrated in {time.time()-t0:.2f}s")

    s_conn.close()
    print("\n" + "=" * 70)
    print("[SUCCESS] ALL TABLES STREAMED TO POSTGRESQL!")
    print("=" * 70)


def main():
    parser = argparse.ArgumentParser(description="Migrate Infralink database to PostgreSQL.")
    parser.add_argument("--sqlite", default=str(ROOT_DIR / "backend2" / "backend2" / "entitynet-backend" / "entitynet.db"), help="Path to SQLite database.")
    parser.add_argument("--pg-url", required=True, help="Target PostgreSQL connection URL.")
    parser.add_argument("--chunk-size", type=int, default=10000, help="Batch insertion size.")
    args = parser.parse_args()

    migrate(sqlite_path=args.sqlite, pg_url=args.pg_url, chunk_size=args.chunk_size)


if __name__ == "__main__":
    main()
