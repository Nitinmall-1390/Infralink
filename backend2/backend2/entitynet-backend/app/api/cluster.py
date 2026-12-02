from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from app.models.database import get_db, MatchLink, UBIDProfile, BusinessRecord
from app.services.clusterer import Clusterer
from app.services.matcher import EntityMatcher
from app.services.job_queue import (
    enqueue_job,
    get_job_status,
    run_clustering_job,
    run_matching_job,
    QUEUE_CLUSTERING,
    QUEUE_MATCHING,
)

router = APIRouter()


@router.post("/api/cluster")
async def run_clustering(db: Session = Depends(get_db)):
    """Run clustering synchronously (for small datasets only)."""
    clusterer = Clusterer(db)
    profiles = clusterer.assign_ubids()

    profile_data = [{
        "ubid": p.ubid,
        "canonical_name": p.canonical_name,
        "record_count": len(p.record_ids or [])
    } for p in profiles]

    return {
        "message": f"Clustering complete. {len(profiles)} UBID profiles resolved.",
        "data": profile_data
    }


@router.post("/api/cluster/async")
async def run_clustering_async():
    """Enqueue UBID clustering as background job."""
    job = enqueue_job(
        run_clustering_job,
        queue=QUEUE_CLUSTERING,
        timeout=14400,  # 4 hours
        meta={"type": "clustering"},
    )
    return {
        "job_id": job.id,
        "status": job.get_status(),
        "queue": QUEUE_CLUSTERING,
        "message": f"Clustering job enqueued. Poll /api/jobs/{job.id} for status.",
    }


@router.post("/api/cluster/re-run")
async def re_run_full_pipeline(db: Session = Depends(get_db)):
    """
    Full re-clustering pipeline:
    1. Delete ALL old MatchLinks (stale decisions from old thresholds)
    2. Clear UBID assignments on all records
    3. Delete all old UBID profiles
    4. Re-run matching with improved normalizer + new thresholds
    5. Re-run clustering → produces deduplicated UBID profiles
    """
    # Step 1: Delete stale match links
    db.query(MatchLink).delete()

    # Step 2: Reset UBID on all records
    db.query(BusinessRecord).update({"ubid": None})

    # Step 3: Delete all UBID profiles
    db.query(UBIDProfile).delete()

    db.commit()

    # Step 4: Re-match with new improved scorer
    matcher = EntityMatcher(db)
    match_results = matcher.run_matching()

    # Step 5: Re-cluster → deduplicated profiles
    clusterer = Clusterer(db)
    profiles = clusterer.assign_ubids()

    profile_data = [{
        "ubid": p.ubid,
        "canonical_name": p.canonical_name,
        "departments": p.source_departments,
        "record_count": len(p.record_ids or [])
    } for p in profiles]

    return {
        "message": f"Re-clustering complete. {len(profiles)} deduplicated UBID profiles created.",
        "matching": match_results,
        "profiles": profile_data
    }


@router.post("/api/cluster/re-run/async")
async def re_run_full_pipeline_async():
    """
    Enqueue full re-clustering pipeline as background job.
    This runs matching then clustering sequentially.
    """
    from app.services.job_queue import get_queue
    from rq import Queue
    
    q = get_queue(QUEUE_MATCHING)
    
    # Enqueue matching first, then clustering as dependent job
    match_job = q.enqueue(
        run_matching_job,
        job_timeout=7200,
        meta={"type": "matching", "pipeline": "full_recluster"},
    )
    
    # Enqueue clustering with dependency on matching job
    cluster_job = q.enqueue(
        run_clustering_job,
        job_timeout=14400,
        meta={"type": "clustering", "pipeline": "full_recluster"},
        depends_on=match_job,
    )
    
    return {
        "matching_job_id": match_job.id,
        "clustering_job_id": cluster_job.id,
        "message": "Full re-clustering pipeline enqueued. Matching runs first, then clustering.",
    }