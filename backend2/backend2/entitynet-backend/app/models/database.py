import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.models.entities import (
    Base,
    BusinessRecord,
    UBIDProfile,
    EntityProfile,
    MatchLink,
    Event,
    AuditLog,
    Notification,
)

# Import the new database abstraction
from app.utils.database import (
    resolve_database_url,
    create_db_engine,
    create_session_factory,
    get_read_engine,
    get_read_session_factory,
)

# Canonical DB path: always lives next to this file, regardless of CWD
_HERE = Path(__file__).resolve().parent.parent.parent  # entitynet-backend/
_DEFAULT_SQLITE = f"sqlite:///{_HERE / 'entitynet.db'}"

# Read from environment, fallback to canonical SQLite for local development
DATABASE_URL = resolve_database_url()

# Create engine with appropriate configuration
engine = create_db_engine(DATABASE_URL)

# Session factory
SessionLocal = create_session_factory(engine)


def get_db():
    """FastAPI dependency for database session (write)."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_read_db():
    """FastAPI dependency for database session (read-only, uses replica if available)."""
    from app.utils.database import get_read_session_factory
    ReadSessionLocal = get_read_session_factory()
    db = ReadSessionLocal()
    try:
        yield db
    finally:
        db.close()


# Ensure all tables are created
Base.metadata.create_all(bind=engine)


# Export for backward compatibility
__all__ = [
    "engine",
    "SessionLocal",
    "get_db",
    "get_read_db",
    "Base",
    "BusinessRecord",
    "UBIDProfile",
    "EntityProfile",
    "MatchLink",
    "Event",
    "AuditLog",
    "Notification",
    "DATABASE_URL",
]