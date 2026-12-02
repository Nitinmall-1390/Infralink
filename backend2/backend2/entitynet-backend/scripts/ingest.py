#!/usr/bin/env python3
"""
EntityNet Robust Streaming Data Ingestion Pipeline.
Loads large business record datasets (TSV/CSV) into PostgreSQL or SQLite
with normalization, blocking key generation, and idempotent deduplication.

CLI Usage:
  py -3.11 ingest.py --file test_source1.tsv --source S1 --batch-size 10000
"""

import argparse
import csv
import os
import sys
import time
import uuid
from datetime import datetime
from pathlib import Path

# Ensure UTF-8 output encoding across Windows consoles
if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

# Add backend directory to Python module search path
CURRENT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = CURRENT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.entities import Base, BusinessRecord
from app.models.database import engine, SessionLocal
from app.utils.normalization import (
    clean_mojibake,
    normalize_business_name,
    normalize_address,
    generate_blocking_keys,
)

# Ensure database tables exist
Base.metadata.create_all(bind=engine)


# SQLite limits bound SQL parameters to 32,766 per statement.
# BusinessRecord has 16 columns → max safe rows = floor(32766 / 16) = 2047.
_SQLITE_MAX_PARAMS = 32766
_NUM_COLUMNS = 16  # must match BusinessRecord column count
_SQLITE_MAX_ROWS = _SQLITE_MAX_PARAMS // _NUM_COLUMNS  # = 2047


def _execute_insert_batch(session, dialect_name: str, batch: list) -> int:
    """
    Execute one INSERT batch respecting SQLite's parameter limit.
    For SQLite: splits into ≤2047-row sub-batches.
    For PostgreSQL: sends the full batch in one shot.
    Returns total rows inserted (rowcount may be -1 on SQLite; falls back to len).
    """
    if dialect_name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert as sqlite_insert
        total = 0
        for i in range(0, len(batch), _SQLITE_MAX_ROWS):
            sub = batch[i : i + _SQLITE_MAX_ROWS]
            stmt = sqlite_insert(BusinessRecord).values(sub)
            stmt = stmt.on_conflict_do_nothing(
                index_elements=["source_record_id", "source_department"]
            )
            res = session.execute(stmt)
            session.commit()
            total += res.rowcount if res.rowcount >= 0 else len(sub)
        return total
    elif dialect_name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert as pg_insert
        stmt = pg_insert(BusinessRecord).values(batch)
        stmt = stmt.on_conflict_do_nothing(
            index_elements=["source_record_id", "source_department"]
        )
        res = session.execute(stmt)
        session.commit()
        return res.rowcount if res.rowcount >= 0 else len(batch)
    else:
        # Fallback row-by-row for unknown dialects
        inserted = 0
        for rec in batch:
            exists = (
                session.query(BusinessRecord.id)
                .filter(
                    BusinessRecord.source_record_id == rec["source_record_id"],
                    BusinessRecord.source_department == rec["source_department"],
                )
                .first()
            )
            if not exists:
                session.add(BusinessRecord(**rec))
                inserted += 1
        session.commit()
        return inserted


def ingest_file(
    file_path: str,
    source: str = "S1",
    batch_size: int = 10000,
    limit: int = None,
):
    """
    Stream TSV/CSV in chunks, normalize records, generate blocking keys,
    and insert into database idempotently.
    """
    path = Path(file_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"Dataset file not found at: {path}")

    file_size_mb = path.stat().st_size / (1024 * 1024)
    print("=" * 70)
    print(">>> INFRALINK DATA INGESTION PIPELINE")
    print("=" * 70)
    print(f"Target File:      {path.name} ({file_size_mb:.2f} MB)")
    print(f"Source Dept:      {source}")
    print(f"Batch Size:       {batch_size}")
    if limit:
        print(f"Row Limit:        {limit}")
    print(f"Database URL:     {engine.url}")
    print("=" * 70)

    dialect_name = engine.dialect.name
    total_read = 0
    total_inserted = 0
    total_skipped = 0
    start_time = time.time()

    # Open file with utf-8-sig (handles BOM if present) and fallback to replace
    with open(path, "r", encoding="utf-8-sig", errors="replace") as f:
        first_line = f.readline()
        f.seek(0)
        delimiter = "\t" if "\t" in first_line else ","

        reader = csv.DictReader(f, delimiter=delimiter)

        # Normalize column header names
        field_map = {}
        for col in (reader.fieldnames or []):
            clean_col = col.strip().lower()
            if clean_col in ["entity_id", "id", "record_id", "source_id"]:
                field_map["entity_id"] = col
            elif clean_col in ["business_name", "name", "company_name"]:
                field_map["business_name"] = col
            elif clean_col in ["business_address", "address", "reg_address"]:
                field_map["business_address"] = col
            elif clean_col in ["country", "nation", "geo"]:
                field_map["country"] = col

        if "business_name" not in field_map:
            raise ValueError(
                f"Missing required 'business_name' column. Found columns: {reader.fieldnames}"
            )

        col_id = field_map.get("entity_id")
        col_name = field_map["business_name"]
        col_addr = field_map.get("business_address")
        col_country = field_map.get("country")

        batch = []
        session = SessionLocal()

        try:
            for row in reader:
                total_read += 1
                if limit and total_read > limit:
                    break

                raw_name = clean_mojibake(str(row.get(col_name, "")).strip())
                if not raw_name:
                    total_skipped += 1
                    continue

                norm_name = normalize_business_name(raw_name)
                if not norm_name or len(norm_name) < 2:
                    total_skipped += 1
                    continue

                raw_addr = clean_mojibake(str(row.get(col_addr, "")).strip()) if col_addr else ""
                norm_addr, postal_code = normalize_address(raw_addr) if raw_addr else ("", None)

                raw_country = clean_mojibake(str(row.get(col_country, "")).strip()) if col_country else ""
                country = raw_country.upper() if raw_country else None

                source_record_id = str(row.get(col_id, "")).strip() if col_id else str(uuid.uuid4())
                name_key, phonetic_key = generate_blocking_keys(norm_name)

                record_data = {
                    "id": str(uuid.uuid4()),
                    "source_record_id": source_record_id,
                    "source_department": source,
                    "name": raw_name,
                    "normalized_name": norm_name,
                    "address": raw_addr or None,
                    "normalized_address": norm_addr or None,
                    "country": country,
                    "name_key": name_key,
                    "phonetic_key": phonetic_key,
                    "phone": None,
                    "pan": None,
                    "gst": None,
                    "ubid": None,
                    "raw_data": {
                        "source_id": source_record_id,
                        "raw_name": raw_name,
                        "raw_address": raw_addr,
                        "country": country,
                        "postal_code": postal_code,
                    },
                    "created_at": datetime.utcnow(),
                }
                batch.append(record_data)

                # Execute batch insert when batch_size reached
                if len(batch) >= batch_size:
                    inserted = _execute_insert_batch(session, dialect_name, batch)
                    total_inserted += inserted
                    elapsed = time.time() - start_time
                    rate = total_read / elapsed if elapsed > 0 else 0
                    print(
                        f"  [Chunk {total_read:,}] Read: {total_read:,} | "
                        f"Inserted: {total_inserted:,} | Skipped: {total_skipped:,} | "
                        f"Speed: {rate:,.0f} rows/s"
                    )
                    batch = []

            # Insert any remaining records in final batch
            if batch:
                inserted = _execute_insert_batch(session, dialect_name, batch)
                total_inserted += inserted

        except Exception as e:
            session.rollback()
            raise e
        finally:
            session.close()

    total_time = time.time() - start_time
    avg_speed = total_read / total_time if total_time > 0 else 0
    print("\n" + "=" * 70)
    print("[SUCCESS] INGESTION COMPLETED")
    print("=" * 70)
    print(f"Total Duration:   {total_time:.2f} seconds ({total_time / 60:.2f} mins)")
    print(f"Total Rows Read:  {total_read:,}")
    print(f"Rows Inserted:    {total_inserted:,}")
    print(f"Rows Skipped:     {total_skipped:,}")
    print(f"Average Speed:    {avg_speed:,.0f} rows/second")
    print("=" * 70)

    return {
        "rows_read": total_read,
        "rows_inserted": total_inserted,
        "rows_skipped": total_skipped,
        "duration_seconds": total_time,
    }


def main():
    parser = argparse.ArgumentParser(description="Ingest business records into EntityNet DB.")
    parser.add_argument("--file", "-f", required=True, help="Path to TSV/CSV dataset file.")
    parser.add_argument("--source", "-s", default="S1", help="Source department identifier (e.g. S1, S2, MCA).")
    parser.add_argument("--batch-size", "-b", type=int, default=10000, help="Chunk batch size for DB insertion.")
    parser.add_argument("--limit", "-l", type=int, default=None, help="Optional row limit (useful for slice testing).")

    args = parser.parse_args()
    ingest_file(
        file_path=args.file,
        source=args.source,
        batch_size=args.batch_size,
        limit=args.limit,
    )


if __name__ == "__main__":
    main()
