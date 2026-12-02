<div align="center">

```
     ██╗███╗   ██╗███████╗██████╗  █████╗ ██╗      ██╗██╗  ██╗
     ██║████╗  ██║██╔════╝██╔══██╗██╔══██╗██║      ██║██║ ██╔╝
     ██║██╔██╗ ██║█████╗  ██████╔╝███████║██║      ██║█████╔╝
     ██║██║╚██╗██║██╔══╝  ██╔══██╗██╔══██║██║      ██║██╔═██╗
     ██║██║ ╚████║██║     ██║  ██║██║  ██║███████╗██║██║  ██╗
     ╚═╝╚═╝  ╚═══╝╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝╚═╝╚═╝  ╚═╝

      UNIFIED BUSINESS IDENTITY & ACTIVE INTELLIGENCE PLATFORM
```

**One Business. Four Records. One Identity.**  
<sub>Cross-department entity resolution, permanent UBID assignment, and governance intelligence for government registries</sub>

</div>

---

## Overview

Business records across GST portals, municipal trade licences, labour registrations, FSSAI, MCA filings, and industry databases often describe the same real-world enterprise with inconsistent spellings, abbreviations, transliterations, addresses, or missing contact fields. **Infralink** operates as an intelligence overlay on top of existing registries — without modifying source systems — to unify fragmented records into a single permanent **Unique Business Identifier (UBID)**.

For full problem context and design specifications, see [`PROBLEM_STATEMENT.md`](./PROBLEM_STATEMENT.md), [`DESIGN.md`](./DESIGN.md), and the latest verification report in [`INFRALINK_FINAL_AUDIT_REPORT.md`](./INFRALINK_FINAL_AUDIT_REPORT.md).

---

## Core Architecture

```
  ┌─────────────────────────────────────────────────────────────────────┐
  │                        FRONTEND (React 19 + Vite 8)                 │
  │  Editorial Landing Page (src/components/landing/new/*)              │
  │  6-Module Operator Dashboard (Entity Resolution, Knowledge Graph,   │
  │  UBID Profile, Human Review, Analytics Query, Risk Intelligence)    │
  └───────────────────────────────┬─────────────────────────────────────┘
                                  │ REST / CORS (http://127.0.0.1:8000)
  ┌───────────────────────────────▼─────────────────────────────────────┐
  │                       FASTAPI API SERVICES                          │
  │  • EntityNet UI API: backend2/backend2/entitynet-backend/app/main.py│
  │  • National Core API: backend/main.py                               │
  │  /api/upload · /api/resolve · /api/match · /api/cluster · /api/ubid │
  │  /api/review · /api/lookup · /api/analytics · /api/anomalies        │
  │  /api/events · /api/export · /api/graph · /api/documents            │
  └───────────────────────────────┬─────────────────────────────────────┘
                                  │ SQLAlchemy ORM (WAL SQLite / PostgreSQL)
  ┌───────────────────────────────▼─────────────────────────────────────┐
  │                  ENTITY RESOLUTION & GOVERNANCE ENGINE              │
  │  1. Normalize   — Unicode cleanup, transliteration, suffix canon.,  │
  │                   PIN ([1-8]\d{5}), 10-digit mobile, PAN, GSTIN     │
  │  2. Block       — Exact keys (PAN/GST/Phone) + Soundex + prefix     │
  │  3. Score       — Char n-gram TF-IDF (60%) + Token-Sort Fuzzy (40%) │
  │                   + Address/PIN/numeric-identifier conflict guards  │
  │  4. Tiered Gate — AUTO_MERGE (>= 0.85) | REVIEW (0.70-0.85) | NEW   │
  │  5. Mint UBID   — IN- + 12 Crockford Base32 chars + Luhn mod-32 chk │
  └─────────────────────────────────────────────────────────────────────┘
```

---

## Implemented Modules & Key Capabilities

### Landing & Operator Dashboard (`src/`)
- **Landing Experience (`src/components/landing/new/`):** `NewNavbar`, `HeroSection` with `DatabaseMergeViz`, `ProblemSection`, `HowItWorksSection`, `CapabilitiesSection`, `IntelligenceSection`, `HumanReviewSection`, `ResultsSection`, `FinalCTASection`, and `NewFooter`.
- **Interactive Dashboard (`src/components/dashboard/`):**
  - `EntityResolution` & `CSVUpload` — Multi-department CSV ingestion, live sample dataset download, and interactive merge/reject queue.
  - `GraphVisualization` — Interactive `@xyflow/react` hierarchical entity -> department -> raw source record explorer.
  - `UBIDProfile` — Searchable canonical profile viewer with anchor details, linked department records, events, audit log timeline, and deduplication trigger.
  - `ReviewerPanel` — Side-by-side human governance for borderline matches and orphaned compliance events.
  - `AnalyticsPanel` — Cross-department compliance filtering by lifecycle status, pincode, and missing event windows.
  - `RiskIntelligence` & `ExportMenu` — Anomaly/risk scanner dashboard and CSV/printable HTML report exports.
  - Multi-language selector (`src/i18n/translations.js` supporting 10 languages) and theme toggle.

### Resolution, UBID & Ingestion Backends
- **EntityNet UI Backend (`backend2/backend2/entitynet-backend/`):** Full dashboard API (`/api/upload`, `/api/match`, `/api/cluster`, `/api/review`, `/api/ubid`, `/api/lookup`, `/api/analytics/*`, `/api/anomalies/*`, `/api/events/*`, `/api/export/*`, `/api/lifecycle/*`, `/api/notifications/*`, `/api/graph/*`) with incremental upload matching (`O(upload)`), paginated queries, SQLite/PostgreSQL dual engine support, and optional Redis RQ background jobs.
- **National Resolution Core (`backend/`):** Modular resolution engine (`ResolutionEngine`), document parsers (`parse_gst_invoice_text`, `parse_fssai_license_text`, `parse_mca_filing_text`), `NationalClusterer`, `UBIDAlias` merge redirection, and batch endpoint (`/api/resolve/batch`).

---

## Verified Repository Metrics & Test Results

- **Automated Test Suite (`tests/`):** `42 / 42` pytest tests passing across normalization, blocking, parsers, entity resolution edge cases, Crockford Base32 Luhn mod-32 UBID integrity (10k-ID uniqueness + mutation/transposition detection), and isolated API workflows.
- **Ingestion Benchmark (`slice.tsv`, 1,000 rows):** `10,224 rows/s` SQLite chunked ingestion.
- **Linked Registry Snapshot (`entitynet.db`, 7.08 GB local dataset — excluded from Git):**
  - `1,732,551` business records (`1,732,515` ingested + `36` sample records)
  - `1,562,667` UBID profiles (`71,987` multi-record clusters, `1,490,680` singletons)
  - `7,737,427` evaluated `MatchLink` pairs (`524,241` `AUTO_MERGE`, `5,276` `PENDING_REVIEW`, `7,207,910` `SKIPPED`)

> **Note:** Large raw TSV datasets (`train_source1.tsv`, `test_source1.tsv`) and SQLite databases (`*.db`, `*.db-wal`, `*.db-shm`) are excluded via `.gitignore`. A compact `1,000`-row sample is provided in `slice.tsv`, along with `sample_business_records.csv` and `sample_gst_invoice.txt`.

---

## Quickstart

### Prerequisites
- **Node.js** 18+ (tested with Node / Vite 8)
- **Python** 3.11+

### 1. Install Dependencies
```bash
# Clone the repository
git clone https://github.com/Nitinmall-1390/Infralink.git
cd Infralink

# Install frontend dependencies
npm install

# Install backend dependencies
cd backend2/backend2/entitynet-backend
pip install -r requirements.txt
cd ../../..
```

### 2. Configure Environment (Optional)
SQLite works out of the box with zero configuration. For PostgreSQL or Redis background workers:
```bash
cp backend2/backend2/entitynet-backend/.env.example backend2/backend2/entitynet-backend/.env
```

### 3. Run Both Frontend & Backend
```powershell
# Single command (Windows PowerShell / Batch):
npm start
# or
.\start-all.bat
```
Or start services independently:
```powershell
# Terminal 1 — Backend API (http://localhost:8000, Swagger at /docs)
.\start-backend.ps1

# Terminal 2 — Frontend UI (http://localhost:5173)
npm run dev
```
*(Optional)* To run the newer National Core API instead:
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
```

### 4. Run Tests & Checks
```bash
# Backend unit, UBID, entity-resolution, and API tests (42 tests)
python -m pytest tests/ -v

# Frontend lint and production bundle
npm run lint
npm run build
```

---

## Project Structure

```
Infralink/
├── backend/                          # National UBID core engine, document parsers & FastAPI routes
├── backend2/backend2/entitynet-backend/
│   ├── app/                          # Active dashboard FastAPI backend, matcher, clusterer, lifecycle & graph
│   ├── scripts/                      # Streaming ingest, TF-IDF training, matching, clustering & validate.py
│   └── run.py                        # Uvicorn dev launcher (port 8000)
├── data/                             # thresholds.json, blocking_rules.json & demo DB builder
├── src/
│   ├── components/landing/new/       # Public editorial landing page sections
│   ├── components/dashboard/         # 6 interactive governance & analytics modules
│   └── i18n/translations.js          # Multi-language localization dictionary
├── tests/                            # Pytest suites (normalization, resolution, UBID, API)
├── INFRALINK_FINAL_AUDIT_REPORT.md   # Evidence-based audit findings, fixes & benchmarks
├── PROBLEM_STATEMENT.md              # Detailed problem definition & requirements
├── DESIGN.md                         # UI design system tokens & standards
├── ingest.py                         # Root ingestion CLI wrapper
├── slice.tsv / sample_business_records.csv / sample_gst_invoice.txt
└── start-all.ps1 / start-all.bat / start-backend.ps1
```
