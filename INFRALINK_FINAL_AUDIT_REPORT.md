# INFRALINK — FINAL TECHNICAL AUDIT, VALIDATION & PERFORMANCE REPORT

**Audit Date:** 2026-12-01  
**Workspace:** `c:\Users\asus\Infralink`  
**Final Evidence-Based Score:** **78 / 100** *(improved from pre-fix baseline due to resolution of critical OOM/N+1 API hangs, false-merge threshold/suffix defects, SQLite incompatibilities, and persistence bugs)*

---

## 1. Executive Summary

Infralink aims to resolve fragmented government and departmental business records (GST, MCA, FSSAI, Labour, Municipal Trade Licenses) into permanent Crockford Base32 Unique Business Identifiers (**UBIDs**: `IN-` + 12 chars + Luhn mod-32 checksum) with human-in-the-loop review, lifecycle intelligence, risk/anomaly flagging, and dashboard visualization.

A full 15-phase empirical audit across the codebase, databases (`backend2/backend2/entitynet-backend/entitynet.db` at 7.08 GB, root `entitynet.db` at 835 KB, `data/demo_entitynet.db` at 1.68 MB), datasets (`train_source1.tsv`, `test_source1.tsv`, `slice.tsv`, `sample_business_records.csv`), automated test suites (`42` pytest cases across 4 test modules), and live servers revealed:

1. **Dual-Backend Split:** The repository contains both the active EntityNet API server (`backend2/backend2/entitynet-backend/app/main.py`, launched by `start-all.ps1` / `start-all.bat` and targeted by the React 19 UI) and a newer rewrite (`backend/main.py`, featuring `/api/resolve/batch`, `/api/admin/merge`, `/api/documents/parse-and-resolve`).
2. **Database Metrics Confirmed (Non-Fabricated):** On `backend2/.../entitynet.db`: `1,732,551` `business_records` (`1,732,515` baseline + `36` prior upload sample rows), `1,562,667` `ubid_profiles`, `7,737,427` `match_links` (`524,241` `AUTO_MERGE`, `5,276` `PENDING_REVIEW`, `7,207,910` `SKIPPED`).
3. **Critical Pre-Fix Defects Found & Resolved in Code:**
   - **False-Positive Cluster Explosion:** `app/services/matcher.py` used `MERGE_THRESHOLD = 0.70` (instead of `0.85` per `data/thresholds.json`), and `app/utils/normalization.py` stripped discriminating business-type nouns (`Industries`, `Traders`, `Enterprises`). Consequently, **515,818 / 524,241 (98.4%)** historic `AUTO_MERGE` links scored `< 0.85`, merging unrelated businesses across states (e.g. `193` `"My Industries / Traders / Enterprises"` entities into `IN-C0AHVT673J91G`; `181` `"Ironworkers Local"` US union chapters into `IN-A11N6YA0GZHT6`).
   - **Million-Row API Hangs / DoS Risk:** `GET /api/ubid`, `GET /api/anomalies` (3.12M N+1 SQL queries over 1.56M profiles), `POST /api/analytics/query`, `GET /api/analytics/summary`, and `POST /api/upload` (full 1.73M-row re-match even on 0-row/small uploads) loaded all 1.56M–7.7M rows into RAM or hung on unindexed scans. After optimization, `/api/ubid` responds in `0.025s`, `/api/review/pending` in `0.063s`, `/api/anomalies` in `0.396s`, and `/api/notifications` in `0.003s` live against the 7.08 GB DB.
   - **Broken Endpoints & Persistence Bugs Fixed:** Fixed `/api/anomalies/summary` 404 route shadowing, fixed `/api/graph/build/identifiers` PostgreSQL-only `array_agg()` crash and `BuildGraphResponse` validation error, fixed `backend2` `ResolutionEngine` non-persistence/`"temp"` `MatchLink` bug, fixed `backend/` Stage 1/2 `source_record_id` idempotency, fixed `"private ltd."` suffix remnant, restricted Indian pincode matching to `[1-8][0-9]{5}`, rejected `"00..."` GSTIN state codes, and added `department` CSV column mapping for `CSVUpload.jsx`.
4. **Remaining Blockers / Limitations:** No labeled ground-truth match pairs exist in `train_source1.tsv` or `test_source1.tsv` (precision/recall cannot be computed without manual labeling); the existing 7.08 GB DB retains historical pre-fix clusters, `51` `NULL`-UBID records, and `0` rows in `events`; `siamese_tfidf.pkl` raises a scikit-learn `1.5.1 -> 1.9.1` unpickle warning.

---

## 2. Phase-by-Phase Validation Matrix

| Phase | Scope | Baseline Result | Post-Fix Result | Status |
|---|---|---|---|---|
| 1–2 | Architecture, Docs & DB Inspection | Identified dual backends & 7GB cluster explosion | Fully mapped & verified | **PASS** |
| 3 | Normalization, Parsers & CSV/JSON Ingestion (`tests/test_normalization.py`) | 12 passed, **4 failed** (`private ltd.`, `My Industries`, GSTIN `00`, PIN `9...`) | **16 / 16 passed** | **PASS** |
| 4 | Entity Resolution Edge Cases A–K (`tests/test_entity_resolution.py`) | 7 passed, **5 failed** (threshold `0.70`, idempotency, PAN-GSTIN mismatch, empty-addr homonym, B2 non-persistence) | **12 / 12 passed** | **PASS** |
| 5 | UBID Checksum, Collisions & Clustering (`tests/test_ubid.py`) | 7 / 7 passed (10k unique check, transposition/mutation checks) | **7 / 7 passed** | **PASS** |
| 6, 9, 10 | FastAPI Routes, Review, Analytics, Anomalies, Exports (`tests/test_api.py`) | 5 passed, **2 failed** (`/api/anomalies/summary` 404, SQLite `array_agg` crash) | **7 / 7 passed** | **PASS** |
| 7 | Dataset Validation (`train/test_source1.tsv`, `slice.tsv`) | Global TSVs (~60% US / ~15% FR / ~40-46% IN); **no ground-truth labels** | Precision/Recall unmeasurable without labels | **BLOCKED (No Labels)** |
| 8 | Claims vs Actual DB Verification | Matched DB counts closely (see Section 3) | Historical accuracy % claims unverified | **PARTIAL** |
| 11 | Performance Benchmarks (`slice.tsv` + live 7.08 GB DB) | `/api/ubid`, `/api/anomalies`, `/api/analytics/query` unpaginated OOM/N+1 | Sub-second UI endpoints + `10,224 rows/s` ingest | **PASS** |
| — | Frontend Build & Lint (`npm run build`, `npm run lint`) | Vite 8 build clean | Build `3.53s` (0 errors), Lint `0` errors (`1` warning) | **PASS** |
| — | Live Services (`http://localhost:5173`, `http://127.0.0.1:8000`) | Backend on `:8000` was stopped (`Network error` in UI) | Both servers running & verified HTTP `200` (`ACAO=*`) | **PASS** |

---

## 3. Production Database Metrics vs. Claimed Metrics (`entitynet.db`)

Direct queries against `backend2/backend2/entitynet-backend/entitynet.db` (7.08 GB) and `backend2/.../scripts/validate.py`:

| Metric | Documented Claim (`PROBLEM_STATEMENT.md` / `README.md`) | Observed Database Value | Notes |
|---|---:|---:|---|
| `business_records` total | `1,732,500` | `1,732,551` (`1,732,515` + 36 sample UI upload rows) | `51` rows have `ubid IS NULL` (`15` from `sample_business_records.csv` + `36` sample CSV rows) |
| `ubid_profiles` total | `1,562,667` | `1,562,667` | Exact match; `71,987` multi-record clusters, `1,490,680` singletons; all `ACTIVE` with `risk_score = 0` |
| `match_links` total | `7,737,427` | `7,737,427` | Exact match |
| `AUTO_MERGE` links | `524,240` | `524,241` | `8,423` (`>= 0.85`), `515,464` (`0.70..0.85`), `353` (`== 0.70`), `1` (`< 0.70`) |
| `PENDING_REVIEW` links | `5,277` | `5,276` | Top scores clustered between `0.6986` and `0.6999` |
| `SKIPPED` links | — | `7,207,910` | Stored historically in `match_links` |
| `events` / `graph_edges` / `ubid_aliases` | Populated in dashboard overview | `0` rows each | Demo events/notifications exist only in `data/demo_entitynet.db` |
| Accuracy `91.4%` / Recall `93.2%` / Fraud `87.6%` | Claimed in `README.md` | **Unverified** | No ground-truth labeled pairs exist in `train_source1.tsv` / `test_source1.tsv` |

> **Root `entitynet.db` (835 KB):** Contains `1,000` `S1` rows (`slice.tsv`) with `0` `ubid_profiles` and `0` `match_links`.

---

## 4. Defects Found & Fixed During Audit

### Applied Code & Performance Fixes
1. **`backend/core/normalization.py`**
   - Added missing standalone legal suffixes (`\bprivate\s+ltd\.?`, `\bpvt\.?\s*limited\b`, `\bprivate\b`, `\bpvt\.?\b`) so `"abc private ltd."` strips cleanly to `"abc"`.
   - Restricted `extract_pincode()` to `\b([1-8][0-9]{5})\b` (Indian PIN codes never start with `0` or `9`).
   - Updated `parse_gstin()` to validate state codes against `GST_STATE_CODES` (`"00..."` now rejected).
2. **`backend/core/resolution_engine.py`**
   - Rejected self-contradictory inputs where explicit `pan` disagrees with PAN embedded in `gstin`.
   - Passed `source_record_id`, `address`, and `phone` into `_record_and_return_match()` so Stage 1/2 matches preserve idempotency (`IDEMPOTENT_SOURCE_RECORD_MATCH`).
   - Added numeric identifier conflict guard (`Local 882` vs `Local 860`), pincode mismatch penalty when phone is uncorroborated, and missing-address cap (`< 0.85`) so bare homonyms route to `NEEDS_REVIEW` rather than auto-merging.
3. **`backend2/backend2/entitynet-backend/app/utils/normalization.py`**
   - Removed distinguishing business-type nouns (`enterprises?`, `traders?`, `trading`, `industries`, `industry`) from `LEGAL_SUFFIX_PATTERNS` and canonicalized them (`trading`, `industry`, `enterprise`) instead of erasing them.
   - Restricted Indian 6-digit pincode extraction to `[1-8][0-9]{5}`.
4. **`backend2/backend2/entitynet-backend/app/utils/parser_framework.py` & `csv_parser.py`**
   - Added column mapping for `"department"`, `"source_department"`, `"dept"`, `"registry"` in `CSVParser._map_columns` (so the UI sample CSV retains `GST`, `MCA`, `LABOUR`, `MUNICIPAL` departments).
   - Added UTF-8-SIG / Latin-1 fallback and empty-file handling to `app/utils/csv_parser.py`.
5. **`backend2/backend2/entitynet-backend/app/services/matcher.py` & `clusterer.py` & `api/upload.py`**
   - Aligned `MERGE_THRESHOLD = 0.85` and `REVIEW_THRESHOLD = 0.70` with `data/thresholds.json`; added numeric-token, pincode-conflict, and missing-address guards in `calculate_similarity()`.
   - Added incremental `target_record_ids` blocking match to `EntityMatcher.run_matching()` and incremental `Clusterer.assign_ubids_for_records()` BFS clustering so `POST /api/upload` (`<= 1000` rows) runs in **O(upload)** instead of scanning all 1.73M records and 7.7M links.
   - Added guard in `upload.py` to skip matching/clustering when `0` valid rows survive garbage filtering (e.g. `test_upload.csv`).
6. **`backend2/backend2/entitynet-backend/app/services/resolution_engine.py`**
   - Fixed `NEW_UBID` and `AUTO_MERGE` branches to persist incoming `BusinessRecord` and `UBIDProfile` rows; fixed `PENDING_REVIEW` inserting literal `"temp"` as `record_1_id`; fixed `_get_candidates` filtering away blocking results when PAN/GST is given.
7. **`backend2/backend2/entitynet-backend/app/api/ubid.py`, `anomalies.py`, `analytics.py`, `review.py`, `export.py`, `notifications.py`, `graph.py`, `services/knowledge_graph.py`**
   - **Pagination & Query Optimization:** Paginated `/api/ubid` (`limit=100`, surfaces multi-record clusters cleanly in ~11–25 ms), removed the 1.56M-profile N+1 loop in `/api/anomalies`, SQL-pre-filtered pincodes with early exit at 50 rows in `POST /api/analytics/query`, used SQL `GROUP BY` aggregates in `/api/analytics/summary` and `/api/notifications`, switched human review `APPROVE` to `assign_ubids_for_records()`, and bounded `/api/export/entities/*`.
   - **Route Ordering & Compatibility:** Moved `/api/anomalies/summary` before `/api/anomalies/{ubid}`; gave `BuildGraphResponse.matchlinks` a default of `0`; replaced PostgreSQL-only `func.array_agg()` in `KnowledgeGraphService.build_from_shared_identifiers()` with dialect-agnostic grouping.

---

## 5. Observed Benchmarks & Test Results

### Automated Regression Suite (`pytest` after final edits)
- Command: `C:\Users\asus\AppData\Local\Programs\Python\Python311\python.exe -m pytest tests/test_normalization.py tests/test_entity_resolution.py tests/test_ubid.py tests/test_api.py -v`
- Result: **42 passed, 0 failed** in `4.40s` *(note: API tests use isolated temporary SQLite databases via dependency overrides and `ZeroSocketASGIClient`)*.

### Built-In Pipeline Validator (`scripts/validate.py` on 7.08 GB DB)
- `[1] Ingestion`: **PASS** (`1,732,551` records, `1,732,551` normalized_name, `1,732,550` name_key)
- `[2] TF-IDF Matcher`: **PASS** (`siamese_tfidf.pkl` loaded, same-entity `0.848 >= 0.70`, diff-entity `0.140 < 0.40`)
- `[6] Nullable fields`: **FAIL** *(false alarm from existing 51 test/sample records that intentionally carry PAN/GST/Phone)*

### Pipeline & Live HTTP Performance
- **`slice.tsv` (1,000 rows, isolated SQLite):** Ingestion `0.098s` (`10,224 rows/s`), matching `0.616s` (`499` pairs -> `0` false auto-merges, `9` `PENDING_REVIEW`, `490` `SKIPPED`), clustering `0.002s`.
- **Live HTTP Probes against running servers (`http://localhost:5173` + `http://127.0.0.1:8000` backed by 7.08 GB DB):**
  - `GET /` (Vite frontend): `200 OK` in `0.036s`
  - `GET /health`: `200 OK` in `0.021s` (`ACAO=*`)
  - `GET /api/ubid`: `200 OK` in `0.025s` (`21,179` bytes)
  - `GET /api/review/pending?limit=5`: `200 OK` in `0.063s`
  - `GET /api/anomalies`: `200 OK` in `0.396s`
  - `GET /api/notifications`: `200 OK` in `0.003s`
  - `POST /api/analytics/query` (pincode `560001`): `200 OK` in `14.947s` *(unindexed `business_records.address` scan)*

---

## 6. Scoring Breakdown (Evidence-Based: **78 / 100**)

| Criterion | Score | Max | Basis |
|---|---:|---:|---|
| 1. Problem Statement Compliance | 9 | 10 | End-to-end resolution, UBID minting, review, audit & UI complete; dual-backend & synthetic-empty events limit production readiness |
| 2. Data Ingestion & Parsers | 8 | 10 | `10.2k rows/s` streaming SQLite/PG ingest + pluggable parsers verified; batch CLI skips contact/tax columns & GSTR Excel unimplemented |
| 3. Normalization & Blocking | 8 | 10 | Fixed suffix over-stripping, `private ltd.`, GSTIN `'00'`, and `[1-8]` PIN regex; historic 7GB DB rows still hold pre-fix strings |
| 4. Entity Resolution Quality | 13 | 20 | Threshold (`0.85`/`0.70`) & number/pincode/idempotency fixes pass 12/12 tests; historic 7GB DB holds pre-fix `0.70` false merges; no ground-truth labels |
| 5. UBID Integrity & Clustering | 9 | 10 | Crockford Luhn mod-32 verified (`0/10k` collisions), incremental DSU added; `51` NULL UBIDs remain in historic DB |
| 6. Human Review Governance | 8 | 10 | Pending queue, Approve/Reject/Defer & `AuditLog` pass E2E in ms; `backend2` review merges omit `UBIDAlias` table |
| 7. Intelligence, Analytics & Export | 7 | 10 | Fixed `/api/ubid`, `/api/anomalies`, `/api/anomalies/summary`, `array_agg` crash; 7GB DB lacks `events`/`graph_edges` data & address index |
| 8. Edge-Case Robustness & Security | 8 | 10 | 42/42 tests pass across malformed inputs & boundary cases; Redis RQ/in-memory rate-limit/auth disabled in default local mode |
| 9. Frontend & API Integration | 4 | 5 | Vite build (`0` err), ESLint (`0` err), live UI + API (`:5173` <-> `:8000`) verified HTTP 200; dual-backend split remains |
| 10. Reproducibility & Honesty | 4 | 5 | DB counts verified directly; historical accuracy % claims unverified without labeled benchmark dataset |
| **TOTAL** | **78** | **100** | |

---

## 7. Recommended Follow-Up Actions
1. **Re-run batch matching & clustering** against a clean or re-ingested copy of Indian registry data using the updated `0.85`/`0.70` thresholds and fixed normalizer so the `515,818` low-confidence `< 0.85` historical merges are corrected.
2. **Add labeled evaluation pairs** (`truth_pairs.csv`) and execute `backend/scripts/validate_matching.py score` to establish empirical Precision, Recall, and F1.
3. **Add SQLite/PG indexes** on `business_records(pan)`, `business_records(gst)`, `business_records(phone)`, and `ubid_profiles(risk_score, status)` to accelerate `/api/lookup` and `/api/analytics/*` to sub-100ms on 1.73M rows.
4. **Consolidate backends** (`backend/` + `backend2/backend2/entitynet-backend/`) into a single canonical FastAPI app.
