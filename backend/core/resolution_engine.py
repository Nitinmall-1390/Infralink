"""
Infralink Core Identity Resolution Engine.
Implements the 2-stage National Resolution Pipeline:
1. Exact Key Match (GSTIN / PAN / FSSAI / CIN / Phone) -> 100% confidence immediate resolution
2. ML Fuzzy Match via Blocking Keys (TF-IDF + Token-sort fuzzy + Address similarity):
   - score >= 0.85        -> AUTO_MERGE -> Existing UBID (RESOLVED)
   - 0.70 <= score < 0.85 -> PENDING_REVIEW -> Provisional UBID + Human Review Queue (NEEDS_REVIEW)
   - score < 0.70        -> NEW_BUSINESS -> Fresh National UBID generated (NEW)

Features:
- Idempotent: Submitting the same business twice returns the exact same UBID
- Merge redirection: Checks UBIDAlias table so merged entities always resolve to canonical UBID
- Audit trail: Every resolution is logged with timestamp, decision path, and evidence
"""

import json
import logging
import re
import uuid
from datetime import datetime
from typing import Dict, Any, Optional, List, Tuple
from sqlalchemy.orm import Session
from sqlalchemy import or_
from fuzzywuzzy import fuzz

from backend.db.models import (
    BusinessRecord,
    UBIDProfile,
    MatchLink,
    UBIDAlias,
    AuditLog,
)
from backend.core.ubid import generate_national_ubid, validate_national_ubid
from backend.core.normalization import (
    normalize_business_name,
    normalize_address,
    normalize_phone,
    normalize_pan,
    parse_gstin,
    extract_pincode,
)
from backend.core.blocking import generate_blocking_keys
from backend.ml.model import matcher_service

logger = logging.getLogger(__name__)

# Decision Thresholds
AUTO_MERGE_THRESHOLD = 0.85
REVIEW_THRESHOLD_MIN = 0.70


class ResolutionResult:
    def __init__(
        self,
        ubid: str,
        status: str,  # RESOLVED, NEW, NEEDS_REVIEW
        confidence: float,
        decision_path: str,
        match_evidence: Dict[str, Any],
        is_provisional: bool = False,
        audit_id: Optional[int] = None,
    ):
        self.ubid = ubid
        self.status = status
        self.confidence = round(confidence, 4)
        self.decision_path = decision_path
        self.match_evidence = match_evidence
        self.is_provisional = is_provisional
        self.audit_id = audit_id

    def to_dict(self) -> Dict[str, Any]:
        return {
            "ubid": self.ubid,
            "status": self.status,
            "confidence": self.confidence,
            "decision_path": self.decision_path,
            "is_provisional": self.is_provisional,
            "match_evidence": self.match_evidence,
            "audit_id": self.audit_id,
        }


class ResolutionEngine:
    def __init__(self, db: Session):
        self.db = db

    def resolve_canonical_ubid(self, ubid: str) -> str:
        """Checks if UBID was merged and redirects to canonical UBID."""
        alias = self.db.query(UBIDAlias).filter(UBIDAlias.old_ubid == ubid).first()
        if alias:
            return alias.canonical_ubid
        return ubid

    def resolve_record(
        self,
        name: str,
        address: Optional[str] = None,
        phone: Optional[str] = None,
        email: Optional[str] = None,
        gstin: Optional[str] = None,
        pan: Optional[str] = None,
        cin: Optional[str] = None,
        fssai_id: Optional[str] = None,
        license_numbers: Optional[Dict[str, str]] = None,
        pincode: Optional[str] = None,
        source_department: str = "API_SUBMISSION",
        source_record_id: Optional[str] = None,
        actor: str = "API_USER",
    ) -> ResolutionResult:
        """
        Resolves an incoming business record or parsed document against the master registry.
        """
        raw_name = (name or "").strip()
        if not raw_name:
            raise ValueError("Business name is mandatory for resolution.")

        # ── Attribute Extraction & Normalization ──────────────────────────────
        norm_name = normalize_business_name(raw_name)
        norm_address, extracted_pin = normalize_address(address)
        pin = pincode or extracted_pin
        norm_phone = normalize_phone(phone)
        norm_pan = normalize_pan(pan)
        gst_info = parse_gstin(gstin)
        norm_gst = gst_info["gstin"] if gst_info["valid"] else None
        if norm_pan and gst_info["valid"] and gst_info.get("pan") and norm_pan != gst_info["pan"]:
            raise ValueError(
                f"Conflicting PAN '{norm_pan}' and GSTIN-embedded PAN '{gst_info['pan']}'."
            )
        if not norm_pan and gst_info.get("pan"):
            norm_pan = gst_info["pan"]

        # ── Idempotency Check: Same Source Record ID + Department ─────────────
        if source_record_id:
            existing_rec = self.db.query(BusinessRecord).filter(
                BusinessRecord.source_record_id == str(source_record_id),
                BusinessRecord.source_department == source_department,
            ).first()
            if existing_rec and existing_rec.ubid:
                canonical_ubid = self.resolve_canonical_ubid(existing_rec.ubid)
                return ResolutionResult(
                    ubid=canonical_ubid,
                    status="RESOLVED",
                    confidence=1.0,
                    decision_path="IDEMPOTENT_SOURCE_RECORD_MATCH",
                    match_evidence={
                        "matched_by": "source_record_id",
                        "source_department": source_department,
                        "source_record_id": source_record_id,
                    },
                )

        # ══════════════════════════════════════════════════════════════════════
        # STAGE 1: EXACT IDENTIFIER MATCH (100% Confidence)
        # ══════════════════════════════════════════════════════════════════════
        # 1.1 Match by GSTIN
        if norm_gst:
            # Check UBIDProfile anchor
            profile = self.db.query(UBIDProfile).filter(
                UBIDProfile.anchor_type == "GST",
                UBIDProfile.anchor_value == norm_gst,
            ).first()
            if profile:
                target_ubid = self.resolve_canonical_ubid(profile.ubid)
                return self._record_and_return_match(
                    ubid=target_ubid,
                    evidence={"identifier": "GSTIN", "value": norm_gst, "entity_name": profile.canonical_name},
                    decision_path="EXACT_KEY_MATCH_GSTIN",
                    source_dept=source_department,
                    source_record_id=source_record_id,
                    raw_data={"name": raw_name, "address": address, "phone": norm_phone, "gst": norm_gst, "pan": norm_pan},
                    actor=actor,
                )

            # Check BusinessRecord GSTIN
            matched_rec = self.db.query(BusinessRecord).filter(
                BusinessRecord.gst == norm_gst,
                BusinessRecord.ubid.isnot(None),
            ).first()
            if matched_rec and matched_rec.ubid:
                target_ubid = self.resolve_canonical_ubid(matched_rec.ubid)
                return self._record_and_return_match(
                    ubid=target_ubid,
                    evidence={"identifier": "GSTIN_RECORD", "value": norm_gst, "entity_name": matched_rec.name},
                    decision_path="EXACT_KEY_MATCH_GSTIN",
                    source_dept=source_department,
                    source_record_id=source_record_id,
                    raw_data={"name": raw_name, "address": address, "phone": norm_phone, "gst": norm_gst, "pan": norm_pan},
                    actor=actor,
                )

        # 1.2 Match by PAN
        if norm_pan:
            profile = self.db.query(UBIDProfile).filter(
                UBIDProfile.anchor_type == "PAN",
                UBIDProfile.anchor_value == norm_pan,
            ).first()
            if profile:
                target_ubid = self.resolve_canonical_ubid(profile.ubid)
                return self._record_and_return_match(
                    ubid=target_ubid,
                    evidence={"identifier": "PAN", "value": norm_pan, "entity_name": profile.canonical_name},
                    decision_path="EXACT_KEY_MATCH_PAN",
                    source_dept=source_department,
                    source_record_id=source_record_id,
                    raw_data={"name": raw_name, "address": address, "phone": norm_phone, "gst": norm_gst, "pan": norm_pan},
                    actor=actor,
                )

            matched_rec = self.db.query(BusinessRecord).filter(
                BusinessRecord.pan == norm_pan,
                BusinessRecord.ubid.isnot(None),
            ).first()
            if matched_rec and matched_rec.ubid:
                target_ubid = self.resolve_canonical_ubid(matched_rec.ubid)
                return self._record_and_return_match(
                    ubid=target_ubid,
                    evidence={"identifier": "PAN_RECORD", "value": norm_pan, "entity_name": matched_rec.name},
                    decision_path="EXACT_KEY_MATCH_PAN",
                    source_dept=source_department,
                    source_record_id=source_record_id,
                    raw_data={"name": raw_name, "address": address, "phone": norm_phone, "gst": norm_gst, "pan": norm_pan},
                    actor=actor,
                )

        # 1.3 Match by FSSAI ID or CIN
        for ident_type, ident_val in [("FSSAI", fssai_id), ("CIN", cin)]:
            if ident_val:
                clean_val = str(ident_val).strip().upper()
                profile = self.db.query(UBIDProfile).filter(
                    UBIDProfile.anchor_type == ident_type,
                    UBIDProfile.anchor_value == clean_val,
                ).first()
                if profile:
                    target_ubid = self.resolve_canonical_ubid(profile.ubid)
                    return self._record_and_return_match(
                        ubid=target_ubid,
                        evidence={"identifier": ident_type, "value": clean_val, "entity_name": profile.canonical_name},
                        decision_path=f"EXACT_KEY_MATCH_{ident_type}",
                        source_dept=source_department,
                        source_record_id=source_record_id,
                        raw_data={"name": raw_name, "address": address, "phone": norm_phone, ident_type.lower(): clean_val},
                        actor=actor,
                    )

        # ══════════════════════════════════════════════════════════════════════
        # STAGE 2: ML FUZZY MATCH VIA BLOCKING KEYS
        # ══════════════════════════════════════════════════════════════════════
        blocking_keys = generate_blocking_keys(
            name=raw_name,
            address=address,
            phone=phone,
            pan=norm_pan,
            gstin=norm_gst,
            pincode=pin,
        )

        candidates = self._fetch_candidates(
            name_key=blocking_keys["name_key"],
            phonetic_key=blocking_keys["phonetic_key"],
            phone_key=blocking_keys["phone_key"],
            limit=100,
        )

        best_candidate = None
        best_score = 0.0
        best_breakdown = {}

        for cand in candidates:
            score, breakdown = self._score_pair(
                query_name=norm_name,
                query_addr=norm_address,
                query_pin=pin,
                query_phone=norm_phone,
                query_pan=norm_pan,
                query_gst=norm_gst,
                cand=cand,
            )
            if score > best_score:
                best_score = score
                best_candidate = cand
                best_breakdown = breakdown

        # Decision based on thresholds
        if best_candidate and best_score >= AUTO_MERGE_THRESHOLD:
            # AUTO_MERGE -> Existing Golden Record
            target_ubid = self.resolve_canonical_ubid(best_candidate.ubid)
            return self._record_and_return_match(
                ubid=target_ubid,
                evidence={
                    "matched_by": "ML_FUZZY_MODEL",
                    "matched_candidate_name": best_candidate.name,
                    "matched_candidate_id": best_candidate.id,
                    "score_breakdown": best_breakdown,
                },
                decision_path="ML_FUZZY_AUTO_MERGE",
                source_dept=source_department,
                source_record_id=source_record_id,
                raw_data={"name": raw_name, "address": address, "phone": norm_phone, "pan": norm_pan, "gst": norm_gst},
                confidence=best_score,
                actor=actor,
            )

        elif best_candidate and best_score >= REVIEW_THRESHOLD_MIN:
            # PENDING_REVIEW -> Provisional UBID + Human Queue
            new_record_id = str(uuid.uuid4())
            provisional_ubid = generate_national_ubid()

            new_rec = BusinessRecord(
                id=new_record_id,
                source_record_id=source_record_id or new_record_id,
                source_department=source_department,
                name=raw_name,
                normalized_name=norm_name,
                address=address,
                normalized_address=norm_address,
                country="IN",
                phone=norm_phone,
                pan=norm_pan,
                gst=norm_gst,
                name_key=blocking_keys["name_key"],
                phonetic_key=blocking_keys["phonetic_key"],
                ubid=provisional_ubid,
                created_at=datetime.utcnow(),
            )
            self.db.add(new_rec)

            # Enqueue into match_links for human review
            link_id = str(uuid.uuid4())
            match_link = MatchLink(
                id=link_id,
                record_1_id=best_candidate.id,
                record_2_id=new_record_id,
                similarity_score=best_score,
                decision="PENDING_REVIEW",
                decision_reason=f"ML Fuzzy score {best_score:.3f} between [{REVIEW_THRESHOLD_MIN}, {AUTO_MERGE_THRESHOLD})",
                matched_fields={
                    "fields": ["name", "address"],
                    "breakdown": best_breakdown,
                },
                created_at=datetime.utcnow(),
            )
            self.db.add(match_link)

            # Log audit
            audit = AuditLog(
                entity_id=provisional_ubid,
                action="RESOLUTION_PENDING_REVIEW",
                details={
                    "provisional_ubid": provisional_ubid,
                    "candidate_ubid": best_candidate.ubid,
                    "candidate_name": best_candidate.name,
                    "similarity_score": best_score,
                    "link_id": link_id,
                },
                actor=actor,
                created_at=datetime.utcnow(),
            )
            self.db.add(audit)
            self.db.commit()

            return ResolutionResult(
                ubid=provisional_ubid,
                status="NEEDS_REVIEW",
                confidence=best_score,
                decision_path="PENDING_HUMAN_REVIEW",
                is_provisional=True,
                match_evidence={
                    "candidate_ubid": best_candidate.ubid,
                    "candidate_name": best_candidate.name,
                    "candidate_department": best_candidate.source_department,
                    "score_breakdown": best_breakdown,
                    "review_link_id": link_id,
                },
                audit_id=audit.id,
            )

        else:
            # NEW_BUSINESS -> Generate Fresh National UBID
            fresh_ubid = generate_national_ubid()
            anchor_type = "PAN" if norm_pan else ("GST" if norm_gst else "NAME")
            anchor_val = norm_pan or norm_gst or raw_name

            # Create new BusinessRecord
            rec_id = str(uuid.uuid4())
            new_rec = BusinessRecord(
                id=rec_id,
                source_record_id=source_record_id or rec_id,
                source_department=source_department,
                name=raw_name,
                normalized_name=norm_name,
                address=address,
                normalized_address=norm_address,
                country="IN",
                phone=norm_phone,
                pan=norm_pan,
                gst=norm_gst,
                name_key=blocking_keys["name_key"],
                phonetic_key=blocking_keys["phonetic_key"],
                ubid=fresh_ubid,
                created_at=datetime.utcnow(),
            )
            self.db.add(new_rec)

            # Create new UBIDProfile Golden Record
            profile = UBIDProfile(
                ubid=fresh_ubid,
                canonical_name=raw_name,
                canonical_address=address,
                anchor_type=anchor_type,
                anchor_value=anchor_val,
                status="ACTIVE",
                risk_score=0.0,
                source_departments=[source_department],
                record_ids=[rec_id],
                created_at=datetime.utcnow(),
                updated_at=datetime.utcnow(),
            )
            self.db.add(profile)

            # Audit log
            audit = AuditLog(
                entity_id=fresh_ubid,
                action="RESOLUTION_NEW_REGISTRATION",
                details={
                    "anchor_type": anchor_type,
                    "anchor_value": anchor_val,
                    "source_department": source_department,
                    "best_score_observed": best_score,
                },
                actor=actor,
                created_at=datetime.utcnow(),
            )
            self.db.add(audit)
            self.db.commit()

            return ResolutionResult(
                ubid=fresh_ubid,
                status="NEW",
                confidence=1.0,
                decision_path="NEW_BUSINESS_REGISTRATION",
                match_evidence={
                    "reason": "No existing identity matched thresholds (best candidate score < 0.70)",
                    "best_observed_score": best_score,
                    "anchor_type": anchor_type,
                },
                audit_id=audit.id,
            )

    # ── Helpers ───────────────────────────────────────────────────────────────

    def _fetch_candidates(
        self,
        name_key: str,
        phonetic_key: str,
        phone_key: Optional[str] = None,
        limit: int = 100,
    ) -> List[BusinessRecord]:
        """Fetches candidates matching blocking keys with valid UBIDs."""
        filters = []
        if phone_key:
            filters.append(BusinessRecord.phone == phone_key)
        if name_key and name_key != "UNKNOWN":
            filters.append(BusinessRecord.name_key == name_key)
        if phonetic_key and phonetic_key != "Z000":
            filters.append(BusinessRecord.phonetic_key == phonetic_key)

        if not filters:
            return []

        return (
            self.db.query(BusinessRecord)
            .filter(
                BusinessRecord.ubid.isnot(None),
                or_(*filters),
            )
            .limit(limit)
            .all()
        )

    def _score_pair(
        self,
        query_name: str,
        query_addr: str,
        query_pan: Optional[str],
        query_gst: Optional[str],
        cand: BusinessRecord,
        query_pin: Optional[str] = None,
        query_phone: Optional[str] = None,
    ) -> Tuple[float, Dict[str, Any]]:
        """Calculates blended similarity between query record and a candidate."""
        # 1. Hard Conflict check
        if (query_pan and cand.pan and query_pan != cand.pan) or (
            query_gst and cand.gst and query_gst != cand.gst
        ):
            return 0.10, {"conflict": "Conflicting PAN or GST"}

        # 2. Hard Exact Match
        if (query_pan and cand.pan and query_pan == cand.pan) or (
            query_gst and cand.gst and query_gst == cand.gst
        ):
            return 1.0, {"match": "Exact PAN or GST agreement"}

        cand_norm_name = cand.normalized_name or cand.name or ""

        # Guard: mismatched distinguishing numbers in entity names (e.g., Local 882 vs Local 860, Unit 1 vs Unit 2)
        nums_q = set(re.findall(r"\b\d+\b", query_name))
        nums_c = set(re.findall(r"\b\d+\b", cand_norm_name))
        if nums_q and nums_c and nums_q != nums_c:
            return 0.30, {
                "conflict": f"Conflicting numeric identifier in name: {sorted(nums_q)} vs {sorted(nums_c)}",
                "candidate_name": cand.name,
                "candidate_ubid": cand.ubid,
            }

        # 3. Blended Name Similarity
        name_score = matcher_service.predict_similarity(query_name, cand_norm_name)

        # 4. Address & Pincode Confirmation
        cand_norm_addr = cand.normalized_address or cand.address or ""
        cand_pin = extract_pincode(cand.address or "") or extract_pincode(cand_norm_addr)
        pin_conflict = bool(query_pin and cand_pin and query_pin != cand_pin)
        phone_match = bool(query_phone and cand.phone and query_phone == cand.phone)

        if len(query_addr) > 5 and len(cand_norm_addr) > 5:
            addr_score = fuzz.token_sort_ratio(query_addr.lower(), cand_norm_addr.lower()) / 100.0
            composite = (name_score * 0.65) + (addr_score * 0.35)
            # Cross-city / conflicting pincode without corroborated phone -> cap below AUTO_MERGE
            if pin_conflict and not phone_match:
                composite = min(composite, REVIEW_THRESHOLD_MIN - 0.05)
        else:
            addr_score = 0.0
            if phone_match and name_score >= 0.70:
                composite = max(name_score, 0.90)
            else:
                # Never auto-merge homonyms lacking BOTH address confirmation and hard-ID/phone proof
                composite = min(name_score, AUTO_MERGE_THRESHOLD - 0.05)

        breakdown = {
            "name_score": round(name_score, 4),
            "address_score": round(addr_score, 4),
            "pin_conflict": pin_conflict,
            "phone_match": phone_match,
            "composite": round(composite, 4),
            "candidate_name": cand.name,
            "candidate_ubid": cand.ubid,
        }
        return round(min(composite, 1.0), 4), breakdown

    def _record_and_return_match(
        self,
        ubid: str,
        evidence: Dict[str, Any],
        decision_path: str,
        source_dept: str,
        raw_data: Dict[str, Any],
        confidence: float = 1.0,
        actor: str = "SYSTEM",
        source_record_id: Optional[str] = None,
    ) -> ResolutionResult:
        """Inserts record into registry under matched UBID and returns ResolutionResult."""
        rec_id = str(uuid.uuid4())
        resolved_source_id = str(source_record_id) if source_record_id else rec_id
        bkeys = generate_blocking_keys(
            name=raw_data.get("name", "Unknown"),
            address=raw_data.get("address"),
            phone=raw_data.get("phone"),
            pan=raw_data.get("pan"),
            gstin=raw_data.get("gst"),
        )
        rec = BusinessRecord(
            id=rec_id,
            source_record_id=resolved_source_id,
            source_department=source_dept,
            name=raw_data.get("name", "Unknown"),
            normalized_name=normalize_business_name(raw_data.get("name", "")),
            address=raw_data.get("address"),
            normalized_address=normalize_address(raw_data.get("address"))[0] if raw_data.get("address") else None,
            name_key=bkeys["name_key"],
            phonetic_key=bkeys["phonetic_key"],
            country="IN",
            phone=normalize_phone(raw_data.get("phone")),
            pan=normalize_pan(raw_data.get("pan")),
            gst=parse_gstin(raw_data.get("gst"))["gstin"] if raw_data.get("gst") else None,
            ubid=ubid,
            created_at=datetime.utcnow(),
        )
        self.db.add(rec)

        # Update profile departments and record_ids
        profile = self.db.query(UBIDProfile).filter(UBIDProfile.ubid == ubid).first()
        if profile:
            depts = set(profile.source_departments or [])
            depts.add(source_dept)
            profile.source_departments = sorted(list(depts))

            rec_ids = set(profile.record_ids or [])
            rec_ids.add(rec_id)
            profile.record_ids = list(rec_ids)
            profile.updated_at = datetime.utcnow()

        # Audit Log
        audit = AuditLog(
            entity_id=ubid,
            action=f"RESOLUTION_{decision_path}",
            details={
                "decision_path": decision_path,
                "confidence": confidence,
                "evidence": evidence,
                "source_department": source_dept,
            },
            actor=actor,
            created_at=datetime.utcnow(),
        )
        self.db.add(audit)
        self.db.commit()

        return ResolutionResult(
            ubid=ubid,
            status="RESOLVED",
            confidence=confidence,
            decision_path=decision_path,
            match_evidence=evidence,
            audit_id=audit.id,
        )
