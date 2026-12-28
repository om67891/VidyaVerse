"""Migration runner tracking applied database migrations."""
from __future__ import annotations

import logging
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

from backend.database.connection import init_connection, get_db_path
from . import m001_product_foundation, m002_prototype_demo_seed, m003_standard4_syllabus, m004_user_gender, m005_reader

logger = logging.getLogger(__name__)

MIGRATIONS = [m001_product_foundation, m002_prototype_demo_seed, m003_standard4_syllabus, m004_user_gender, m005_reader]


def ensure_migrations_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            version INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            applied_at TEXT NOT NULL
        )
        """
    )


def get_applied_migrations(db_path: Path | None = None) -> list[dict]:
    conn = init_connection(db_path or get_db_path())
    try:
        ensure_migrations_table(conn)
        rows = conn.execute("SELECT version, name, applied_at FROM schema_migrations ORDER BY version ASC").fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def apply_pending_migrations(db_path: Path | None = None) -> list[str]:
    conn = init_connection(db_path or get_db_path())
    applied_names: list[str] = []
    try:
        ensure_migrations_table(conn)
        existing = {r[0] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
        for mod in MIGRATIONS:
            if mod.VERSION in existing:
                continue
            logger.info("Applying database migration %s ...", mod.NAME)
            mod.upgrade(conn)
            conn.execute(
                "INSERT INTO schema_migrations (version, name, applied_at) VALUES (?, ?, ?)",
                (mod.VERSION, mod.NAME, datetime.now(timezone.utc).isoformat()),
            )
            conn.commit()
            applied_names.append(mod.NAME)
            logger.info("Applied database migration %s", mod.NAME)
        return applied_names
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def rollback_migration(target_version: int = 0, db_path: Path | None = None) -> list[str]:
    conn = init_connection(db_path or get_db_path())
    rolled_back: list[str] = []
    try:
        ensure_migrations_table(conn)
        existing = {r[0] for r in conn.execute("SELECT version FROM schema_migrations").fetchall()}
        for mod in reversed(MIGRATIONS):
            if mod.VERSION in existing and mod.VERSION > target_version:
                logger.info("Rolling back migration %s ...", mod.NAME)
                mod.downgrade(conn)
                conn.execute("DELETE FROM schema_migrations WHERE version = ?", (mod.VERSION,))
                conn.commit()
                rolled_back.append(mod.NAME)
        return rolled_back
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
