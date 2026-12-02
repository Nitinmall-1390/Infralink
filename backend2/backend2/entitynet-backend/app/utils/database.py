"""
Infralink Database Abstraction Layer.

Provides dual database support (SQLite for dev, PostgreSQL for production),
connection pooling, read-replica support, and migration utilities.
"""

import os
import sys
from pathlib import Path
from typing import Optional
from contextlib import contextmanager
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool, StaticPool


# ─── Database URL Resolution ────────────────────────────────────────────────

def resolve_database_url() -> str:
    """
    Resolve database URL with priority:
    1. DATABASE_URL env var (production PostgreSQL)
    2. POSTGRES_URL env var (alternative)
    3. SQLite fallback (local development)
    """
    # Explicit PostgreSQL URL
    if os.getenv("DATABASE_URL"):
        url = os.getenv("DATABASE_URL")
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url
    
    if os.getenv("POSTGRES_URL"):
        url = os.getenv("POSTGRES_URL")
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql://", 1)
        return url
    
    # Local SQLite fallback
    _HERE = Path(__file__).resolve().parent.parent.parent  # entitynet-backend/
    return f"sqlite:///{_HERE / 'entitynet.db'}"


def create_db_engine(url: Optional[str] = None, **kwargs) -> "Engine":
    """
    Create SQLAlchemy engine with appropriate configuration for DB type.
    
    Args:
        url: Database URL (defaults to resolved URL)
        **kwargs: Additional engine options
    
    Returns:
        Configured SQLAlchemy engine
    """
    from sqlalchemy import Engine
    
    url = url or resolve_database_url()
    
    if url.startswith("sqlite"):
        # SQLite: use StaticPool for in-memory or single-threaded
        engine = create_engine(
            url,
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            pool_pre_ping=True,
            **kwargs,
        )
        
        # Enable WAL mode for better concurrency
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA synchronous=NORMAL")
            cursor.execute("PRAGMA cache_size=-32768")  # 32MB cache
            cursor.execute("PRAGMA temp_store=MEMORY")
            cursor.close()
        
    else:
        # PostgreSQL: use QueuePool with production settings
        engine = create_engine(
            url,
            poolclass=QueuePool,
            pool_size=kwargs.get("pool_size", 10),
            max_overflow=kwargs.get("max_overflow", 20),
            pool_pre_ping=True,
            pool_recycle=kwargs.get("pool_recycle", 3600),  # 1 hour
            pool_timeout=kwargs.get("pool_timeout", 30),
            **kwargs,
        )
        
        # Set statement timeout for safety
        @event.listens_for(engine, "connect")
        def set_postgres_timeout(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("SET statement_timeout = '30s'")
            cursor.execute("SET lock_timeout = '10s'")
            cursor.execute("SET idle_in_transaction_session_timeout = '60s'")
            cursor.close()
    
    return engine


# ─── Session Factory ────────────────────────────────────────────────────────

def create_session_factory(engine) -> sessionmaker:
    """Create session factory bound to engine."""
    return sessionmaker(
        autocommit=False,
        autoflush=False,
        bind=engine,
        expire_on_commit=False,
    )


# ─── Global Engine & Session (for backward compatibility) ──────────────────

_engine = None
_SessionLocal = None


def get_engine():
    """Get global engine (lazy initialization)."""
    global _engine
    if _engine is None:
        _engine = create_db_engine()
    return _engine


def get_session_factory():
    """Get global session factory (lazy initialization)."""
    global _SessionLocal
    if _SessionLocal is None:
        _SessionLocal = create_session_factory(get_engine())
    return _SessionLocal


def get_db() -> Session:
    """FastAPI dependency for database session (write)."""
    db = get_session_factory()()
    try:
        yield db
    finally:
        db.close()


# ─── Read Replica Support ──────────────────────────────────────────────────

_read_engine = None
_ReadSessionLocal = None


def get_read_engine():
    """Get read replica engine (falls back to primary if not configured)."""
    global _read_engine
    if _read_engine is None:
        read_url = os.getenv("DATABASE_READ_URL") or os.getenv("POSTGRES_READ_URL")
        if read_url:
            _read_engine = create_db_engine(read_url)
        else:
            _read_engine = get_engine()  # Fallback to primary
    return _read_engine


def get_read_session_factory():
    """Get read replica session factory."""
    global _ReadSessionLocal
    if _ReadSessionLocal is None:
        _ReadSessionLocal = create_session_factory(get_read_engine())
    return _ReadSessionLocal


def get_read_db() -> Session:
    """FastAPI dependency for read-only database session."""
    db = get_read_session_factory()()
    try:
        yield db
    finally:
        db.close()


# ─── Connection Testing ────────────────────────────────────────────────────

def test_connection(url: Optional[str] = None) -> bool:
    """Test database connectivity."""
    try:
        engine = create_db_engine(url)
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception as e:
        print(f"Connection test failed: {e}")
        return False


# ─── Health Check ──────────────────────────────────────────────────────────

def health_check() -> dict:
    """Comprehensive database health check."""
    result = {
        "primary": {"connected": False, "latency_ms": None, "error": None},
        "replica": {"connected": False, "latency_ms": None, "error": None},
        "pool": {},
    }
    
    import time
    
    # Test primary
    try:
        engine = get_engine()
        start = time.perf_counter()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        result["primary"]["connected"] = True
        result["primary"]["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
        
        # Pool stats
        if hasattr(engine.pool, "size"):
            result["primary"]["pool"] = {
                "size": engine.pool.size(),
                "checked_in": engine.pool.checkedin(),
                "checked_out": engine.pool.checkedout(),
                "overflow": engine.pool.overflow(),
            }
    except Exception as e:
        result["primary"]["error"] = str(e)
    
    # Test replica
    try:
        read_engine = get_read_engine()
        start = time.perf_counter()
        with read_engine.connect() as conn:
            conn.execute(text("SELECT 1"))
        result["replica"]["connected"] = True
        result["replica"]["latency_ms"] = round((time.perf_counter() - start) * 1000, 2)
        
        if hasattr(read_engine.pool, "size"):
            result["replica"]["pool"] = {
                "size": read_engine.pool.size(),
                "checked_in": read_engine.pool.checkedin(),
                "checked_out": read_engine.pool.checkedout(),
                "overflow": read_engine.pool.overflow(),
            }
    except Exception as e:
        result["replica"]["error"] = str(e)
    
    return result


# ─── Context Managers ──────────────────────────────────────────────────────

@contextmanager
def get_db_session():
    """Context manager for database session (write)."""
    db = get_session_factory()()
    try:
        yield db
        db.commit()
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


@contextmanager
def get_read_db_session():
    """Context manager for read-only database session."""
    db = get_read_session_factory()()
    try:
        yield db
    finally:
        db.close()


# ─── Export ────────────────────────────────────────────────────────────────

__all__ = [
    "resolve_database_url",
    "create_db_engine",
    "create_session_factory",
    "get_engine",
    "get_session_factory",
    "get_db",
    "get_read_engine",
    "get_read_session_factory",
    "get_read_db",
    "test_connection",
    "health_check",
    "get_db_session",
    "get_read_db_session",
]