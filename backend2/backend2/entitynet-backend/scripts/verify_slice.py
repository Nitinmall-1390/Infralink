import sys
from pathlib import Path

# Add backend directory to path
CURRENT_DIR = Path(__file__).resolve().parent
BACKEND_DIR = CURRENT_DIR.parent
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.models.database import SessionLocal, BusinessRecord
from sqlalchemy import func

session = SessionLocal()
total_rows = session.query(BusinessRecord).count()
distinct_countries = (
    session.query(BusinessRecord.country, func.count(BusinessRecord.id))
    .group_by(BusinessRecord.country)
    .order_by(func.count(BusinessRecord.id).desc())
    .all()
)

print(f"TOTAL ROWS IN DATABASE: {total_rows:,}")
print("\nDISTINCT COUNTRIES IN INGESTED SLICE:")
for country, count in distinct_countries:
    print(f"  - {country or 'Unknown'}: {count:,} records")

print("\n5 SAMPLE RECORDS WITH NORMALIZATION & BLOCKING KEYS:")
samples = session.query(BusinessRecord).limit(5).all()
for i, r in enumerate(samples, 1):
    print(f"[{i}] ID: {r.id}")
    print(f"    Source ID:       {r.source_record_id} ({r.source_department})")
    print(f"    Raw Name:        {r.name}")
    print(f"    Normalized Name: {r.normalized_name}")
    print(f"    Blocking Keys:   name_key='{r.name_key}' | phonetic_key='{r.phonetic_key}'")
    print(f"    Country:         {r.country}")
    print(f"    Raw Address:     {r.address}")
    print(f"    Norm Address:    {r.normalized_address}")
    print(f"    PAN/GST/Phone:   PAN={r.pan}, GST={r.gst}, Phone={r.phone}")
    print("-" * 70)

session.close()
