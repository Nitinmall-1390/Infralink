"""
Infralink Document Ingestion & Resolution API Route.
Accepts raw text or file uploads of Invoices/Filings, automatically parses attributes,
and resolves against the master registry.
"""

from typing import Optional, Dict, Any
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from backend.db.connection import get_db
from backend.core.resolution_engine import ResolutionEngine
from backend.ingestion.parsers import (
    parse_gst_invoice_text,
    parse_fssai_license_text,
    parse_mca_filing_text,
    parse_generic_compliance_text,
)

router = APIRouter(tags=["Document Ingestion"])


class DocumentTextInput(BaseModel):
    text: str = Field(..., description="Raw text of the document or OCR output")
    document_type: Optional[str] = Field("AUTO_DETECT", description="GST_INVOICE, FSSAI, MCA, or AUTO_DETECT")
    source_department: Optional[str] = Field("DOC_PARSER", description="Source department or system ID")


@router.post("/api/documents/parse-and-resolve")
async def parse_and_resolve_document(
    payload: DocumentTextInput,
    db: Session = Depends(get_db),
):
    """
    Parses document text, extracts business identifiers, and resolves to a canonical UBID.
    """
    text = payload.text
    doc_type = payload.document_type.upper() if payload.document_type else "AUTO_DETECT"

    # Auto-detection heuristics
    if doc_type == "AUTO_DETECT":
        if re_match := ("fssai" in text.lower() or "food safety" in text.lower()):
            doc_type = "FSSAI"
        elif "tax invoice" in text.lower() or "gstin" in text.lower():
            doc_type = "GST_INVOICE"
        elif "mca" in text.lower() or "corporate affairs" in text.lower() or "cin:" in text.lower():
            doc_type = "MCA"
        else:
            doc_type = "GENERIC"

    # Run parser
    if doc_type == "GST_INVOICE":
        parsed = parse_gst_invoice_text(text)
        b_info = parsed["supplier"]
    elif doc_type == "FSSAI":
        parsed = parse_fssai_license_text(text)
        b_info = parsed["business"]
    elif doc_type == "MCA":
        parsed = parse_mca_filing_text(text)
        b_info = parsed["business"]
    else:
        parsed = parse_generic_compliance_text(text)
        b_info = parsed["business"]

    # Now Resolve via ResolutionEngine
    engine = ResolutionEngine(db)
    resolution = engine.resolve_record(
        name=b_info.get("name") or "Unknown Business",
        address=b_info.get("address"),
        phone=b_info.get("phone"),
        gstin=b_info.get("gstin"),
        pan=b_info.get("pan"),
        cin=b_info.get("cin"),
        fssai_id=b_info.get("fssai_id"),
        pincode=b_info.get("pincode"),
        source_department=f"DOC_{doc_type}",
        actor="DOCUMENT_INGESTION_SERVICE",
    )

    return {
        "document_type_detected": doc_type,
        "extracted_attributes": parsed,
        "resolution": resolution.to_dict(),
    }
