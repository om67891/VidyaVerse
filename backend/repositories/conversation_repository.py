"""SQLite repository for ownership-scoped conversations, messages, blocks, and citations."""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timezone
from typing import Any, Optional

from backend.database.connection import get_db_connection
from backend.database.migrations import apply_pending_migrations


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_json_field(raw: Any, default: Any) -> Any:
    if raw is None or raw == "":
        return default
    if isinstance(raw, (dict, list)):
        return raw
    try:
        return json.loads(raw)
    except Exception:
        return default


def _normalize_conv_row(row: Any) -> dict[str, Any]:
    d = dict(row)
    d["learning_state"] = _parse_json_field(d.get("learning_state"), {})
    d["active_entities"] = _parse_json_field(d.get("active_entities_json"), [])
    return d


def _normalize_msg_row(row: Any, blocks: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    d = dict(row)
    d["citations"] = _parse_json_field(d.get("citations"), [])
    d["suggested_actions"] = _parse_json_field(d.get("suggested_actions"), [])
    d["metadata"] = _parse_json_field(d.get("metadata"), {})
    if blocks is not None:
        d["blocks"] = blocks
    return d


class ConversationRepository:
    def __init__(self) -> None:
        self._schema_ready = False

    def _ensure_schema(self) -> None:
        if not self._schema_ready:
            apply_pending_migrations()
            self._schema_ready = True

    def create_conversation(
        self,
        subject_id: str,
        chat_scope: str,
        persona_id: str,
        chapter_id: Optional[str] = None,
        title: Optional[str] = None,
        initial_state: Optional[dict[str, Any]] = None,
        user_id: str = "usr_student1",
        school_id: str = "school_default",
        classroom_id: Optional[str] = None,
        board_id: str = "maharashtra_ssc",
        standard: Optional[int] = None,
        mode: str = "chat",
        language: str = "en",
        launch_chapter_id: Optional[str] = None,
    ) -> dict[str, Any]:
        self._ensure_schema()
        conv_id = f"conv_{uuid.uuid4().hex[:12]}"
        now = _utcnow()
        clean_chapter = chapter_id if chat_scope == "chapter" and chapter_id else None
        effective_title = (title or f"{subject_id.title()} Study Session").strip()[:120]
        state_json = json.dumps(initial_state or {}, ensure_ascii=False)

        with get_db_connection() as conn:
            conn.execute(
                """
                INSERT INTO conversations (
                    conversation_id, user_id, school_id, classroom_id, board_id, standard,
                    subject_id, chapter_id, chat_scope, persona_id, mode, language,
                    title, learning_state, launch_chapter_id, scope_locked, is_deleted, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, ?, ?)
                """,
                (
                    conv_id,
                    user_id,
                    school_id,
                    classroom_id,
                    board_id,
                    standard,
                    subject_id,
                    clean_chapter,
                    chat_scope,
                    persona_id,
                    mode,
                    language,
                    effective_title,
                    state_json,
                    launch_chapter_id,
                    now,
                    now,
                ),
            )
            conn.commit()
            row = conn.execute("SELECT * FROM conversations WHERE conversation_id = ?", (conv_id,)).fetchone()
            return _normalize_conv_row(row)

    def get_conversation(
        self,
        conversation_id: str,
        user_id: Optional[str] = None,
        include_deleted: bool = False,
    ) -> Optional[dict[str, Any]]:
        self._ensure_schema()
        with get_db_connection() as conn:
            sql = "SELECT * FROM conversations WHERE conversation_id = ?"
            params: list[Any] = [conversation_id]
            if not include_deleted:
                sql += " AND COALESCE(is_deleted, 0) = 0"
            if user_id is not None:
                sql += " AND user_id = ?"
                params.append(user_id)
            row = conn.execute(sql, tuple(params)).fetchone()
            return _normalize_conv_row(row) if row else None

    def list_conversations(
        self,
        subject_id: Optional[str] = None,
        chat_scope: Optional[str] = None,
        chapter_id: Optional[str] = None,
        limit: int = 50,
        user_id: Optional[str] = None,
        mode: Optional[str] = None,
        search_query: Optional[str] = None,
    ) -> list[dict[str, Any]]:
        self._ensure_schema()
        with get_db_connection() as conn:
            clauses = ["COALESCE(c.is_deleted, 0) = 0"]
            params: list[Any] = []
            if user_id is not None:
                clauses.append("c.user_id = ?")
                params.append(user_id)
            if subject_id:
                clauses.append("c.subject_id = ?")
                params.append(subject_id)
            if chat_scope:
                clauses.append("c.chat_scope = ?")
                params.append(chat_scope)
            if chapter_id:
                clauses.append("c.chapter_id = ?")
                params.append(chapter_id)
            if mode:
                clauses.append("c.mode = ?")
                params.append(mode)
            if search_query and search_query.strip():
                q = f"%{search_query.strip()}%"
                clauses.append(
                    "(c.title LIKE ? OR EXISTS (SELECT 1 FROM messages m WHERE m.conversation_id = c.conversation_id AND m.content LIKE ? AND COALESCE(m.is_deleted,0)=0))"
                )
                params.extend([q, q])

            where_sql = " AND ".join(clauses)
            params.append(limit)
            rows = conn.execute(
                f"""
                SELECT c.*, (
                    SELECT COUNT(*) FROM messages m
                    WHERE m.conversation_id = c.conversation_id AND COALESCE(m.is_deleted, 0) = 0
                ) AS message_count
                FROM conversations c
                WHERE {where_sql}
                ORDER BY c.updated_at DESC
                LIMIT ?
                """,
                tuple(params),
            ).fetchall()
            return [_normalize_conv_row(r) for r in rows]

    def add_message(
        self,
        conversation_id: str,
        role: str,
        content: str,
        response_format: str = "plain_text",
        response_mode: str = "textbook_grounded",
        citations: Optional[list[dict[str, Any]]] = None,
        suggested_actions: Optional[list[dict[str, Any]]] = None,
        metadata: Optional[dict[str, Any]] = None,
        client_message_id: Optional[str] = None,
        speaker_persona_id: Optional[str] = None,
        mode: str = "chat",
        status: str = "completed",
        error_code: Optional[str] = None,
        model_provider: Optional[str] = None,
        model_id: Optional[str] = None,
        latency_ms: Optional[int] = None,
        tokens_in: Optional[int] = None,
        tokens_out: Optional[int] = None,
        blocks: Optional[list[dict[str, Any]]] = None,
        originating_chapter_id: Optional[str] = None,
        subject_id: Optional[str] = None,
    ) -> dict[str, Any]:
        self._ensure_schema()
        now = _utcnow()
        cits = citations or []
        acts = suggested_actions or []
        meta = metadata or {}

        with get_db_connection() as conn:
            if client_message_id:
                existing = conn.execute(
                    "SELECT * FROM messages WHERE conversation_id = ? AND client_message_id = ?",
                    (conversation_id, client_message_id),
                ).fetchone()
                if existing:
                    return _normalize_msg_row(existing)

            msg_id = f"msg_{uuid.uuid4().hex[:12]}"
            conn.execute(
                """
                INSERT INTO messages (
                    message_id, conversation_id, role, content, response_format, response_mode,
                    citations, suggested_actions, created_at, metadata,
                    client_message_id, speaker_persona_id, mode, status, error_code,
                    model_provider, model_id, latency_ms, tokens_in, tokens_out,
                    originating_chapter_id, subject_id, is_deleted
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0)
                """,
                (
                    msg_id,
                    conversation_id,
                    role,
                    content,
                    response_format,
                    response_mode,
                    json.dumps(cits, ensure_ascii=False),
                    json.dumps(acts, ensure_ascii=False),
                    now,
                    json.dumps(meta, ensure_ascii=False),
                    client_message_id,
                    speaker_persona_id,
                    mode,
                    status,
                    error_code,
                    model_provider,
                    model_id,
                    latency_ms,
                    tokens_in,
                    tokens_out,
                    originating_chapter_id,
                    subject_id,
                ),
            )

            if acts:
                for act in acts:
                    act["originating_message_id"] = msg_id
                conn.execute("UPDATE messages SET suggested_actions=? WHERE message_id=?", (json.dumps(acts,ensure_ascii=False),msg_id))
            for idx, blk in enumerate(blocks or []):
                blk_id = blk.get("block_id") or f"blk_{uuid.uuid4().hex[:10]}"
                conn.execute(
                    """
                    INSERT INTO response_blocks (block_id, message_id, block_order, block_type, title, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (
                        blk_id,
                        msg_id,
                        idx,
                        blk.get("type", "text"),
                        blk.get("title"),
                        json.dumps(blk.get("payload", {}), ensure_ascii=False),
                    ),
                )

            for cit in cits:
                conn.execute(
                    """
                    INSERT INTO message_citations (
                        message_id, evidence_id, chunk_id, source_id, title, chapter_id,
                        physical_page, printed_page, score, snippet
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        msg_id,
                        str(cit.get("evidence_id") or cit.get("chunk_id") or uuid.uuid4().hex[:10]),
                        cit.get("chunk_id"),
                        cit.get("source_id"),
                        str(cit.get("title") or cit.get("chapter_title") or "Textbook Reference"),
                        cit.get("chapter_id"),
                        cit.get("physical_page") or cit.get("page_number"),
                        str(cit["printed_page"]) if cit.get("printed_page") is not None else None,
                        float(cit.get("score") or 0.0),
                        str(cit.get("snippet") or cit.get("excerpt") or "")[:500],
                    ),
                )

            conn.execute("UPDATE conversations SET updated_at = ? WHERE conversation_id = ?", (now, conversation_id))
            conn.commit()
            row = conn.execute("SELECT * FROM messages WHERE message_id = ?", (msg_id,)).fetchone()
            return _normalize_msg_row(row, blocks=blocks)

    def get_messages(self, conversation_id: str, limit: int = 100) -> list[dict[str, Any]]:
        self._ensure_schema()
        with get_db_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM messages
                WHERE conversation_id = ? AND COALESCE(is_deleted, 0) = 0
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()
            out: list[dict[str, Any]] = []
            for r in reversed(rows):
                blk_rows = conn.execute(
                    "SELECT block_id, block_type AS type, title, payload_json FROM response_blocks WHERE message_id = ? ORDER BY block_order ASC",
                    (r["message_id"],),
                ).fetchall()
                blocks = [
                    {
                        "block_id": b["block_id"],
                        "type": b["type"],
                        "title": b["title"],
                        "payload": _parse_json_field(b["payload_json"], {}),
                    }
                    for b in blk_rows
                ]
                out.append(_normalize_msg_row(r, blocks=blocks))
            return out

    def get_recent_messages(self, conversation_id: str, limit: int = 6) -> list[dict[str, Any]]:
        """Fetch the NEWEST N messages deterministically (DESC) and reverse to chronological order."""
        self._ensure_schema()
        with get_db_connection() as conn:
            rows = conn.execute(
                """
                SELECT * FROM messages
                WHERE conversation_id = ? AND COALESCE(is_deleted, 0) = 0 AND status != 'failed'
                ORDER BY created_at DESC, rowid DESC
                LIMIT ?
                """,
                (conversation_id, limit),
            ).fetchall()
            return [_normalize_msg_row(r) for r in reversed(rows)]

    def update_learning_state(self, conversation_id: str, learning_state: dict[str, Any]) -> bool:
        self._ensure_schema()
        now = _utcnow()
        with get_db_connection() as conn:
            cur = conn.execute(
                "UPDATE conversations SET learning_state = ?, updated_at = ? WHERE conversation_id = ?",
                (json.dumps(learning_state, ensure_ascii=False), now, conversation_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def update_summary_and_entities(
        self,
        conversation_id: str,
        summary_text: str,
        active_entities: list[str],
    ) -> bool:
        self._ensure_schema()
        now = _utcnow()
        with get_db_connection() as conn:
            cur = conn.execute(
                "UPDATE conversations SET summary_text = ?, active_entities_json = ?, updated_at = ? WHERE conversation_id = ?",
                (summary_text[:2000], json.dumps(active_entities[:20], ensure_ascii=False), now, conversation_id),
            )
            conn.commit()
            return cur.rowcount > 0

    def update_title(self, conversation_id: str, title: str, user_id: Optional[str] = None) -> bool:
        self._ensure_schema()
        now = _utcnow()
        clean = title.strip()[:120]
        if not clean:
            return False
        with get_db_connection() as conn:
            if user_id:
                cur = conn.execute(
                    "UPDATE conversations SET title = ?, updated_at = ? WHERE conversation_id = ? AND user_id = ? AND COALESCE(is_deleted,0)=0",
                    (clean, now, conversation_id, user_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE conversations SET title = ?, updated_at = ? WHERE conversation_id = ? AND COALESCE(is_deleted,0)=0",
                    (clean, now, conversation_id),
                )
            conn.commit()
            return cur.rowcount > 0

    def delete_conversation(self, conversation_id: str, user_id: Optional[str] = None) -> bool:
        self._ensure_schema()
        with get_db_connection() as conn:
            if user_id:
                cur = conn.execute(
                    "UPDATE conversations SET is_deleted = 1, updated_at = ? WHERE conversation_id = ? AND user_id = ? AND COALESCE(is_deleted,0)=0",
                    (_utcnow(), conversation_id, user_id),
                )
            else:
                cur = conn.execute(
                    "UPDATE conversations SET is_deleted = 1, updated_at = ? WHERE conversation_id = ? AND COALESCE(is_deleted,0)=0",
                    (_utcnow(), conversation_id),
                )
            conn.commit()
            return cur.rowcount > 0


_repo_instance: Optional[ConversationRepository] = None


def get_conversation_repository() -> ConversationRepository:
    global _repo_instance
    if _repo_instance is None:
        _repo_instance = ConversationRepository()
    return _repo_instance
