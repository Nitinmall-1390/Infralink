from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from pydantic import BaseModel, Field
from typing import Optional, List, Dict, Any

from app.models.database import get_db
from app.services.matcher import EntityMatcher
from app.services.resolution_engine import ResolutionEngine, ResolutionDecision
from app.services.job_queue import (
    enqueue_job,
    get_job_status,
    cancel_job,
    get_queue_stats,
    get_all_queue_stats,
    run_matching_job,
    run_clustering_job,
    run_ingestion_job,
    QUEUE_MATCHING,
    QUEUE_CLUSTERING,
    QUEUE_INGESTION,
)

router = APIRouter()


# ─── Pydantic Models ──────────────────────────────────────────────────────────

class ResolveRequest(BaseModel):
    """Request to resolve a business record to UBID."""
    name: str = Field(..., min_length=1, max_length=500)
    address: Optional[str] = None
    pan: Optional[str] = Field(None, pattern=r"^[A-Z]{5}[0-9]{4}[A-Z]$")
    gst: Optional[str] = Field(None, pattern=r"^[0-9]{2}[A-Z]{5}[0-9]{4}[A-Z][1-9A-Z]Z[0-9A-Z]$")
    cin: Optional[str] = Field(None, pattern=r"^[LUu][0-9]{5}[A-Za-z]{2}[0-9]{4}[A-Za-z]{3}[0-9]{6}$")
    phone: Optional[str] = None
    source_department: str = "API"
    source_record_id: Optional[str] = None


class ResolveResponse(BaseModel):
    """Response from resolution engine."""
    decision: str
    ubid: Optional[str] = None
    matched_record_id: Optional[str] = None
    similarity_score: float = 0.0
    matched_fields: Dict[str, Any] = {}
    candidates_evaluated: int = 0
    processing_time_ms: float = 0.0
    details: str = ""


class JobEnqueueResponse(BaseModel):
    """Response when enqueueing an async job."""
    job_id: str
    status: str
    queue: str
    message: str


class JobStatusResponse(BaseModel):
    """Job status response."""
    job_id: str
    status: str
    result: Optional[Dict] = None
    meta: Dict = {}
    created_at: Optional[str] = None
    started_at: Optional[str] = None
    ended_at: Optional[str] = None
    exc_info: Optional[str] = None


# ─── Sync Resolution Endpoint (Fast path: <200ms) ─────────────────────────────

@router.post("/api/resolve", response_model=ResolveResponse)
async def resolve_record(
    request: ResolveRequest,
    db: Session = Depends(get_db),
):
    """
    Resolve a business record to a UBID (sync, fast path).
    
    Pipeline: Exact Key Lookup → Blocking + ML Scoring → Decision
    
    Returns UBID immediately for exact matches or high-confidence ML matches.
    For low-confidence matches, returns PENDING_REVIEW with UBID for human review.
    """
    engine = ResolutionEngine(db)
    result = engine.resolve(
        name=request.name,
        address=request.address,
        pan=request.pan,
        gst=request.gst,
        cin=request.cin,
        phone=request.phone,
        source_department=request.source_department,
        source_record_id=request.source_record_id,
    )
    return result.to_dict()


# ─── Async Matching Endpoints ─────────────────────────────────────────────────

@router.post("/api/match/async", response_model=JobEnqueueResponse)
async def run_matching_async(
    source: Optional[str] = None,
    limit: int = 0,
    batch_size: int = 10000,
):
    """
    Enqueue entity matching as background job.
    
    Returns job_id immediately. Poll /api/jobs/{job_id} for status.
    """
    job = enqueue_job(
        run_matching_job,
        source,
        limit,
        batch_size,
        queue=QUEUE_MATCHING,
        timeout=7200,  # 2 hours
        meta={"type": "matching", "source": source, "limit": limit},
    )
    return JobEnqueueResponse(
        job_id=job.id,
        status=job.get_status(),
        queue=QUEUE_MATCHING,
        message=f"Matching job enqueued. Poll /api/jobs/{job.id} for status.",
    )


@router.post("/api/match/sync")
async def run_matching_sync(db: Session = Depends(get_db)):
    """Run matching synchronously (for small datasets only)."""
    matcher = EntityMatcher(db)
    result = matcher.run_matching()
    return {"message": "Matching complete", "data": result}


# ─── Async Clustering Endpoints ───────────────────────────────────────────────

@router.post("/api/cluster/async", response_model=JobEnqueueResponse)
async def run_clustering_async():
    """Enqueue UBID clustering as background job."""
    job = enqueue_job(
        run_clustering_job,
        queue=QUEUE_CLUSTERING,
        timeout=14400,  # 4 hours
        meta={"type": "clustering"},
    )
    return JobEnqueueResponse(
        job_id=job.id,
        status=job.get_status(),
        queue=QUEUE_CLUSTERING,
        message=f"Clustering job enqueued. Poll /api/jobs/{job.id} for status.",
    )


@router.post("/api/cluster/sync")
async def run_clustering_sync(db: Session = Depends(get_db)):
    """Run clustering synchronously (for small datasets only)."""
    from app.services.clusterer import Clusterer
    clusterer = Clusterer(db)
    profiles = clusterer.assign_ubids()
    return {
        "message": "Clustering complete",
        "profiles_created": len(profiles),
        "ubids": [p.ubid for p in profiles],
    }


# ─── Async Ingestion Endpoints ────────────────────────────────────────────────

@router.post("/api/ingest/async", response_model=JobEnqueueResponse)
async def run_ingestion_async(
    file_path: str,
    source: str = "S1",
    batch_size: int = 10000,
    limit: Optional[int] = None,
):
    """Enqueue data ingestion as background job."""
    job = enqueue_job(
        run_ingestion_job,
        file_path,
        source,
        batch_size,
        limit,
        queue=QUEUE_INGESTION,
        timeout=28800,  # 8 hours
        meta={"type": "ingestion", "file": file_path, "source": source},
    )
    return JobEnqueueResponse(
        job_id=job.id,
        status=job.get_status(),
        queue=QUEUE_INGESTION,
        message=f"Ingestion job enqueued. Poll /api/jobs/{job.id} for status.",
    )


# ─── Job Management Endpoints ─────────────────────────────────────────────────

@router.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def get_job(job_id: str):
    """Get job status and result."""
    status = get_job_status(job_id)
    if status.get("status") == "not_found":
        raise HTTPException(status_code=404, detail="Job not found")
    return status


@router.delete("/api/jobs/{job_id}")
async def cancel_job_endpoint(job_id: str):
    """Cancel a queued or running job."""
    success = cancel_job(job_id)
    if not success:
        raise HTTPException(status_code=400, detail="Job cannot be cancelled (not found or already finished)")
    return {"message": "Job cancelled", "job_id": job_id}


@router.get("/api/queues/stats")
async def get_queues_stats():
    """Get statistics for all job queues."""
    return get_all_queue_stats()


@router.get("/api/queues/{queue_name}/stats")
async def get_queue_stats_endpoint(queue_name: str):
    """Get statistics for a specific queue."""
    if queue_name not in ALL_QUEUES:
        raise HTTPException(status_code=404, detail=f"Queue not found. Valid queues: {ALL_QUEUES}")
    return get_queue_stats(queue_name)


# ─── Legacy Match Endpoint (backward compatibility) ───────────────────────────

@router.post("/api/match")
async def run_matching_legacy(db: Session = Depends(get_db)):
    """Legacy endpoint - runs sync matching. Use /api/match/async for large datasets."""
    matcher = EntityMatcher(db)
    result = matcher.run_matching()
    return {"message": "Matching complete", "data": result}