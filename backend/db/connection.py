"""
Infralink Dual-Engine Database Manager (PostgreSQL & SQLite).
Handles connection pooling, WAL configuration, and session lifecycle.
"""

import os
from pathlib import Path
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from backend.db.models import Base

# Discover existing SQLite DB if not overridden by env
_REPO_ROOT = Path(__file__).resolve().parent.parent.parent
_EXISTING_DB = _REPO_ROOT / "backend2" / "backend2" / "entitynet-backend" / "entitynet.db"
_DEFAULT_DB = _EXISTING_DB if _EXISTING_DB.exists() else (_REPO_ROOT / "entitynet.db")

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{_DEFAULT_DB}")

# PostgreSQL URL normalization (e.g. Render/Heroku postgres:// -> postgresql://)
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

if DATABASE_URL.startswith("sqlite"):
    engine = create_engine(
        DATABASE_URL,
        connect_args={"check_same_thread": False, "timeout": 120},
        pool_pre_ping=True,
    )

    # Apply SQLite performance tuning on connect
    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA synchronous=NORMAL")
        cursor.execute("PRAGMA cache_size=-64000")  # 64MB cache
        cursor.execute("PRAGMA busy_timeout=60000")  # 60s timeout
        cursor.close()

else:
    # Production PostgreSQL connection
    engine = create_engine(
        DATABASE_URL,
        pool_size=int(os.getenv("DB_POOL_SIZE", "20")),
        max_overflow=int(os.getenv("DB_MAX_OVERFLOW", "30")),
        pool_pre_ping=True,
        pool_recycle=1800,
    )

SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def get_db():
    """FastAPI dependency for database session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    """Ensure all required tables and indexes exist."""
    Base.metadata.create_all(bind=engine)
    # Check and add parent_ubid to ubid_profiles if missing
    try:
        with engine.begin() as conn:
            if engine.dialect.name == "sqlite":
                cols = [r[1] for r in conn.exec_driver_sql("PRAGMA table_info(ubid_profiles)").fetchall()]
                if cols and "parent_ubid" not in cols:
                    conn.exec_driver_sql("ALTER TABLE ubid_profiles ADD COLUMN parent_ubid TEXT")
    except Exception:
        pass
