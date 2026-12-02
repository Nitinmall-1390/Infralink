# Problem Statement — Infralink

**Unified Business Identity & Active Intelligence Platform for Government Registries**

## Background

Indian business data lives in departmental silos. GST, municipal licences, labour
registrations and industry records each independently capture the same business —
with their own schema, their own spellings, and no shared identifier. A shop
registered with four departments becomes four unrelated entities in four databases.

## Problem statement

Given heterogeneous departmental registries containing millions of business records
with noisy names, abbreviated addresses and missing contact fields, design and build
a system that:

1. **Ingests** records from any department (CSV / API) without modifying source systems.
2. **Resolves entities** — identifies which records refer to the same real-world
   business even when names, addresses or phones differ.
3. **Mints one permanent, collision-free UBID** (Unique Business Identifier) per
   resolved business.
4. **Keeps a human-governed audit trail** — gray-zone merge decisions are reviewed
   by humans with full explanations, and every decision is logged.
5. **Exposes the unified registry** for analytics, compliance-gap queries, risk
   flagging and export.

## Why it is hard

- **Fuzzy identity:** the same business appears as "Siliguri Flower Pvt Ltd",
  "Siliguri Lifespaces Pvt Ltd", "S. Flower & Sons" — transliteration drift,
  abbreviations, missing phones.
- **Scale:** pairwise comparison explodes combinatorially. The linked dataset alone
  spans 1,732,500 records producing 7,737,427 scored candidate links.
- **Cost of error:** a wrong merge corrupts a legal identity; a missed merge keeps
  paying a ghost. Uncertain decisions therefore need human review with evidence.

## Implemented in this repository

- TF-IDF + fuzzy matching engine with three-band thresholds (auto-merge / review / skip).
- Threshold-graph clustering with Crockford base32 UBID minting (`IN-` + 12-char body + mod-32 checksum).
- FastAPI backend: `/api/upload`, `/api/match`, `/api/cluster`, `/api/review`,
  `/api/ubid`, `/api/analytics`, `/api/anomalies`, `/api/export`.
- React operator dashboard: resolution queue, knowledge mind-map, UBID profiles,
  reviewer governance, analytics, risk intelligence — in 10 Indian languages.
- Linked registry results: **1,732,500 records → 1,562,667 UBIDs**, 524,240
  auto-merged pairs, 5,277 pairs routed to human review.

## Impact

- One verified business list shared across departments — no ministry pays a duplicate.
- Fraud and shell-company signals surface through duplicate and anomaly detection.
- Schemes, subsidies and inspections target real entities instead of registry ghosts.
