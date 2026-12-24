"""Migration 004: Add optional gender column ('male' | 'female') to users for chat user avatars."""
from __future__ import annotations

import sqlite3

VERSION = 4
NAME = "004_user_gender"


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def upgrade(conn: sqlite3.Connection) -> None:
    _add_column_if_missing(conn, "users", "gender", "TEXT")
    conn.execute(
        "UPDATE users SET gender = 'male' WHERE user_id = 'usr_student1' AND (gender IS NULL OR gender = '')"
    )
    conn.execute(
        "UPDATE users SET gender = 'female' WHERE user_id = 'usr_student2' AND (gender IS NULL OR gender = '')"
    )


def downgrade(conn: sqlite3.Connection) -> None:
    cols = {r[1] for r in conn.execute("PRAGMA table_info(users)").fetchall()}
    if "gender" in cols:
        try:
            conn.execute("ALTER TABLE users DROP COLUMN gender")
        except sqlite3.OperationalError:
            pass

