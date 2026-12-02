"""
Infralink Resolution Engine — Single entry point for identity resolution.

Pipeline:
1. Exact Key Lookup (PAN, GST, CIN) → Redis cache → DB
2. Blocking-based Candidate Retrieval (name_key + phonetic_key)
3. ML Scoring (Siamese + Fuzzy + Address)
4. Decision: AUTO_MERGE (≥0.70) | PENDING_REVIEW (0.45-0.70) | NEW_UBID (<0.45)
5. UBID Assignment (reuse existing or generate new)
6. Persist MatchLinks + Update BusinessRecord.ubid

All heavy operations (blocking, ML) can run async via job queue.
Sync path (<200ms): exact lookup + cache → return UBID or enqueue for async.
"""

import logging
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional, List, Dict, Any
from sqlalchemy.orm import Session
from sqlalchemy import or_

from app.models.entities import BusinessRecord, MatchLink, UBIDProfile
from app.services.matcher import EntityMatcher, MERGE_THRESHOLD, REVIEW_THRESHOLD
from app.services.ubid_generator import (
    generate_national_ubid,
    validate_national_ubid,
    generate_ubid_for_cluster,
)
from app.utils.normalization import normalize_business_name, generate_blocking_keys

logger = logging.getLogger(__name__)

# ── Thresholds (aligned with matcher.py & data/thresholds.json) ───────────────
MAX_CANDIDATES = 50       # Max candidates to score per resolution


class ResolutionDecision(str, Enum):
    """Resolution outcome."""
    EXACT_MATCH = "EXACT_MATCH"       # Hard ID match (PAN/GST)
    AUTO_MERGE = "AUTO_MERGE"         # ML score ≥ 0.70
    PENDING_REVIEW = "PENDING_REVIEW" # ML score 0.45-0.70
    NEW_UBID = "NEW_UBID"             # No matches, new entity
    CONFLICT = "CONFLICT"             # Conflicting hard IDs


@dataclass
class ResolutionResult:
    """Result of identity resolution."""
    decision: ResolutionDecision
    ubid: Optional[str] = None
    matched_record_id: Optional[str] = None
    similarity_score: float = 0.0
    matched_fields: Dict[str, Any] = field(default_factory=dict)
    candidates_evaluated: int = 0
    processing_time_ms: float = 0.0
    details: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "decision": self.decision.value,
            "ubid": self.ubid,
            "matched_record_id": self.matched_record_id,
            "similarity_score": self.similarity_score,
            "matched_fields": self.matched_fields,
            "candidates_evaluated": self.candidates_evaluated,
            "processing_time_ms": round(self.processing_time_ms, 2),
            "details": self.details,
        }


class ResolutionEngine:
    """
    Core identity resolution engine.
    
    Usage:
        engine = ResolutionEngine(db_session)
        result = engine.resolve(record_data)
        # result.decision, result.ubid, etc.
    """
    
    def __init__(self, db: Session, use_cache: bool = True):
        self.db = db
        self.use_cache = use_cache
        self.matcher = EntityMatcher(db)
        self._cache = {}  # Simple in-memory cache; replace with Redis in production
    
    def resolve(
        self,
        name: str,
        address: Optional[str] = None,
        pan: Optional[str] = None,
        gst: Optional[str] = None,
        cin: Optional[str] = None,
        phone: Optional[str] = None,
        source_department: str = "API",
        source_record_id: Optional[str] = None,
    ) -> ResolutionResult:
        """
        Resolve a business record to a UBID.
        
        Args:
            name: Business name (required)
            address: Business address
            pan: PAN number
            gst: GST number
            cin: Corporate Identification Number
            phone: Phone number
            source_department: Source department code
            source_record_id: Source system record ID
        
        Returns:
            ResolutionResult with decision, UBID, and details
        """
        start_time = time.perf_counter()
        
        # Normalize inputs
        norm_name = normalize_business_name(name) if name else ""
        norm_addr, postal = None, None
        if address:
            from app.utils.normalization import normalize_address
            norm_addr, postal = normalize_address(address)
        
        pan_norm = pan.upper().strip() if pan else None
        gst_norm = gst.upper().strip() if gst else None
        cin_norm = cin.upper().strip() if cin else None
        
        # ──────────────────────────────────────────────────────────────────────
        # STAGE 1: Exact Key Lookup (PAN → GST → CIN)
        # ──────────────────────────────────────────────────────────────────────
        
        # PAN exact match (highest confidence)
        if pan_norm:
            result = self._exact_lookup(pan=pan_norm)
            if result:
                elapsed = (time.perf_counter() - start_time) * 1000
                return ResolutionResult(
                    decision=ResolutionDecision.EXACT_MATCH,
                    ubid=result.ubid,
                    matched_record_id=result.id,
                    similarity_score=1.0,
                    matched_fields={"method": "PAN", "value": pan_norm},
                    candidates_evaluated=1,
                    processing_time_ms=elapsed,
                    details=f"Exact PAN match: {pan_norm}",
                )
        
        # GST exact match
        if gst_norm:
            result = self._exact_lookup(gst=gst_norm)
            if result:
                elapsed = (time.perf_counter() - start_time) * 1000
                return ResolutionResult(
                    decision=ResolutionDecision.EXACT_MATCH,
                    ubid=result.ubid,
                    matched_record_id=result.id,
                    similarity_score=1.0,
                    matched_fields={"method": "GST", "value": gst_norm},
                    candidates_evaluated=1,
                    processing_time_ms=elapsed,
                    details=f"Exact GST match: {gst_norm}",
                )
        
        # CIN exact match (via UBIDProfile anchor)
        if cin_norm:
            result = self._exact_lookup(cin=cin_norm)
            if result:
                elapsed = (time.perf_counter() - start_time) * 1000
                return ResolutionResult(
                    decision=ResolutionDecision.EXACT_MATCH,
                    ubid=result.ubid,
                    matched_record_id=result.id,
                    similarity_score=1.0,
                    matched_fields={"method": "CIN", "value": cin_norm},
                    candidates_evaluated=1,
                    processing_time_ms=elapsed,
                    details=f"Exact CIN match: {cin_norm}",
                )
        
        # ──────────────────────────────────────────────────────────────────────
        # STAGE 2: Blocking-based Candidate Retrieval
        # ──────────────────────────────────────────────────────────────────────
        candidates = self._get_candidates(norm_name, norm_addr, pan_norm, gst_norm)
        
        if not candidates:
            # No candidates → persist new entity & assign UBID
            ubid = generate_national_ubid()
            self._persist_new_entity(
                ubid=ubid, name=name, norm_name=norm_name, address=address, norm_addr=norm_addr,
                pan=pan_norm, gst=gst_norm, phone=phone,
                source_department=source_department, source_record_id=source_record_id,
            )
            elapsed = (time.perf_counter() - start_time) * 1000
            return ResolutionResult(
                decision=ResolutionDecision.NEW_UBID,
                ubid=ubid,
                matched_record_id=None,
                similarity_score=0.0,
                matched_fields={"method": "none"},
                candidates_evaluated=0,
                processing_time_ms=elapsed,
                details="No candidates found; new UBID assigned",
            )
        
        # ──────────────────────────────────────────────────────────────────────
        # STAGE 3: ML Scoring
        # ──────────────────────────────────────────────────────────────────────
        # Create a temporary record for scoring
        temp_record = BusinessRecord(
            id="temp",
            name=name,
            normalized_name=norm_name,
            address=address,
            normalized_address=norm_addr,
            pan=pan_norm,
            gst=gst_norm,
            name_key=generate_blocking_keys(norm_name)[0],
            phonetic_key=generate_blocking_keys(norm_name)[1],
        )
        
        best_score = 0.0
        best_candidate = None
        best_breakdown = {}
        
        for candidate in candidates[:MAX_CANDIDATES]:
            # Check for conflicting hard IDs
            conflict = self._check_hard_id_conflict(temp_record, candidate)
            if conflict:
                elapsed = (time.perf_counter() - start_time) * 1000
                return ResolutionResult(
                    decision=ResolutionDecision.CONFLICT,
                    ubid=None,
                    matched_record_id=candidate.id,
                    similarity_score=0.1,
                    matched_fields={"conflict": conflict},
                    candidates_evaluated=1,
                    processing_time_ms=elapsed,
                    details=f"Conflicting hard ID: {conflict}",
                )
            
            score = self.matcher.calculate_similarity(temp_record, candidate)
            
            if score > best_score:
                best_score = score
                best_candidate = candidate
                best_breakdown = {
                    "candidate_name": candidate.name,
                    "candidate_normalized": candidate.normalized_name,
                    "candidate_id": candidate.id,
                }
        
        # ──────────────────────────────────────────────────────────────────────
        # STAGE 4: Decision
        # ──────────────────────────────────────────────────────────────────────
        elapsed = (time.perf_counter() - start_time) * 1000
        
        if best_score >= MERGE_THRESHOLD and best_candidate:
            # AUTO_MERGE: Assign same UBID as matched record and persist incoming record
            ubid = best_candidate.ubid or generate_ubid_for_cluster(
                db=self.db,
                anchor_type="NAME",
                anchor_value=best_candidate.name,
            )
            self._assign_ubid(best_candidate.id, ubid)
            self._persist_linked_record(
                ubid=ubid, name=name, norm_name=norm_name, address=address, norm_addr=norm_addr,
                pan=pan_norm, gst=gst_norm, phone=phone,
                source_department=source_department, source_record_id=source_record_id,
            )
            
            return ResolutionResult(
                decision=ResolutionDecision.AUTO_MERGE,
                ubid=ubid,
                matched_record_id=best_candidate.id,
                similarity_score=best_score,
                matched_fields={
                    "method": "ML_BLOCKING",
                    "breakdown": best_breakdown,
                    "score": round(best_score * 100, 1),
                },
                candidates_evaluated=len(candidates),
                processing_time_ms=elapsed,
                details=f"Auto-merged with {best_candidate.name} (score={best_score:.3f})",
            )
        
        elif best_score >= REVIEW_THRESHOLD and best_candidate:
            # PENDING_REVIEW: Persist incoming provisional record first, then create real MatchLink
            provisional_ubid = generate_national_ubid()
            new_rec_id = self._persist_new_entity(
                ubid=provisional_ubid, name=name, norm_name=norm_name, address=address, norm_addr=norm_addr,
                pan=pan_norm, gst=gst_norm, phone=phone,
                source_department=source_department, source_record_id=source_record_id,
            )
            
            self._create_match_link(
                record_1_id=new_rec_id,
                record_2_id=best_candidate.id,
                score=best_score,
                decision="PENDING_REVIEW",
                breakdown=best_breakdown,
            )
            
            return ResolutionResult(
                decision=ResolutionDecision.PENDING_REVIEW,
                ubid=provisional_ubid,
                matched_record_id=best_candidate.id,
                similarity_score=best_score,
                matched_fields={
                    "method": "ML_BLOCKING",
                    "breakdown": best_breakdown,
                    "score": round(best_score * 100, 1),
                },
                candidates_evaluated=len(candidates),
                processing_time_ms=elapsed,
                details=f"Pending review for {best_candidate.name} (score={best_score:.3f})",
            )
        
        else:
            # NEW_UBID: No confident match -> persist new entity & UBID
            ubid = generate_national_ubid()
            self._persist_new_entity(
                ubid=ubid, name=name, norm_name=norm_name, address=address, norm_addr=norm_addr,
                pan=pan_norm, gst=gst_norm, phone=phone,
                source_department=source_department, source_record_id=source_record_id,
            )
            return ResolutionResult(
                decision=ResolutionDecision.NEW_UBID,
                ubid=ubid,
                matched_record_id=None,
                similarity_score=best_score,
                matched_fields={
                    "method": "ML_BLOCKING",
                    "breakdown": best_breakdown,
                    "score": round(best_score * 100, 1),
                },
                candidates_evaluated=len(candidates),
                processing_time_ms=elapsed,
                details=f"No confident match (best={best_score:.3f}); new UBID assigned",
            )
    
    def _exact_lookup(
        self,
        pan: Optional[str] = None,
        gst: Optional[str] = None,
        cin: Optional[str] = None,
    ) -> Optional[BusinessRecord]:
        """Exact identifier lookup with optional cache."""
        cache_key = f"exact:{pan or ''}:{gst or ''}:{cin or ''}"
        
        if self.use_cache and cache_key in self._cache:
            return self._cache[cache_key]
        
        query = self.db.query(BusinessRecord)
        conditions = []
        
        if pan:
            conditions.append(BusinessRecord.pan == pan)
        if gst:
            conditions.append(BusinessRecord.gst == gst)
        # CIN would be in raw_data or anchor_value
        if cin:
            from app.models.entities import UBIDProfile
            profile = self.db.query(UBIDProfile).filter(
                UBIDProfile.anchor_type == "CIN",
                UBIDProfile.anchor_value == cin,
            ).first()
            if profile:
                # Get a record with this UBID
                record = self.db.query(BusinessRecord).filter(
                    BusinessRecord.ubid == profile.ubid
                ).first()
                if record:
                    if self.use_cache:
                        self._cache[cache_key] = record
                    return record
        
        if conditions:
            record = query.filter(or_(*conditions)).first()
            if record and self.use_cache:
                self._cache[cache_key] = record
            return record
        
        return None
    
    def _get_candidates(
        self,
        norm_name: str,
        norm_addr: Optional[str],
        pan: Optional[str],
        gst: Optional[str],
    ) -> List[BusinessRecord]:
        """Get candidate records using blocking keys (optionally broadened by PAN/GST)."""
        name_key, phonetic_key = generate_blocking_keys(norm_name)
        conditions = [
            BusinessRecord.name_key == name_key,
            BusinessRecord.phonetic_key == phonetic_key,
        ]
        if pan:
            conditions.append(BusinessRecord.pan == pan)
        if gst:
            conditions.append(BusinessRecord.gst == gst)
        return self.db.query(BusinessRecord).filter(or_(*conditions)).limit(MAX_CANDIDATES * 2).all()

    def _persist_new_entity(
        self,
        ubid: str,
        name: str,
        norm_name: str,
        address: Optional[str],
        norm_addr: Optional[str],
        pan: Optional[str],
        gst: Optional[str],
        phone: Optional[str],
        source_department: str,
        source_record_id: Optional[str],
    ) -> str:
        """Persist a new BusinessRecord and its UBIDProfile."""
        rec_id = str(uuid.uuid4())
        nk, pk = generate_blocking_keys(norm_name)
        rec = BusinessRecord(
            id=rec_id,
            source_record_id=str(source_record_id) if source_record_id else rec_id,
            source_department=source_department,
            name=name,
            normalized_name=norm_name,
            address=address,
            normalized_address=norm_addr,
            name_key=nk,
            phonetic_key=pk,
            phone=phone,
            pan=pan,
            gst=gst,
            ubid=ubid,
            created_at=datetime.utcnow(),
        )
        anchor_type = "PAN" if pan else ("GST" if gst else "NAME")
        anchor_value = pan or gst or name
        profile = UBIDProfile(
            ubid=ubid,
            canonical_name=name,
            canonical_address=address,
            anchor_type=anchor_type,
            anchor_value=anchor_value,
            status="ACTIVE",
            risk_score=0.0,
            source_departments=[source_department],
            record_ids=[rec_id],
            created_at=datetime.utcnow(),
            updated_at=datetime.utcnow(),
        )
        self.db.add(rec)
        self.db.add(profile)
        self.db.commit()
        return rec_id

    def _persist_linked_record(
        self,
        ubid: str,
        name: str,
        norm_name: str,
        address: Optional[str],
        norm_addr: Optional[str],
        pan: Optional[str],
        gst: Optional[str],
        phone: Optional[str],
        source_department: str,
        source_record_id: Optional[str],
    ) -> str:
        """Persist an incoming record under an existing resolved UBID and update its profile."""
        rec_id = str(uuid.uuid4())
        nk, pk = generate_blocking_keys(norm_name)
        rec = BusinessRecord(
            id=rec_id,
            source_record_id=str(source_record_id) if source_record_id else rec_id,
            source_department=source_department,
            name=name,
            normalized_name=norm_name,
            address=address,
            normalized_address=norm_addr,
            name_key=nk,
            phonetic_key=pk,
            phone=phone,
            pan=pan,
            gst=gst,
            ubid=ubid,
            created_at=datetime.utcnow(),
        )
        self.db.add(rec)
        profile = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == ubid).first()
        if profile:
            profile.source_departments = sorted(list(set((profile.source_departments or []) + [source_department])))
            profile.record_ids = list(set((profile.record_ids or []) + [rec_id]))
            profile.updated_at = datetime.utcnow()
        self.db.commit()
        return rec_id
    
    def _check_hard_id_conflict(
        self,
        record1: BusinessRecord,
        record2: BusinessRecord,
    ) -> Optional[str]:
        """Check for conflicting hard identifiers."""
        pan1 = (record1.pan or "").strip().upper() or None
        pan2 = (record2.pan or "").strip().upper() or None
        gst1 = (record1.gst or "").strip().upper() or None
        gst2 = (record2.gst or "").strip().upper() or None
        
        if pan1 and pan2 and pan1 != pan2:
            return f"PAN mismatch: {pan1} vs {pan2}"
        if gst1 and gst2 and gst1 != gst2:
            return f"GST mismatch: {gst1} vs {gst2}"
        return None
    
    def _assign_ubid(self, record_id: str, ubid: str) -> None:
        """Assign UBID to a record and update profile."""
        record = self.db.query(BusinessRecord).filter(BusinessRecord.id == record_id).first()
        if record:
            record.ubid = ubid
            self.db.commit()
    
    def _create_match_link(
        self,
        record_1_id: str,
        record_2_id: str,
        score: float,
        decision: str,
        breakdown: Dict,
    ) -> MatchLink:
        """Create a MatchLink for review."""
        import uuid
        link = MatchLink(
            id=str(uuid.uuid4()),
            record_1_id=record_1_id,
            record_2_id=record_2_id,
            similarity_score=score,
            decision=decision,
            decision_reason=f"score={score:.3f} | candidate: {breakdown.get('candidate_name', 'unknown')}",
            matched_fields={
                "fields": ["name", "address"],
                "breakdown": breakdown,
            },
        )
        self.db.add(link)
        self.db.commit()
        return link


def create_resolution_engine(db: Session) -> ResolutionEngine:
    """Factory function for dependency injection."""
    return ResolutionEngine(db)


# FastAPI dependency
def get_resolution_engine(db: Session = None) -> ResolutionEngine:
    """FastAPI dependency for resolution engine."""
    from app.models.database import SessionLocal
    if db is None:
        db = SessionLocal()
    return ResolutionEngine(db)