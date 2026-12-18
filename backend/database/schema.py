"""Database schema entrypoints bridging baseline tables and versioned migrations."""
from __future__ import annotations

import sqlite3

DDL_CONVERSATIONS = """
CREATE TABLE IF NOT EXISTS conversations (
    conversation_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    chapter_id TEXT,
    chat_scope TEXT NOT NULL,
    persona_id TEXT NOT NULL,
    title TEXT NOT NULL,
    learning_state TEXT NOT NULL DEFAULT '{}',
    created_at TIMESTAMP NOT NULL,
    updated_at TIMESTAMP NOT NULL
);
"""

DDL_MESSAGES = """
CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    response_format TEXT DEFAULT 'plain_text',
    response_mode TEXT DEFAULT 'textbook_grounded',
    citations TEXT DEFAULT '[]',
    suggested_actions TEXT DEFAULT '[]',
    created_at TIMESTAMP NOT NULL,
    metadata TEXT DEFAULT '{}',
    FOREIGN KEY (conversation_id) REFERENCES conversations(conversation_id) ON DELETE CASCADE
);
"""

DDL_UPLOADED_RESOURCES = """
CREATE TABLE IF NOT EXISTS uploaded_resources (
    resource_id TEXT PRIMARY KEY,
    subject_id TEXT NOT NULL,
    class_number INTEGER NOT NULL DEFAULT 10,
    chapter_id TEXT,
    chapter_number INTEGER NOT NULL DEFAULT 1,
    chapter_name TEXT NOT NULL DEFAULT '',
    source_type TEXT NOT NULL DEFAULT 'pdf',
    original_filename TEXT NOT NULL DEFAULT '',
    stored_path TEXT NOT NULL DEFAULT '',
    file_hash TEXT NOT NULL DEFAULT '',
    file_size_bytes INTEGER NOT NULL DEFAULT 0,
    processing_status TEXT NOT NULL DEFAULT 'uploaded',
    chunk_count INTEGER NOT NULL DEFAULT 0,
    error_message TEXT DEFAULT '',
    created_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    indexed_at TIMESTAMP
);
"""

DDL_INDEXES = """
CREATE INDEX IF NOT EXISTS idx_messages_conversation ON messages(conversation_id, created_at);
CREATE INDEX IF NOT EXISTS idx_conversations_scope ON conversations(subject_id, chapter_id, updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_uploads_scope ON uploaded_resources(subject_id, chapter_id, processing_status);
"""


def init_schema(conn: sqlite3.Connection) -> None:
    """Initialize baseline tables and ensure all pending migrations are applied."""
    conn.execute(DDL_CONVERSATIONS)
    conn.execute(DDL_MESSAGES)
    conn.execute(DDL_UPLOADED_RESOURCES)
    conn.executescript(DDL_INDEXES)
    conn.commit()
    from backend.database.migrations.runner import apply_pending_migrations
    apply_pending_migrations()
