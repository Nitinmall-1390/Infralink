<div align="center">

```text
     ██╗███╗   ██╗███████╗██████╗  █████╗ ██╗      ██╗██╗  ██╗
     ██║████╗  ██║██╔════╝██╔══██╗██╔══██╗██║      ██║██║ ██╔╝
     ██║██╔██╗ ██║█████╗  ██████╔╝███████║██║      ██║█████╔╝
     ██║██║╚██╗██║██╔══╝  ██╔══██╗██╔══██║██║      ██║██╔═██╗
     ██║██║ ╚████║██║     ██║  ██║██║  ██║███████╗ ██║██║  ██╗
     ╚═╝╚═╝  ╚═══╝╚═╝     ╚═╝  ╚═╝╚═╝  ╚═╝╚══════╝ ╚═╝╚═╝  ╚═╝
```

### **One Business. Four Records. One Identity.**
*Cross-department entity resolution, cryptographic UBID minting, and governance intelligence for fragmented registries.*

<p>
  <img src="https://img.shields.io/badge/Python-3.11+-3776AB?style=flat-square&logo=python&logoColor=white" alt="Python 3.11+" />
  <img src="https://img.shields.io/badge/FastAPI-Backend-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/React_19-Vite_8-172824?style=flat-square&logo=react&logoColor=61DAFB" alt="React 19 + Vite 8" />
  <img src="https://img.shields.io/badge/Pytest-42%2F42_Passing-2A7B6F?style=flat-square&logo=pytest&logoColor=white" alt="42/42 Pytest Passing" />
  <img src="https://img.shields.io/badge/UBID-Crockford_Luhn--32-FC4C02?style=flat-square" alt="Crockford Base32 Luhn-32" />
</p>

<p>
  <a href="#why-infralink">The Problem</a> ·
  <a href="#resolution-pipeline">Architecture</a> ·
  <a href="#dashboard-modules">Platform Modules</a> ·
  <a href="#verified-metrics">Verified Benchmarks</a> ·
  <a href="#quickstart">Quickstart</a>
</p>

<br/>

<a href="./brag-output/brag.mp4">
  <img src="./docs/infralink-demo.gif" alt="Infralink End-to-End Platform Demo" width="100%" />
</a>

<sub>
  <strong>Watch with audio:</strong> <a href="./brag-output/brag.mp4">Full HD Launch Video (<code>brag-output/brag.mp4</code>)</a> ·
  <a href="./brag-output/brag.jpg">Poster Still</a> ·
  <a href="./brag-output/brag-plan.md">Storyboard</a>
  <br/>
  <em>Background track: "Happy Beats / Business Moves Vol. 11" by Sascha Ende (<a href="https://ende.app/en">ende.app</a>, CC BY 4.0) · UI SFX (CC0)</em>
</sub>

</div>

---

## Why Infralink

Every real-world enterprise leaves fragmented trails across **GST portals**, **Municipal Trade Licences**, **Labour Registrations**, **MCA filings**, **FSSAI**, and **Industry databases** — under mismatched legal suffixes, punctuation variants, or incomplete addresses.

**Infralink** acts as a non-invasive intelligence overlay on top of existing departmental databases — resolving duplicate records into one **permanent Unique Business Identifier (UBID)** without altering legacy source systems.

| Source Registry | Raw Fragmented Record | Canonicalized Form | Assigned Identity |
|---|---|---|---|
| **GST Registry** | `Siliguri Flower Pvt Ltd` | `siliguri flower pvt ltd` | `IN-7K4M2Q9X5T6A` |
| **Municipal Licence** | `S. Flower & Sons` | `s flower sons` + address/PIN block | `IN-7K4M2Q9X5T6A` |
| **Labour Registration** | `Siliguri Flower Private Limited` | `siliguri flower pvt ltd` | `IN-7K4M2Q9X5T6A` |
| **Industry Records** | `Siliguri Flower Pvt. Ltd.` | `siliguri flower pvt ltd` | `IN-7K4M2Q9X5T6A` |

> Full architectural analysis and audit findings live in [`PROBLEM_STATEMENT.md`](./PROBLEM_STATEMENT.md), [`DESIGN.md`](./DESIGN.md), and [`INFRALINK_FINAL_AUDIT_REPORT.md`](./INFRALINK_FINAL_AUDIT_REPORT.md).

---

## Resolution Pipeline

```text
  ┌─────────────────────────────────────────────────────────────────────┐
  │                   FRONTEND (React 19 + Vite 8 + XYFlow)             │
  │  Editorial Landing Page (src/components/landing/new/*)              │
  │  6-Module Operator Dashboard (Resolution · Graph · UBID · Review ·  │
  │  Analytics Query · Risk Intelligence · 10-Language UI · Exports)    │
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

## Dashboard Modules

| Module | Source File | What It Does |
|---|---|---|
| **Entity Resolution & Ingestion** | [`EntityResolution.jsx`](./src/components/dashboard/EntityResolution.jsx) · [`CSVUpload.jsx`](./src/components/dashboard/CSVUpload.jsx) | Multi-department CSV drag-and-drop upload, live sample download, incremental `O(upload)` blocking/matching, and merge/reject actions |
| **Knowledge Graph** | [`GraphVisualization.jsx`](./src/components/dashboard/GraphVisualization.jsx) | Interactive `@xyflow/react` hierarchy expanding from UBID registry hubs down to department nodes and individual registrations |
| **UBID Profile** | [`UBIDProfile.jsx`](./src/components/dashboard/UBIDProfile.jsx) | Searchable golden record with canonical legal attributes, anchor identifier, compliance events, audit timeline, and deduplication trigger |
| **Reviewer Panel** | [`ReviewerPanel.jsx`](./src/components/dashboard/ReviewerPanel.jsx) | Human-in-the-loop governance queue for borderline similarity bands and orphaned event re-attachment |
| **Analytics & Queries** | [`AnalyticsPanel.jsx`](./src/components/dashboard/AnalyticsPanel.jsx) | Cross-department filtering across lifecycle status, target pincode, and missing compliance event windows |
| **Risk Intelligence & Exports** | [`RiskIntelligence.jsx`](./src/components/dashboard/RiskIntelligence.jsx) · [`ExportMenu.jsx`](./src/components/dashboard/ExportMenu.jsx) | Anomaly/dormancy risk scanner plus CSV and printable HTML intelligence reports |

---

## Verified Metrics

Measured directly against the repository test suites, ingestion scripts, and local registry database (`backend2/backend2/entitynet-backend/entitynet.db`):

| Benchmark / Check | Verified Result | Notes |
|---|---|---|
| **Automated Test Suite (`tests/`)** | **`42 / 42` passing** | Normalization, ER edge cases A–K, 10k-UBID collision + Luhn-32 mutation checks, FastAPI endpoints |
| **Frontend Build & Lint** | **`0` lint errors · clean build** | ESLint + Vite 8 production bundle (`npm run lint`, `npm run build`) |
| **Streaming TSV Ingestion** | **`10,224 rows/s`** | Chunked SQLite ingestion benchmark on `slice.tsv` (`1,000` rows) |
| **Linked Records (`entitynet.db`)** | **`1,732,551` records** | `1,732,515` baseline + `36` sample records (7.08 GB local DB, gitignored) |
| **UBID Registry Coverage** | **`1,562,667` UBIDs** | `71,987` multi-record clusters + `1,490,680` singletons |
| **Evaluated Record Pairs** | **`7,737,427` links** | `524,241` `AUTO_MERGE` · `5,276` `PENDING_REVIEW` · `7,207,910` `SKIPPED` |
| **Live DB Endpoint Latency** | **`3ms – 396ms`** | Paginated `/api/notifications`, `/api/ubid`, `/api/review/pending`, `/api/anomalies` |

> **Dataset Note:** Multi-gigabyte TSV dumps (`train_source1.tsv`, `test_source1.tsv`) and SQLite databases (`*.db*`) are excluded via `.gitignore`. Compact fixtures (`slice.tsv`, `sample_business_records.csv`, `sample_gst_invoice.txt`) are committed for immediate local testing.

---

## Quickstart

### Prerequisites
- **Node.js** `18+` (tested with Node / Vite 8)
- **Python** `3.11+`

### 1. Install Dependencies
```bash
git clone https://github.com/Nitinmall-1390/Infralink.git
cd Infralink

# Frontend
npm install

# Backend (EntityNet UI API)
cd backend2/backend2/entitynet-backend
pip install -r requirements.txt
cd ../../..
```

### 2. Optional Configuration
SQLite runs out of the box with zero configuration. For PostgreSQL or Redis background workers:
```bash
cp backend2/backend2/entitynet-backend/.env.example backend2/backend2/entitynet-backend/.env
```

### 3. Start Platform (Backend + Frontend)
```powershell
# Single command on Windows:
npm start
# or
.\start-all.bat
```
Or run services separately:
```powershell
# Terminal 1 — FastAPI Backend (http://127.0.0.1:8000, Swagger at /docs)
.\start-backend.ps1

# Terminal 2 — React + Vite UI (http://localhost:5173)
npm run dev
```
*(Optional)* Start the standalone National Core API on port `8001`:
```bash
uvicorn backend.main:app --host 0.0.0.0 --port 8001 --reload
```

### 4. Run Tests & Verification
```bash
# Pytest suite (42 tests: normalization, resolution edge cases, UBID checksums, API routes)
python -m pytest tests/ -v

# Frontend lint & build
npm test
npm run build
```

---

## Project Structure

```text
Infralink/
├── backend/                          # National UBID core engine, document parsers & FastAPI routes
├── backend2/backend2/entitynet-backend/
│   ├── app/                          # Active dashboard FastAPI backend, matcher, clusterer, lifecycle & graph
│   ├── scripts/                      # Streaming ingest, TF-IDF training, matching, clustering & validate.py
│   └── run.py                        # Uvicorn dev launcher (port 8000)
├── data/                             # thresholds.json, blocking_rules.json & demo DB builder
├── docs/
│   └── infralink-demo.gif            # Looping README demo walkthrough
├── brag-output/                      # Scored 720p launch video, Frame-0 poster, storyboard & share copy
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
