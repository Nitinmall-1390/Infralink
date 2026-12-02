"""
Infralink Job Queue — Redis + RQ for async workers.

Heavy operations (matching, clustering, retraining, ingestion) run in background workers.
Web requests enqueue jobs and return immediately with job_id for polling.
"""

import os
import json
from typing import Optional, Dict, Any, Callable
from functools import wraps
from datetime import datetime
import redis
from rq import Queue, Worker
from rq.job import Job
from rq.registry import StartedJobRegistry, FinishedJobRegistry, FailedJobRegistry
from redis import Connection as RedisConnection

from app.config import settings

# Redis connection
_redis_client: Optional[redis.Redis] = None
_queues: Dict[str, Queue] = {}


def get_redis_client() -> redis.Redis:
    """Get or create Redis client (singleton)."""
    global _redis_client
    if _redis_client is None:
        _redis_client = redis.from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=5,
            socket_timeout=5,
        )
    return _redis_client


def get_queue(name: str = "default") -> Queue:
    """Get or create RQ queue."""
    global _queues
    if name not in _queues:
        _queues[name] = Queue(name, connection=get_redis_client())
    return _queues[name]


# Queue names for different workloads
QUEUE_DEFAULT = "default"
QUEUE_MATCHING = "matching"
QUEUE_CLUSTERING = "clustering"
QUEUE_INGESTION = "ingestion"
QUEUE_RETRAINING = "retraining"
QUEUE_EXPORT = "export"

ALL_QUEUES = [
    QUEUE_DEFAULT,
    QUEUE_MATCHING,
    QUEUE_CLUSTERING,
    QUEUE_INGESTION,
    QUEUE_RETRAINING,
    QUEUE_EXPORT,
]


def enqueue_job(
    func: Callable,
    *args,
    queue: str = QUEUE_DEFAULT,
    timeout: int = 3600,  # 1 hour default
    job_id: Optional[str] = None,
    meta: Optional[Dict] = None,
    **kwargs,
) -> Job:
    """
    Enqueue a job for async execution.
    
    Args:
        func: Function to execute
        *args: Positional arguments for func
        queue: Queue name
        timeout: Job timeout in seconds
        job_id: Optional custom job ID
        meta: Additional metadata to store with job
        **kwargs: Keyword arguments for func
    
    Returns:
        RQ Job object
    """
    q = get_queue(queue)
    job = q.enqueue(
        func,
        *args,
        job_timeout=timeout,
        job_id=job_id,
        meta=meta or {},
        **kwargs,
    )
    return job


def get_job_status(job_id: str) -> Dict[str, Any]:
    """Get job status and result."""
    try:
        job = Job.fetch(job_id, connection=get_redis_client())
        return {
            "job_id": job.id,
            "status": job.get_status(),
            "result": job.result,
            "meta": job.meta,
            "created_at": job.created_at.isoformat() if job.created_at else None,
            "started_at": job.started_at.isoformat() if job.started_at else None,
            "ended_at": job.ended_at.isoformat() if job.ended_at else None,
            "exc_info": job.exc_info,
        }
    except Exception as e:
        return {
            "job_id": job_id,
            "status": "not_found",
            "error": str(e),
        }


def cancel_job(job_id: str) -> bool:
    """Cancel a queued or running job."""
    try:
        job = Job.fetch(job_id, connection=get_redis_client())
        if job.get_status() in ("queued", "started", "deferred"):
            job.cancel()
            return True
        return False
    except Exception:
        return False


def get_queue_stats(queue_name: str = QUEUE_DEFAULT) -> Dict[str, Any]:
    """Get queue statistics."""
    try:
        q = get_queue(queue_name)
        started_registry = StartedJobRegistry(queue=q)
        finished_registry = FinishedJobRegistry(queue=q)
        failed_registry = FailedJobRegistry(queue=q)
        
        return {
            "queue": queue_name,
            "queued": len(q),
            "started": len(started_registry),
            "finished": len(finished_registry),
            "failed": len(failed_registry),
            "workers": Worker.count(connection=get_redis_client()),
        }
    except Exception as e:
        return {
            "queue": queue_name,
            "error": f"Redis connection failed: {str(e)}",
            "queued": 0,
            "started": 0,
            "finished": 0,
            "failed": 0,
            "workers": 0,
        }


def get_all_queue_stats() -> Dict[str, Dict]:
    """Get stats for all queues."""
    return {q: get_queue_stats(q) for q in ALL_QUEUES}


# ─── Decorator for easy job enqueueing ────────────────────────────────────────

def async_job(
    queue: str = QUEUE_DEFAULT,
    timeout: int = 3600,
):
    """
    Decorator to make a function enqueueable as async job.
    
    Usage:
        @async_job(queue="matching", timeout=7200)
        def run_matching(source: str, limit: int):
            # heavy work
            return result
        
        # Call returns Job object immediately
        job = run_matching("S1", 10000)
    """
    def decorator(func: Callable):
        @wraps(func)
        def wrapper(*args, **kwargs) -> Job:
            return enqueue_job(func, *args, queue=queue, timeout=timeout, **kwargs)
        # Attach original function for direct calling
        wrapper.sync = func
        wrapper.enqueue = lambda *a, **k: enqueue_job(func, *a, queue=queue, timeout=timeout, **k)
        return wrapper
    return decorator


# ─── Job Functions (to be called by workers) ──────────────────────────────────

def run_matching_job(source: str = None, limit: int = 0, batch_size: int = 10000) -> Dict[str, Any]:
    """Run entity matching as background job."""
    from app.models.database import SessionLocal
    from app.services.matcher import EntityMatcher
    
    db = SessionLocal()
    try:
        matcher = EntityMatcher(db)
        result = matcher.run_matching(source=source, limit=limit)
        return {"success": True, "result": result}
    except Exception as e:
        logger.error(f"Matching job failed: {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()


def run_clustering_job() -> Dict[str, Any]:
    """Run UBID clustering as background job."""
    from app.models.database import SessionLocal
    from app.services.clusterer import Clusterer
    
    db = SessionLocal()
    try:
        clusterer = Clusterer(db)
        profiles = clusterer.assign_ubids()
        return {
            "success": True,
            "profiles_created": len(profiles),
            "ubids": [p.ubid for p in profiles],
        }
    except Exception as e:
        logger.error(f"Clustering job failed: {e}")
        return {"success": False, "error": str(e)}
    finally:
        db.close()


def run_ingestion_job(file_path: str, source: str = "S1", batch_size: int = 10000, limit: int = None) -> Dict[str, Any]:
    """Run data ingestion as background job."""
    from app.scripts.ingest import ingest_file
    
    try:
        result = ingest_file(file_path, source, batch_size, limit)
        return {"success": True, "result": result}
    except Exception as e:
        logger.error(f"Ingestion job failed: {e}")
        return {"success": False, "error": str(e)}


def run_retraining_job() -> Dict[str, Any]:
    """Run ML model retraining as background job."""
    # Placeholder - implement when ML feedback loop is ready
    return {"success": True, "message": "Retraining not yet implemented"}


def run_export_job(export_type: str, filters: Dict = None) -> Dict[str, Any]:
    """Run data export as background job."""
    # Placeholder - implement when export API is ready
    return {"success": True, "message": f"Export {export_type} not yet implemented"}


import logging
logger = logging.getLogger(__name__)

# ─── Worker Startup ──────────────────────────────────────────────────────────

def start_worker(queues: list = None, burst: bool = False):
    """Start an RQ worker for the given queues."""
    if queues is None:
        queues = ALL_QUEUES
    
    with redis.from_url(settings.redis_url) as conn:
        worker = Worker([get_queue(q) for q in queues], connection=conn)
        worker.work(burst=burst)


if __name__ == "__main__":
    # Allow running as: python -m app.services.job_queue
    import sys
    queues = sys.argv[1:] if len(sys.argv) > 1 else ALL_QUEUES
    start_worker(queues)