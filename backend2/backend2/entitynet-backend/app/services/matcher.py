"""
EntityNet Blocking-based Entity Matcher
=========================================
Replaces the O(n²) full-scan with a blocking strategy:
  1. Group records by (name_key, phonetic_key) — pre-computed during ingestion.
  2. Only compare pairs that share a blocking key (same soundex bucket).
  3. Score each candidate pair with EntityMatcher.calculate_similarity().
  4. Persist AUTO_MERGE / PENDING_REVIEW links; skip LOW-score pairs.

At 1.73 M records a naïve O(n²) would require ~1.5 trillion comparisons.
Blocking reduces this to a manageable number of within-bucket comparisons
(typically a few million at most for blocks of ≤ 200 records).
"""

import re
import uuid
import logging
from collections import defaultdict
from typing import Optional
from sqlalchemy.orm import Session
from sqlalchemy import or_
from app.models.database import BusinessRecord, MatchLink
from app.services.siamese_model import SiameseMatcher
from fuzzywuzzy import fuzz

logger = logging.getLogger(__name__)

# ── Thresholds (aligned with data/thresholds.json) ────────────────────────────
MERGE_THRESHOLD   = 0.85   # AUTO_MERGE  ≥ 0.85
REVIEW_THRESHOLD  = 0.70   # PENDING_REVIEW  0.70–0.85
MAX_BLOCK_SIZE    = 200    # skip blocks larger than this (too generic a key)
BATCH_COMMIT_SIZE = 1000   # flush to DB every N links
_PIN_RE = re.compile(r"\b([1-8][0-9]{5})\b")


def _normalize_name(name: str) -> str:
    """Lightweight name normaliser for comparison (not for storage)."""
    if not name:
        return ""
    name = name.lower().strip()

    # Canonical synonyms
    subs = [
        (r'\bpharma\b', 'pharmaceuticals'),
        (r'\belectronics?\b', 'electronics'),
        (r'\btextiles?\b', 'textiles'),
        (r'\bent\b\.?', 'enterprise'),
        (r'\benterprize?s?\b', 'enterprise'),
        (r'\bhotels?\b', 'hotel'),
        (r'\bfoods?\b', 'food'),
        (r'\bproducts?\b', 'product'),
        (r'\bfarms?\b', 'farm'),
        (r'\btraders?\b', 'trading'),
        (r'\binds?\b\.?', 'industry'),
        (r'\bindustries\b', 'industry'),
    ]
    for pattern, repl in subs:
        name = re.sub(pattern, repl, name)

    # Strip legal suffixes
    stopwords = [
        r'\bpvt\.?\s*ltd\.?', r'\bprivate\s+limited\b', r'\bltd\.?\b',
        r'\blimited\b', r'\bco\.?\b', r'\bcompany\b', r'\bcorp\b',
        r'\bcorporation\b', r'\bllc\b', r'\bllp\b', r'\binc\.?\b',
        r'\bworld\b', r'\bindia\b',
    ]
    for pattern in stopwords:
        name = re.sub(pattern, '', name)

    name = re.sub(r'[^\w\s]', ' ', name)
    name = re.sub(r'\s+', ' ', name).strip()
    return name


class EntityMatcher:
    def __init__(self, db: Session):
        self.db = db
        self.siamese = SiameseMatcher()

    # ------------------------------------------------------------------ #
    # Similarity scoring                                                   #
    # ------------------------------------------------------------------ #

    def calculate_similarity(
        self,
        record1: BusinessRecord,
        record2: BusinessRecord,
    ) -> float:
        """Return a similarity score in [0, 1]."""

        # 1. Hard identifier checks (PAN / GST)
        pan1 = (record1.pan or "").strip().upper() or None
        pan2 = (record2.pan or "").strip().upper() or None
        gst1 = (record1.gst or "").strip().upper() or None
        gst2 = (record2.gst or "").strip().upper() or None

        if (pan1 and pan2 and pan1 != pan2) or (gst1 and gst2 and gst1 != gst2):
            return 0.10   # Conflicting hard IDs → definitely different

        if (pan1 and pan2 and pan1 == pan2) or (gst1 and gst2 and gst1 == gst2):
            return 0.95   # Matching hard IDs → same entity

        # 2. Name similarity & distinguishing number guard
        name1_norm = _normalize_name(record1.normalized_name or record1.name or "")
        name2_norm = _normalize_name(record2.normalized_name or record2.name or "")

        nums1 = set(re.findall(r"\b\d+\b", name1_norm))
        nums2 = set(re.findall(r"\b\d+\b", name2_norm))
        if nums1 and nums2 and nums1 != nums2:
            return 0.30   # Mismatched unit/local/branch numbers

        fuzzy_raw  = fuzz.token_sort_ratio(
            (record1.name or "").lower(), (record2.name or "").lower()
        ) / 100.0
        fuzzy_norm = fuzz.token_sort_ratio(name1_norm, name2_norm) / 100.0
        name_fuzzy = max(fuzzy_raw, fuzzy_norm)

        name_tfidf = self.siamese.predict_similarity(name1_norm, name2_norm)

        # Blended name score: TF-IDF weighted higher when fitted
        if self.siamese.is_fitted():
            name_sim = (name_tfidf * 0.60) + (name_fuzzy * 0.40)
        else:
            name_sim = (name_tfidf * 0.40) + (name_fuzzy * 0.60)

        # 3. Address & pincode similarity
        addr1 = (record1.normalized_address or record1.address or "").strip()
        addr2 = (record2.normalized_address or record2.address or "").strip()
        has_addr = len(addr1) > 5 and len(addr2) > 5
        phone1 = getattr(record1, "phone", None)
        phone2 = getattr(record2, "phone", None)
        phone_match = bool(phone1 and phone2 and phone1 == phone2)

        if has_addr:
            addr_sim = fuzz.token_sort_ratio(addr1.lower(), addr2.lower()) / 100.0
            final_score = (name_sim * 0.65) + (addr_sim * 0.35)
            pin1 = _PIN_RE.search(addr1)
            pin2 = _PIN_RE.search(addr2)
            if pin1 and pin2 and pin1.group(1) != pin2.group(1) and not phone_match:
                final_score = min(final_score, REVIEW_THRESHOLD - 0.05)
        else:
            if phone_match and name_sim >= 0.70:
                final_score = max(name_sim, MERGE_THRESHOLD)
            else:
                final_score = min(name_sim, MERGE_THRESHOLD - 0.03)

        return round(min(final_score, 1.0), 4)

    # ------------------------------------------------------------------ #
    # Blocking-based matching  (scalable)                                  #
    # ------------------------------------------------------------------ #

    def run_matching(
        self,
        source: str = None,
        limit: int = 0,
        target_record_ids: Optional[set] = None,
    ) -> dict:
        """
        Run entity matching using pre-computed blocking keys.
        When `target_record_ids` is supplied (e.g. incremental CSV upload),
        only queries records/links in those target buckets to stay O(upload).
        """
        logger.info("Building blocking index ...")

        # Load only the columns we need (avoid ORM overhead for 1.73M rows)
        query = self.db.query(
            BusinessRecord.id,
            BusinessRecord.name,
            BusinessRecord.normalized_name,
            BusinessRecord.address,
            BusinessRecord.normalized_address,
            BusinessRecord.phone,
            BusinessRecord.pan,
            BusinessRecord.gst,
            BusinessRecord.name_key,
            BusinessRecord.phonetic_key,
        )

        target_set = set(target_record_ids) if target_record_ids else None
        if target_set is not None:
            if not target_set:
                return {"autoMerged": 0, "pendingReview": 0, "skipped": 0, "total": 0, "totalPairs": 0}
            target_rows = query.filter(BusinessRecord.id.in_(target_set)).all()
            target_keys = {(r.name_key or "UNKNOWN", r.phonetic_key or "UNKNOWN") for r in target_rows}
            target_pans = {r.pan for r in target_rows if r.pan}
            target_gsts = {r.gst for r in target_rows if r.gst}
            blocks: dict[tuple, list] = defaultdict(list)
            seen_ids = set()
            for nk, pk in target_keys:
                bucket_rows = (
                    query.filter(BusinessRecord.name_key == nk, BusinessRecord.phonetic_key == pk)
                    .limit(MAX_BLOCK_SIZE)
                    .all()
                )
                for rec in bucket_rows:
                    if rec.id not in seen_ids:
                        blocks[(nk, pk)].append(rec)
                        seen_ids.add(rec.id)
            if target_pans or target_gsts:
                id_filters = []
                if target_pans:
                    id_filters.append(BusinessRecord.pan.in_(target_pans))
                if target_gsts:
                    id_filters.append(BusinessRecord.gst.in_(target_gsts))
                for rec in query.filter(or_(*id_filters)).limit(MAX_BLOCK_SIZE).all():
                    id_key = ("ID", rec.pan or rec.gst)
                    blocks[id_key].append(rec)
            total_records = len(seen_ids)
        else:
            if source:
                query = query.filter(BusinessRecord.source_department == source)
            if limit and limit > 0:
                query = query.limit(limit)

            # Index: (name_key, phonetic_key) -> list of records
            blocks = defaultdict(list)
            total_records = 0
            for rec in query.yield_per(5000):
                key = (rec.name_key or "UNKNOWN", rec.phonetic_key or "UNKNOWN")
                blocks[key].append(rec)
                total_records += 1

        logger.info(
            "Loaded %d records into %d blocking buckets.", total_records, len(blocks)
        )

        auto_merged    = 0
        pending_review = 0
        skipped        = 0
        total_pairs    = 0
        new_links      = []

        # Existing links set: indexed lookup when incremental; full scan only on full batch
        existing_pairs: set[frozenset] = set()
        if target_set is not None:
            existing_q = self.db.query(MatchLink.record_1_id, MatchLink.record_2_id).filter(
                or_(
                    MatchLink.record_1_id.in_(target_set),
                    MatchLink.record_2_id.in_(target_set),
                )
            )
            for link in existing_q.all():
                existing_pairs.add(frozenset([link.record_1_id, link.record_2_id]))
        else:
            for link in self.db.query(MatchLink.record_1_id, MatchLink.record_2_id).yield_per(10000):
                existing_pairs.add(frozenset([link.record_1_id, link.record_2_id]))

        for block_key, recs in blocks.items():
            if len(recs) < 2:
                continue  # no pairs possible

            if len(recs) > MAX_BLOCK_SIZE:
                logger.debug(
                    "Skipping oversized block %s (%d records)", block_key, len(recs)
                )
                continue

            for i in range(len(recs)):
                for j in range(i + 1, len(recs)):
                    r1, r2 = recs[i], recs[j]
                    if target_set is not None and r1.id not in target_set and r2.id not in target_set:
                        continue
                    pair_key = frozenset([r1.id, r2.id])
                    total_pairs += 1

                    if pair_key in existing_pairs:
                        continue  # idempotent — skip already-evaluated pairs

                    score = self.calculate_similarity(r1, r2)

                    if score >= MERGE_THRESHOLD:
                        decision = "AUTO_MERGE"
                        auto_merged += 1
                    elif score >= REVIEW_THRESHOLD:
                        decision = "PENDING_REVIEW"
                        pending_review += 1
                    else:
                        skipped += 1
                        existing_pairs.add(pair_key)
                        continue   # don't persist SKIPPED links (saves space)

                    n1 = _normalize_name(r1.normalized_name or r1.name or "")
                    n2 = _normalize_name(r2.normalized_name or r2.name or "")

                    link = MatchLink(
                        id=str(uuid.uuid4()),
                        record_1_id=r1.id,
                        record_2_id=r2.id,
                        similarity_score=score,
                        decision=decision,
                        decision_reason=(
                            f"score={score:.3f} | names: '{n1}' ↔ '{n2}'"
                        ),
                        matched_fields={
                            "fields": ["name", "address"],
                            "breakdown": {
                                "name_normalized_1": n1,
                                "name_normalized_2": n2,
                                "score": round(score * 100, 1),
                            },
                        },
                    )
                    new_links.append(link)
                    existing_pairs.add(pair_key)

                    # Batch commit
                    if len(new_links) >= BATCH_COMMIT_SIZE:
                        self.db.bulk_save_objects(new_links)
                        self.db.commit()
                        logger.info(
                            "Committed %d links (auto=%d, review=%d) …",
                            len(new_links), auto_merged, pending_review,
                        )
                        new_links = []

        # Final flush
        if new_links:
            self.db.bulk_save_objects(new_links)
            self.db.commit()

        logger.info(
            "Matching complete. Pairs=%d  AutoMerge=%d  PendingReview=%d  Skipped=%d",
            total_pairs, auto_merged, pending_review, skipped,
        )

        return {
            "autoMerged":    auto_merged,
            "pendingReview": pending_review,
            "skipped":       skipped,
            "total":         total_records,
            "totalPairs":    total_pairs,
        }