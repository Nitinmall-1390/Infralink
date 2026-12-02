"""
Infralink Review Queue API Routes.
Enables human-in-the-loop review of PENDING_REVIEW pairs:
- Side-by-side record comparison
- Matched-fields highlighting
- APPROVE (promotes to AUTO_MERGE, merges UBIDs, writes audit trail)
- REJECT (marks REJECTED, isolates records, captures labeled training sample)
- DEFER (defers decision for specialist review)
"""

from datetime import datetime
from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db.connection import get_db
from backend.db.models import (
    MatchLink,
    BusinessRecord,
    UBIDProfile,
    AuditLog,
)
from backend.core.clustering import NationalClusterer

router = APIRouter(tags=["Review Queue"])


class ReviewDecisionRequest(BaseModel):
    link_id: str = Field(..., description="Unique ID of the MatchLink")
    decision: str = Field(..., description="APPROVE, REJECT, or DEFER", example="APPROVE")
    reviewer: Optional[str] = Field("OPERATOR_1", description="Identifier of the human reviewer")
    notes: Optional[str] = Field(None, description="Optional explanation or reason")


@router.get("/api/review/pending")
async def get_pending_review_queue(
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
    db: Session = Depends(get_db),
):
    """
    Returns pending candidate pairs for human verification:
    Ordered by highest similarity score first with side-by-side record comparison.
    """
    query = (
        db.query(MatchLink)
        .filter(MatchLink.decision == "PENDING_REVIEW")
        .order_by(MatchLink.similarity_score.desc())
    )
    total_pending = query.count()
    links = query.offset(offset).limit(limit).all()

    record_ids = set()
    for l in links:
        record_ids.add(l.record_1_id)
        record_ids.add(l.record_2_id)

    records = {
        r.id: r
        for r in db.query(BusinessRecord)
        .filter(BusinessRecord.id.in_(record_ids))
        .all()
    } if record_ids else {}

    items = []
    for l in links:
        r1 = records.get(l.record_1_id)
        r2 = records.get(l.record_2_id)
        if not r1 or not r2:
            continue

        items.append({
            "id": l.id,
            "similarity_score": round(l.similarity_score, 4),
            "decision_reason": l.decision_reason,
            "matched_fields": l.matched_fields,
            "created_at": l.created_at.isoformat() if l.created_at else None,
            "record1": {
                "id": r1.id,
                "name": r1.name,
                "address": r1.address,
                "phone": r1.phone,
                "pan": r1.pan,
                "gst": r1.gst,
                "source_department": r1.source_department,
                "ubid": r1.ubid,
            },
            "record2": {
                "id": r2.id,
                "name": r2.name,
                "address": r2.address,
                "phone": r2.phone,
                "pan": r2.pan,
                "gst": r2.gst,
                "source_department": r2.source_department,
                "ubid": r2.ubid,
            },
        })

    return {
        "total_pending": total_pending,
        "offset": offset,
        "limit": limit,
        "items": items,
    }


@router.post("/api/review")
async def submit_human_decision(
    payload: ReviewDecisionRequest,
    db: Session = Depends(get_db),
):
    """
    Submits human verdict for a candidate pair:
    - APPROVE: Promotes to AUTO_MERGE -> Triggers incremental national clustering -> Merges UBIDs
    - REJECT: Marks REJECTED -> Records kept separate -> Feeds into active learning dataset
    - DEFER: Leaves in queue for specialist inspection
    """
    link = db.query(MatchLink).filter(MatchLink.id == payload.link_id).first()
    if not link:
        raise HTTPException(status_code=404, detail="MatchLink not found.")

    r1 = db.query(BusinessRecord).get(link.record_1_id)
    r2 = db.query(BusinessRecord).get(link.record_2_id)
    if not r1 or not r2:
        raise HTTPException(status_code=404, detail="Associated records not found.")

    decision_norm = payload.decision.strip().upper()

    if decision_norm == "APPROVE":
        link.decision = "AUTO_MERGE"
        db.commit()

        # Incremental cluster update
        clusterer = NationalClusterer(db)
        clusterer.assign_ubids()

        db.refresh(r1)
        db.refresh(r2)
        merged_ubid = r1.ubid or r2.ubid

        # Audit Log
        audit = AuditLog(
            entity_id=merged_ubid or "MERGE_OPERATION",
            action="HUMAN_REVIEW_APPROVED",
            details={
                "record_1_id": r1.id,
                "record_2_id": r2.id,
                "name_1": r1.name,
                "name_2": r2.name,
                "merged_ubid": merged_ubid,
                "score": link.similarity_score,
                "reviewer": payload.reviewer,
                "notes": payload.notes,
            },
            actor=payload.reviewer or "HUMAN_OPERATOR",
            created_at=datetime.utcnow(),
        )
        db.add(audit)
        db.commit()

        return {
            "success": True,
            "decision": "APPROVED",
            "message": f"Successfully approved merge between '{r1.name}' and '{r2.name}'.",
            "merged_ubid": merged_ubid,
        }

    elif decision_norm == "REJECT":
        link.decision = "REJECTED"
        db.commit()

        # Audit Log
        audit = AuditLog(
            entity_id=r1.ubid or r2.ubid or "REJECT_OPERATION",
            action="HUMAN_REVIEW_REJECTED",
            details={
                "record_1_id": r1.id,
                "record_2_id": r2.id,
                "name_1": r1.name,
                "name_2": r2.name,
                "score": link.similarity_score,
                "reviewer": payload.reviewer,
                "notes": payload.notes,
            },
            actor=payload.reviewer or "HUMAN_OPERATOR",
            created_at=datetime.utcnow(),
        )
        db.add(audit)
        db.commit()

        return {
            "success": True,
            "decision": "REJECTED",
            "message": f"Rejected merge between '{r1.name}' and '{r2.name}'. Entities kept distinct.",
        }

    elif decision_norm == "DEFER":
        link.decision = "DEFERRED"
        db.commit()
        return {
            "success": True,
            "decision": "DEFERRED",
            "message": f"Deferred pair '{r1.name}' vs '{r2.name}' for secondary review.",
        }

    else:
        raise HTTPException(status_code=400, detail=f"Invalid decision: '{payload.decision}'. Use APPROVE, REJECT, or DEFER.")
