"""
Database connection and session management for SchemeSaarthi AI.
Supports lightweight SQLite (default: data/schemesarthi.db) and cloud-ready PostgreSQL via DATABASE_URL.
"""

import os
from pathlib import Path
from sqlalchemy import create_engine
from sqlalchemy.orm import declarative_base, sessionmaker, scoped_session

# Default database location
DEFAULT_DB_PATH = Path("data/schemesarthi.db")
DATABASE_URL = os.environ.get("DATABASE_URL")

if not DATABASE_URL:
    DEFAULT_DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    # Using SQLite with foreign key enforcement
    DATABASE_URL = f"sqlite:///{DEFAULT_DB_PATH.resolve()}"

# Create engine
# SQLite needs check_same_thread=False for multi-threaded / web / task access
connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(
    DATABASE_URL,
    connect_args=connect_args,
    echo=False,
    future=True,
)

# Enable foreign keys for SQLite
if DATABASE_URL.startswith("sqlite"):
    from sqlalchemy import event

    @event.listens_for(engine, "connect")
    def set_sqlite_pragma(dbapi_connection, connection_record):
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

SessionFactory = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
SessionLocal = scoped_session(SessionFactory)

Base = declarative_base()


def get_db():
    """Context manager or generator for database sessions."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db(target_engine=None):
    """Create all tables in the database."""
    eng = target_engine or engine
    import models  # Ensure models are imported before create_all
    Base.metadata.create_all(bind=eng)
