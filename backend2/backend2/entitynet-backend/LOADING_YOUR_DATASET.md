# Loading Your Own Dataset into EntityNet

This guide walks you through replacing the mock/demo data with your own real
business records dataset, end-to-end.

---

## Prerequisites

```
Python 3.11+
pip install -r requirements.txt
```

Required packages (key ones):
- `fastapi`, `sqlalchemy`, `uvicorn`
- `fuzzywuzzy`, `python-Levenshtein`
- `scikit-learn` (TF-IDF matcher)
- `networkx` (clustering)

---

## Step 0 — Configure your database

Copy `.env.example` to `.env` and set `DATABASE_URL`:

```bash
# SQLite (default — zero configuration, good for < 5M records)
# No value needed. DB is created at entitynet-backend/entitynet.db

# PostgreSQL (recommended for production)
DATABASE_URL=postgresql://user:password@localhost:5432/entitynet
```

---

## Step 1 — Prepare your dataset

Your file must be a **TSV or CSV** with at least one of these columns:

| Column name(s)                              | Purpose              | Required? |
|---------------------------------------------|----------------------|-----------|
| `business_name` / `name` / `company_name`  | Entity name          | ✅ Yes     |
| `entity_id` / `id` / `record_id`           | Unique row ID        | Optional  |
| `business_address` / `address`             | Physical address     | Optional  |
| `country` / `nation`                       | Country code         | Optional  |

**Constraints:**
- Missing optional columns → stored as `NULL`, never fabricated
- File can be any size — the pipeline streams it in chunks (never loads into RAM)
- Encoding: UTF-8 (BOM handled automatically), mojibake is auto-repaired

---

## Step 2 — Ingest records

Run from `entitynet-backend/`:

```powershell
# Full ingestion (recommended batch size: 10000)
py -3.11 scripts/ingest.py `
  --file "C:/path/to/your_data.tsv" `
  --source S1 `
  --batch-size 10000

# Test with a slice first (e.g. first 5000 rows)
py -3.11 scripts/ingest.py `
  --file "C:/path/to/your_data.tsv" `
  --source S1 `
  --batch-size 5000 `
  --limit 5000
```

**Options:**
- `--source` — Source department tag (e.g. `S1`, `MCA`, `GST`). Use different
  values when loading from multiple departments.
- `--batch-size` — Rows per DB transaction (default: 10000; SQLite auto-
  adjusts to respect its 32,766-parameter limit).
- `--limit` — Stops after N rows (useful for validation).

**Idempotent:** Re-running on the same file is safe — duplicate rows are
silently skipped via `ON CONFLICT DO NOTHING`.

---

## Step 3 — Train the name matcher

The TF-IDF character n-gram matcher must be trained on your corpus of names
before matching. This is **self-supervised** (no labeled pairs needed):

```powershell
py -3.11 scripts/train_matcher.py `
  --file "C:/path/to/your_data.tsv"
```

Output: `app/services/siamese_tfidf.pkl` — loaded automatically on startup.

> **Note:** `train_source1.tsv` has the same schema as `test_source1.tsv`.
> It contains business records, **not** labeled match/non-match pairs.
> The matcher trains in a self-supervised manner from name frequency patterns.

---

## Step 4 — Run entity matching

Groups records by blocking keys (Soundex + prefix), then compares within-block
pairs. Runs in minutes even on millions of records:

```powershell
py -3.11 scripts/run_matching.py --source S1
```

Output summary:
```
AUTO_MERGE      : N  (score ≥ 0.70 — same entity)
PENDING_REVIEW  : N  (score 0.45–0.70 — needs human review)
```

---

## Step 5 — Assign UBIDs

```powershell
py -3.11 scripts/run_clustering.py
```

This assigns a **Unique Business Identification Number** (UBID) to each
resolved entity cluster and creates `UBIDProfile` records in the DB.

---

## Step 6 — Start the API

```powershell
uvicorn app.main:app --reload --port 8000
```

Visit `http://localhost:8000/docs` for the interactive API explorer.

---

## Loading multiple sources

Each source department gets its own `--source` tag. Run Steps 2–5 for each:

```powershell
py -3.11 scripts/ingest.py --file mca_data.tsv    --source MCA
py -3.11 scripts/ingest.py --file gst_data.tsv    --source GST
py -3.11 scripts/ingest.py --file labour_data.tsv --source LABOUR

py -3.11 scripts/train_matcher.py --file mca_data.tsv  # re-train with merged corpus

py -3.11 scripts/run_matching.py   # matches across ALL sources automatically
py -3.11 scripts/run_clustering.py
```

---

## Lifecycle / Survival Analysis

> ⚠️ **Requires temporal data.**
>
> The dataset used here (`test_source1.tsv`) contains **no date, status, or
> filing columns**. The lifecycle module will return:
>
> ```json
> { "status": "INSUFFICIENT_TEMPORAL_DATA" }
> ```
>
> To enable lifecycle analysis, load an events file that maps `ubid` →
> `event_type` → `event_date` into the `Event` table.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `Missing required 'business_name' column` | Rename your name column to `business_name` |
| `too many SQL variables` | Use `--batch-size 2000` for SQLite |
| Ingestion produces 0 new rows | File already loaded — idempotency is working correctly |
| DB path mismatch | Always run scripts from `entitynet-backend/` directory |
