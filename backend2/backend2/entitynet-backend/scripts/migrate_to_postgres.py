"""
Infralink PostgreSQL Migration & Database Abstraction Layer.

Provides:
1. Dual database support (SQLite for dev, PostgreSQL for production)
2. Connection pooling configuration
3. Migration script from SQLite to PostgreSQL
4. Read-replica support for scaling reads
"""

import os
import sys
from pathlib import Path
from typing import Optional
from contextlib import contextmanager
from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import sessionmaker, Session
from sqlalchemy.pool import QueuePool, StaticPool

from app.models.entities import Base
from app.config import settings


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

# These are initialized lazily on first use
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
    """FastAPI dependency for database session."""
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


# ─── Migration Script ──────────────────────────────────────────────────────

def migrate_sqlite_to_postgres(
    sqlite_path: str,
    postgres_url: str,
    batch_size: int = 1000,
    tables: Optional[list] = None,
) -> dict:
    """
    Migrate data from SQLite to PostgreSQL.
    
    Args:
        sqlite_path: Path to SQLite database file
        postgres_url: PostgreSQL connection URL
        batch_size: Rows per batch insert
        tables: Specific tables to migrate (None = all)
    
    Returns:
        Migration statistics
    """
    from sqlalchemy import inspect, MetaData
    
    print(f"Starting migration: {sqlite_path} → {postgres_url}")
    
    # Source (SQLite)
    src_engine = create_engine(f"sqlite:///{sqlite_path}", connect_args={"check_same_thread": False})
    src_session = sessionmaker(bind=src_engine)()
    
    # Destination (PostgreSQL)
    if postgres_url.startswith("postgres://"):
        postgres_url = postgres_url.replace("postgres://", "postgresql://", 1)
    dst_engine = create_db_engine(postgres_url)
    dst_session = sessionmaker(bind=dst_engine)()
    
    # Create tables in PostgreSQL
    Base.metadata.create_all(bind=dst_engine)
    
    # Get tables to migrate
    inspector = inspect(src_engine)
    all_tables = inspector.get_table_names()
    tables_to_migrate = tables or all_tables
    
    stats = {"tables": {}, "total_rows": 0, "errors": []}
    
    for table_name in tables_to_migrate:
        if table_name not in all_tables:
            print(f"Table {table_name} not found in source, skipping")
            continue
        
        print(f"Migrating {table_name}...")
        
        # Get column info
        columns = [c["name"] for c in inspector.get_columns(table_name)]
        
        # Count rows
        count_result = src_session.execute(text(f"SELECT COUNT(*) FROM {table_name}"))
        total_rows = count_result.scalar()
        
        if total_rows == 0:
            print(f"  {table_name}: 0 rows, skipping")
            stats["tables"][table_name] = {"rows": 0, "batches": 0}
            continue
        
        # Migrate in batches
        offset = 0
        migrated = 0
        batch_count = 0
        
        while offset < total_rows:
            # Fetch batch from SQLite
            query = text(f"SELECT * FROM {table_name} LIMIT :limit OFFSET :offset")
            rows = src_session.execute(query, {"limit": batch_size, "offset": offset}).fetchall()
            
            if not rows:
                break
            
            # Convert to dicts
            row_dicts = [dict(zip(columns, row)) for row in rows]
            
            # Insert into PostgreSQL (using ON CONFLICT DO NOTHING for idempotency)
            # Build insert statement
            placeholders = ", ".join([f":{col}" for col in columns])
            cols_str = ", ".join(columns)
            
            # Check for primary key to build conflict clause
            pk_constraint = inspector.get_pk_constraint(table_name)
            pk_cols = pk_constraint.get("constrained_columns", [])
            
            if pk_cols:
                pk_str = ", ".join(pk_cols)
                insert_sql = f"""
                    INSERT INTO {table_name} ({cols_str})
                    VALUES ({placeholders})
                    ON CONFLICT ({pk_str}) DO NOTHING
                """
            else:
                insert_sql = f"INSERT INTO {table_name} ({cols_str}) VALUES ({placeholders})"
            
            try:
                dst_session.execute(text(insert_sql), row_dicts)
                dst_session.commit()
                migrated += len(rows)
                batch_count += 1
                
                if batch_count % 10 == 0:
                    print(f"  {table_name}: {migrated}/{total_rows} rows ({batch_count} batches)")
            
            except Exception as e:
                dst_session.rollback()
                error_msg = f"Error migrating {table_name} batch {batch_count}: {e}"
                print(f"  ERROR: {error_msg}")
                stats["errors"].append(error_msg)
                # Try row-by-row fallback
                for row_dict in row_dicts:
                    try:
                        dst_session.execute(text(insert_sql), row_dict)
                        dst_session.commit()
                        migrated += 1
                    except Exception as e2:
                        dst_session.rollback()
                        stats["errors"].append(f"Row error: {e2}")
            
            offset += batch_size
        
        stats["tables"][table_name] = {"rows": migrated, "batches": batch_count}
        stats["total_rows"] += migrated
        print(f"  {table_name}: COMPLETE - {migrated} rows migrated")
    
    src_session.close()
    dst_session.close()
    
    print(f"\nMigration complete!")
    print(f"Total rows migrated: {stats['total_rows']}")
    print(f"Errors: {len(stats['errors'])}")
    
    return stats


def verify_migration(sqlite_path: str, postgres_url: str) -> dict:
    """Verify row counts match between SQLite and PostgreSQL."""
    src_engine = create_engine(f"sqlite:///{sqlite_path}", connect_args={"check_same_thread": False})
    src_session = sessionmaker(bind=src_engine)()
    
    if postgres_url.startswith("postgres://"):
        postgres_url = postgres_url.replace("postgres://", "postgresql://", 1)
    dst_engine = create_db_engine(postgres_url)
    dst_session = sessionmaker(bind=dst_engine)()
    
    inspector = inspect(src_engine)
    all_tables = inspector.get_table_names()
    
    results = {}
    for table_name in all_tables:
        src_count = src_session.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
        dst_count = dst_session.execute(text(f"SELECT COUNT(*) FROM {table_name}")).scalar()
        match = src_count == dst_count
        results[table_name] = {
            "sqlite": src_count,
            "postgresql": dst_count,
            "match": match,
        }
        status = "✓" if match else "✗ MISMATCH"
        print(f"  {table_name}: SQLite={src_count}, PostgreSQL={dst_count} {status}")
    
    src_session.close()
    dst_session.close()
    
    return results


if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="SQLite to PostgreSQL migration")
    parser.add_argument("--sqlite", required=True, help="Path to SQLite database")
    parser.add_argument("--postgres", required=True, help="PostgreSQL connection URL")
    parser.add_argument("--verify-only", action="store_true", help="Only verify counts")
    parser.add_argument("--tables", nargs="*", help="Specific tables to migrate")
    parser.add_argument("--batch-size", type=int, default=1000, help="Batch size")
    
    args = parser.parse_args()
    
    if args.verify_only:
        verify_migration(args.sqlite, args.postgres)
    else:
        migrate_sqlite_to_postgres(
            args.sqlite,
            args.postgres,
            batch_size=args.batch_size,
            tables=args.tables,
        )
        verify_migration(args.sqlite, args.postgres)