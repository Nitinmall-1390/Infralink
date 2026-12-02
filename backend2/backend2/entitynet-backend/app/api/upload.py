from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from typing import Optional, List
import uuid
import tempfile
import os

from app.models.database import get_db, BusinessRecord
from app.services.matcher import EntityMatcher
from app.services.clusterer import Clusterer
from app.utils.parser_framework import (
    parse_file,
    get_parser,
    list_parsers,
    CSVParser,
    InvoiceParser,
    GSTReturnParser,
    FSSAIParser,
    MCAParser,
)
from app.utils.normalization import normalize_business_name, normalize_address, generate_blocking_keys
from app.services.job_queue import (
    enqueue_job,
    run_ingestion_job,
    QUEUE_INGESTION,
)

router = APIRouter()

# Garbage names to skip
GARBAGE_NAMES = {"industry", "labour", "municipal", "unknown", "—", "-", "test_name", "na", "n/a"}


@router.get("/api/parsers")
async def list_available_parsers():
    """List all available document parsers."""
    return {
        "parsers": list_parsers(),
        "details": {
            "csv": "CSV/TSV business records",
            "invoice": "GST Tax Invoices (OCR text)",
            "gst_return": "GSTR-1/3B JSON returns",
            "fssai": "FSSAI License documents",
            "mca": "MCA Company filings",
        }
    }


@router.post("/api/upload")
async def upload_document(
    file: UploadFile = File(...),
    parser: str = "auto",
    source_department: str = "UPLOAD",
    async_mode: bool = False,
    db: Session = Depends(get_db),
):
    """
    Upload and parse a business document.
    
    Args:
        file: Document file (CSV, PDF, JSON, etc.)
        parser: Parser to use ("auto", "csv", "invoice", "gst_return", "fssai", "mca")
        source_department: Source department code
        async_mode: If True, enqueue as background job for large files
    
    Returns:
        Ingestion summary with matching/clustering results
    """
    # Save uploaded file temporarily
    suffix = os.path.splitext(file.filename)[1] if file.filename else ".tmp"
    with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
        content = await file.read()
        tmp.write(content)
        tmp_path = tmp.name
    
    try:
        if async_mode:
            # Enqueue as background job
            job = enqueue_job(
                run_ingestion_job,
                tmp_path,
                source_department,
                10000,  # batch_size
                None,   # limit
                queue=QUEUE_INGESTION,
                meta={"filename": file.filename, "parser": parser},
            )
            return {
                "job_id": job.id,
                "status": "queued",
                "message": f"Large file ingestion enqueued. Poll /api/jobs/{job.id} for status.",
            }
        
        # Parse document
        if parser == "auto":
            parsed_records = list(parse_file(tmp_path, source_department))
        else:
            p = get_parser(parser)
            if not p:
                raise HTTPException(status_code=400, detail=f"Unknown parser: {parser}")
            p = p.__class__(source_department)
            parsed_records = list(p.parse(tmp_path))
        
        if not parsed_records:
            return {
                "message": "No valid records found in document",
                "records_ingested": 0,
            }
        
        # Persist records
        saved_records = []
        for parsed in parsed_records:
            # Skip garbage
            if not parsed.name or parsed.name.lower().strip() in GARBAGE_NAMES:
                continue
            if len(parsed.name.strip()) < 2:
                continue
            
            # Compute blocking keys
            name_key, phonetic_key = generate_blocking_keys(parsed.normalized_name)
            
            # Extract postal code from metadata if available
            postal_code = parsed.metadata.get("postal_code")
            
            record = BusinessRecord(
                id=str(uuid.uuid4()),
                name=parsed.name,
                normalized_name=parsed.normalized_name,
                name_key=name_key,
                phonetic_key=phonetic_key,
                address=parsed.address or "",
                normalized_address=parsed.normalized_address or "",
                country=parsed.country,
                phone=parsed.phone,
                pan=parsed.pan,
                gst=parsed.gst,
                source_department=parsed.source_department,
                raw_data={
                    **parsed.metadata,
                    "cin": parsed.cin,
                    "fssai": parsed.fssai,
                    "raw_text_snippet": parsed.raw_text[:300] if parsed.raw_text else None,
                },
            )
            db.add(record)
            saved_records.append(record)
        
        db.commit()

        if not saved_records:
            return {
                "message": "No valid records found (all rows skipped as invalid/placeholder)",
                "records_ingested": 0,
            }

        # Auto-match (for small batches, run incremental matching only on uploaded records)
        if len(saved_records) <= 1000:
            saved_ids = {r.id for r in saved_records}
            matcher = EntityMatcher(db)
            match_result = matcher.run_matching(target_record_ids=saved_ids)
            
            # Auto-cluster only the components touched by uploaded records
            clusterer = Clusterer(db)
            profiles = clusterer.assign_ubids_for_records(saved_ids)
            
            return {
                "message": f"Ingested {len(saved_records)} records",
                "records_ingested": len(saved_records),
                "matching": {
                    "auto_merged": match_result.get("autoMerged", 0),
                    "pending_review": match_result.get("pendingReview", 0),
                    "total_pairs_evaluated": match_result.get("total", 0),
                },
                "clustering": {
                    "ubid_profiles_total": len(profiles),
                    "profiles": [
                        {
                            "ubid": p.ubid,
                            "canonical_name": p.canonical_name,
                            "departments": p.source_departments or [],
                            "record_count": len(p.record_ids) if p.record_ids else 0,
                        }
                        for p in profiles
                    ],
                },
                "sample_records": [{"id": r.id, "name": r.name} for r in saved_records[:10]],
            }
        else:
            # For large batches, enqueue matching/clustering
            match_job = enqueue_job(
                run_matching_job,
                None,  # all sources
                0,     # no limit
                10000,
                queue=QUEUE_INGESTION,
                meta={"ingestion_followup": True},
            )
            return {
                "message": f"Ingested {len(saved_records)} records. Matching/clustering enqueued.",
                "records_ingested": len(saved_records),
                "matching_job_id": match_job.id,
            }
    
    finally:
        # Clean up temp file
        try:
            os.unlink(tmp_path)
        except:
            pass


@router.post("/api/upload/csv")
async def upload_csv(
    file: UploadFile = File(...),
    source_department: str = "CSV",
    delimiter: Optional[str] = None,
    async_mode: bool = False,
    db: Session = Depends(get_db),
):
    """Upload CSV/TSV with explicit parser options."""
    # Use the main upload endpoint with csv parser
    return await upload_document(
        file=file,
        parser="csv",
        source_department=source_department,
        async_mode=async_mode,
        db=db,
    )


@router.post("/api/upload/invoice")
async def upload_invoice(
    file: UploadFile = File(...),
    source_department: str = "GST_INVOICE",
    db: Session = Depends(get_db),
):
    """Upload GST Tax Invoice (PDF/Image OCR text)."""
    return await upload_document(
        file=file,
        parser="invoice",
        source_department=source_department,
        db=db,
    )


@router.post("/api/upload/gst-return")
async def upload_gst_return(
    file: UploadFile = File(...),
    source_department: str = "GST_RETURN",
    db: Session = Depends(get_db),
):
    """Upload GSTR-1/3B JSON return."""
    return await upload_document(
        file=file,
        parser="gst_return",
        source_department=source_department,
        db=db,
    )


@router.post("/api/upload/fssai")
async def upload_fssai(
    file: UploadFile = File(...),
    source_department: str = "FSSAI",
    db: Session = Depends(get_db),
):
    """Upload FSSAI License document."""
    return await upload_document(
        file=file,
        parser="fssai",
        source_department=source_department,
        db=db,
    )


@router.post("/api/upload/mca")
async def upload_mca(
    file: UploadFile = File(...),
    source_department: str = "MCA",
    db: Session = Depends(get_db),
):
    """Upload MCA Company filing."""
    return await upload_document(
        file=file,
        parser="mca",
        source_department=source_department,
        db=db,
    )