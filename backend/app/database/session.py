"""SQLAlchemy 2.0 session factory and SQLite connection hardening."""

from __future__ import annotations

import shutil
from collections.abc import Generator
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event, text
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from backend.app.config import BACKUPS_DIR, DB_DIR, get_settings


class Base(DeclarativeBase):
    """Declarative base for all 16 SQLite tables."""


def _build_engine(db_url: str | None = None):
    settings = get_settings()
    url = db_url or settings.database_url
    connect_args: dict[str, Any] = {}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        connect_args["timeout"] = 30.0

    eng = create_engine(url, connect_args=connect_args, future=True, pool_pre_ping=True)

    if url.startswith("sqlite"):

        @event.listens_for(eng, "connect")
        def _set_sqlite_pragmas(dbapi_connection: Any, _connection_record: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA synchronous=NORMAL;")
            cursor.execute("PRAGMA temp_store=MEMORY;")
            cursor.close()

    return eng


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)


def get_db() -> Generator[Session, None, None]:
    """Yield a transactional SQLAlchemy Session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create tables if missing and verify SQLite health."""
    from backend.app.database import models  # noqa: F401

    DB_DIR.mkdir(parents=True, exist_ok=True)
    Base.metadata.create_all(bind=engine)
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def backup_sqlite_database(label: str = "manual") -> Path:
    """Create a consistent timestamped SQLite backup in data/backups."""
    settings = get_settings()
    url = settings.database_url
    if not url.startswith("sqlite:///"):
        raise RuntimeError("Backup only supports file-based SQLite databases.")
    raw_path = url.replace("sqlite:///", "", 1)
    src = Path(raw_path).resolve()
    if not src.exists():
        raise FileNotFoundError(f"Database file not found: {src}")

    BACKUPS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    safe_label = "".join(c for c in label if c.isalnum() or c in ("-", "_")) or "backup"
    dest = BACKUPS_DIR / f"m4di_gold_{safe_label}_{stamp}.db"
    # Ensure WAL checkpoint before file copy
    with engine.begin() as conn:
        conn.execute(text("PRAGMA wal_checkpoint(TRUNCATE);"))
    shutil.copy2(src, dest)
    return dest
