"""
Infralink UBID Registry Lookup API Routes.
Given ANY identifier (GSTIN, PAN, Phone, Name + Pincode) -> Returns canonical UBID + Unified Entity Profile.
Handles merge redirects via UBIDAlias.
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_

from backend.db.connection import get_db
from backend.db.models import (
    UBIDProfile,
    BusinessRecord,
    UBIDAlias,
    Event,
    AuditLog,
)
from backend.core.normalization import (
    normalize_pan,
    normalize_phone,
    parse_gstin,
    normalize_business_name,
)

router = APIRouter(tags=["UBID Registry Lookup"])


def _resolve_canonical_ubid(db: Session, ubid: str) -> str:
    """Checks alias table to redirect merged UBIDs to the canonical golden profile."""
    alias = db.query(UBIDAlias).filter(UBIDAlias.old_ubid == ubid).first()
    if alias:
        return alias.canonical_ubid
    return ubid


@router.get("/api/lookup")
async def lookup_business(
    gst: Optional[str] = Query(None, description="15-character GSTIN", example="29AAAAA0000A1Z5"),
    pan: Optional[str] = Query(None, description="10-character PAN", example="AAAAA0000A"),
    phone: Optional[str] = Query(None, description="10-digit mobile phone", example="9876543210"),
    name: Optional[str] = Query(None, description="Business name keywords"),
    pincode: Optional[str] = Query(None, description="6-digit postal code", example="560001"),
    db: Session = Depends(get_db),
):
    """
    Registry Lookup:
    Queries by any authoritative business identifier (GSTIN, PAN, Phone, or Name + Pincode).
    Returns unified profile and linked department records.
    """
    if not any([gst, pan, phone, name]):
        raise HTTPException(
            status_code=400,
            detail="At least one query parameter is required: gst, pan, phone, or name",
        )

    # 1. Lookup by GSTIN
    if gst:
        gst_info = parse_gstin(gst)
        clean_gst = gst_info["gstin"] if gst_info["valid"] else gst.strip().upper()

        profile = db.query(UBIDProfile).filter(
            UBIDProfile.anchor_type == "GST",
            UBIDProfile.anchor_value == clean_gst,
        ).first()

        if profile:
            canonical_ubid = _resolve_canonical_ubid(db, profile.ubid)
            return await get_full_ubid_profile(canonical_ubid, db)

        # Fallback to record query
        rec = db.query(BusinessRecord).filter(BusinessRecord.gst == clean_gst).first()
        if rec and rec.ubid:
            canonical_ubid = _resolve_canonical_ubid(db, rec.ubid)
            return await get_full_ubid_profile(canonical_ubid, db)

    # 2. Lookup by PAN
    if pan:
        clean_pan = normalize_pan(pan) or pan.strip().upper()
        profile = db.query(UBIDProfile).filter(
            UBIDProfile.anchor_type == "PAN",
            UBIDProfile.anchor_value == clean_pan,
        ).first()

        if profile:
            canonical_ubid = _resolve_canonical_ubid(db, profile.ubid)
            return await get_full_ubid_profile(canonical_ubid, db)

        rec = db.query(BusinessRecord).filter(BusinessRecord.pan == clean_pan).first()
        if rec and rec.ubid:
            canonical_ubid = _resolve_canonical_ubid(db, rec.ubid)
            return await get_full_ubid_profile(canonical_ubid, db)

    # 3. Lookup by Phone
    if phone:
        clean_phone = normalize_phone(phone)
        if clean_phone:
            rec = db.query(BusinessRecord).filter(BusinessRecord.phone == clean_phone).first()
            if rec and rec.ubid:
                canonical_ubid = _resolve_canonical_ubid(db, rec.ubid)
                return await get_full_ubid_profile(canonical_ubid, db)

    # 4. Search by Name
    if name:
        clean_name = name.strip()
        profiles = db.query(UBIDProfile).filter(
            UBIDProfile.canonical_name.ilike(f"%{clean_name}%")
        ).limit(10).all()

        if profiles:
            return {
                "found": True,
                "multiple_matches": True,
                "count": len(profiles),
                "matches": [
                    {
                        "ubid": p.ubid,
                        "canonical_name": p.canonical_name,
                        "canonical_address": p.canonical_address,
                        "status": p.status,
                        "anchor_type": p.anchor_type,
                        "anchor_value": p.anchor_value,
                        "source_departments": p.source_departments,
                        "record_count": len(p.record_ids) if p.record_ids else 0,
                    }
                    for p in profiles
                ],
            }

    return {
        "found": False,
        "message": "No matching UBID found in the national registry for provided parameters.",
        "queried": {k: v for k, v in {"gst": gst, "pan": pan, "phone": phone, "name": name, "pincode": pincode}.items() if v},
    }


@router.get("/api/ubid/{ubid}")
async def get_full_ubid_profile(ubid: str, db: Session = Depends(get_db)):
    """
    Returns the complete Golden Record profile for a canonical UBID:
    - Canonical identity & anchor details
    - All raw department records linked across departments
    - Full compliance & filing event timeline
    - Compliance audit trail
    """
    canonical_ubid = _resolve_canonical_ubid(db, ubid)
    is_redirected = (canonical_ubid != ubid)

    profile = db.query(UBIDProfile).filter(UBIDProfile.ubid == canonical_ubid).first()
    if not profile:
        raise HTTPException(status_code=404, detail=f"UBID '{ubid}' not found in registry.")

    # All records stamped with this canonical UBID
    records = db.query(BusinessRecord).filter(BusinessRecord.ubid == canonical_ubid).all()

    # Compliance events
    events = (
        db.query(Event)
        .filter(Event.ubid == canonical_ubid)
        .order_by(Event.event_date.desc())
        .all()
    )

    # Audit trail
    audits = (
        db.query(AuditLog)
        .filter(AuditLog.entity_id == canonical_ubid)
        .order_by(AuditLog.created_at.desc())
        .limit(50)
        .all()
    )

    # Department registrations summary
    dept_map = {}
    for r in records:
        d = r.source_department or "Unknown"
        if d not in dept_map:
            dept_map[d] = {"record_count": 0, "names": []}
        dept_map[d]["record_count"] += 1
        if r.name and r.name not in dept_map[d]["names"]:
            dept_map[d]["names"].append(r.name)

    return {
        "found": True,
        "is_redirected": is_redirected,
        "queried_ubid": ubid,
        "profile": {
            "ubid": profile.ubid,
            "canonical_name": profile.canonical_name,
            "canonical_address": profile.canonical_address,
            "status": profile.status,
            "anchor_type": profile.anchor_type,
            "anchor_value": profile.anchor_value,
            "risk_score": profile.risk_score,
            "source_departments": profile.source_departments or list(dept_map.keys()),
            "department_breakdown": dept_map,
            "total_linked_records": len(records),
            "parent_ubid": profile.parent_ubid,
            "created_at": profile.created_at.isoformat() if profile.created_at else None,
            "updated_at": profile.updated_at.isoformat() if profile.updated_at else None,
        },
        "records": [
            {
                "id": r.id,
                "name": r.name,
                "address": r.address,
                "phone": r.phone,
                "pan": r.pan,
                "gst": r.gst,
                "source_department": r.source_department,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in records
        ],
        "events": [
            {
                "id": e.id,
                "department": e.department,
                "event_type": e.event_type,
                "event_date": e.event_date.isoformat() if e.event_date else None,
                "description": e.description,
            }
            for e in events
        ],
        "audit_trail": [
            {
                "action": a.action,
                "actor": a.actor,
                "details": a.details,
                "timestamp": a.created_at.isoformat() if a.created_at else None,
            }
            for a in audits
        ],
    }
