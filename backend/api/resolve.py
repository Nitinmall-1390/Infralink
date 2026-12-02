"""
Infralink UBID Resolution API Route.
Endpoints:
- POST /api/resolve: Single-record resolution against master registry
- POST /api/resolve/batch: High-throughput batch resolution endpoint
"""

from typing import Optional, List, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db.connection import get_db
from backend.core.resolution_engine import ResolutionEngine

router = APIRouter(tags=["UBID Resolution"])


class BusinessRecordInput(BaseModel):
    name: str = Field(..., description="Business or trade name", example="Sharma Electronics Pvt Ltd")
    address: Optional[str] = Field(None, description="Registered or business address", example="124 Brigade Road, Bangalore 560001")
    phone: Optional[str] = Field(None, description="10-digit mobile or contact phone", example="9876543210")
    email: Optional[str] = Field(None, description="Business email", example="info@sharmaelect.com")
    gstin: Optional[str] = Field(None, description="15-character GSTIN", example="29AAAAA0000A1Z5")
    pan: Optional[str] = Field(None, description="10-character Income Tax PAN", example="AAAAA0000A")
    cin: Optional[str] = Field(None, description="21-character MCA CIN (if company)", example=None)
    fssai_id: Optional[str] = Field(None, description="14-digit FSSAI food license (if applicable)", example=None)
    license_numbers: Optional[Dict[str, str]] = Field(default_factory=dict, description="Other municipal/state license IDs")
    pincode: Optional[str] = Field(None, description="6-digit Indian Postal PIN Code", example="560001")
    source_department: Optional[str] = Field("API_CLIENT", description="Source department or system ID", example="GST")
    source_record_id: Optional[str] = Field(None, description="External record identifier for idempotency tracking")


class BatchResolutionInput(BaseModel):
    records: List[BusinessRecordInput]


class ResolutionResponse(BaseModel):
    ubid: str
    status: str
    confidence: float
    decision_path: str
    is_provisional: bool
    match_evidence: Dict[str, Any]
    audit_id: Optional[int] = None


@router.post("/api/resolve", response_model=ResolutionResponse)
async def resolve_business_identity(
    payload: BusinessRecordInput,
    db: Session = Depends(get_db),
):
    """
    Core UBID Resolution Endpoint:
    Accepts any business record, invoice counterparty, or compliance filing,
    resolves it against the master registry, and returns a single canonical UBID.
    """
    engine = ResolutionEngine(db)
    try:
        result = engine.resolve_record(
            name=payload.name,
            address=payload.address,
            phone=payload.phone,
            email=payload.email,
            gstin=payload.gstin,
            pan=payload.pan,
            cin=payload.cin,
            fssai_id=payload.fssai_id,
            license_numbers=payload.license_numbers,
            pincode=payload.pincode,
            source_department=payload.source_department or "API_CLIENT",
            source_record_id=payload.source_record_id,
            actor="API_CLIENT",
        )
        return result.to_dict()
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Resolution error: {str(e)}")


@router.post("/api/resolve/batch")
async def resolve_batch(
    payload: BatchResolutionInput,
    db: Session = Depends(get_db),
):
    """
    High-throughput Batch Resolution Endpoint:
    Resolves up to 500 records in a single streaming transaction.
    """
    if len(payload.records) > 500:
        raise HTTPException(status_code=400, detail="Maximum batch size is 500 records per request.")

    engine = ResolutionEngine(db)
    results = []
    for rec in payload.records:
        try:
            res = engine.resolve_record(
                name=rec.name,
                address=rec.address,
                phone=rec.phone,
                email=rec.email,
                gstin=rec.gstin,
                pan=rec.pan,
                cin=rec.cin,
                fssai_id=rec.fssai_id,
                license_numbers=rec.license_numbers,
                pincode=rec.pincode,
                source_department=rec.source_department or "BATCH_CLIENT",
                source_record_id=rec.source_record_id,
                actor="BATCH_CLIENT",
            )
            results.append({"success": True, "data": res.to_dict()})
        except Exception as e:
            results.append({"success": False, "error": str(e), "input_name": rec.name})

    return {
        "total_requested": len(payload.records),
        "total_resolved": sum(1 for r in results if r["success"]),
        "results": results,
    }
