"""Migration 003: Standard IV syllabus tables, 10-slide lessons, video watch tracking, slide-derived quizzes, and analytics columns."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone

from backend.config import settings

VERSION = 3
NAME = "003_standard4_syllabus"


def _add_column_if_missing(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    cols = {r[1] for r in conn.execute(f"PRAGMA table_info({table})").fetchall()}
    if column not in cols:
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def upgrade(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc).isoformat()

    # 1. Update ONLY the synthetic prototype demo student profile to Standard IV without touching real accounts
    if settings.is_demo_mode:
        conn.execute(
            """
            UPDATE users
            SET display_name = 'Demo Student (Std IV)',
                standard = 4,
                updated_at = ?
            WHERE user_id = 'usr_demo_student' AND username = 'student'
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO classrooms (classroom_id, school_id, name, board_id, standard, section, created_at)
            VALUES ('cls_demo_std4', 'school_default', '[Demo] Class 4 English Medium', 'maharashtra_ssc', 4, 'A', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO classroom_enrollments (enrollment_id, classroom_id, student_id, roll_number, enrolled_at)
            VALUES ('enr_demo_std4', 'cls_demo_std4', 'usr_demo_student', '01', ?)
            """,
            (now,),
        )
        conn.execute(
            """
            INSERT OR IGNORE INTO faculty_assignments (assignment_id, classroom_id, faculty_id, subject_id, assigned_at)
            VALUES ('asg_demo_std4', 'cls_demo_std4', 'usr_demo_faculty', NULL, ?)
            """,
            (now,),
        )

    # 2. Additive columns for chapter-attributed whole-book chat analytics
    _add_column_if_missing(conn, "conversations", "launch_chapter_id", "TEXT")
    _add_column_if_missing(conn, "messages", "originating_chapter_id", "TEXT")
    _add_column_if_missing(conn, "messages", "subject_id", "TEXT")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_messages_originating ON messages(originating_chapter_id, role, status)")

    # 3. Ten-slide versioned chapter decks
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_decks (
            deck_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            standard INTEGER NOT NULL DEFAULT 4,
            version INTEGER NOT NULL DEFAULT 1,
            status TEXT NOT NULL DEFAULT 'published' CHECK(status IN ('draft','published','archived')),
            title TEXT NOT NULL,
            language TEXT NOT NULL DEFAULT 'en',
            source_url TEXT DEFAULT '',
            edition TEXT DEFAULT '',
            source_pages_json TEXT NOT NULL DEFAULT '[]',
            slides_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(subject_id, chapter_id, version)
        )
        """
    )

    # 4. Per-slide visibility & active-time tracking (server-owned progress)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_slide_progress (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            deck_version INTEGER NOT NULL,
            slide_id TEXT NOT NULL,
            slide_number INTEGER NOT NULL,
            active_seconds INTEGER NOT NULL DEFAULT 0,
            view_count INTEGER NOT NULL DEFAULT 1,
            first_viewed_at TEXT NOT NULL,
            last_viewed_at TEXT NOT NULL,
            UNIQUE(student_id, chapter_id, deck_version, slide_id)
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_slide_progress_student_chap ON chapter_slide_progress(student_id, chapter_id, deck_version)"
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_slide_events (
            event_key TEXT PRIMARY KEY,
            created_at TEXT NOT NULL
        )
        """
    )

    # 5. Per-student per-chapter canonical state (version-pinned, 0..90 -> 100 on quiz submit)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_learning_state (
            state_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            pinned_deck_version INTEGER NOT NULL DEFAULT 1,
            last_slide_number INTEGER NOT NULL DEFAULT 1,
            last_slide_id TEXT DEFAULT 'slide_01',
            completion_pct REAL NOT NULL DEFAULT 0.0,
            quiz_unlocked INTEGER NOT NULL DEFAULT 0,
            completed INTEGER NOT NULL DEFAULT 0,
            completed_at TEXT,
            last_score REAL,
            best_score REAL,
            attempt_count INTEGER NOT NULL DEFAULT 0,
            last_activity_at TEXT NOT NULL,
            UNIQUE(student_id, chapter_id)
        )
        """
    )

    # 6. Reviewed YouTube videos per chapter & child-safe watch tracking
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_videos (
            video_record_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            youtube_video_id TEXT DEFAULT '',
            title TEXT DEFAULT '',
            channel_title TEXT DEFAULT '',
            language TEXT DEFAULT 'en',
            duration_seconds INTEGER,
            embeddable INTEGER NOT NULL DEFAULT 0,
            available_in_in INTEGER NOT NULL DEFAULT 0,
            made_for_kids TEXT NOT NULL DEFAULT 'unknown' CHECK(made_for_kids IN ('true','false','unknown')),
            tracking_allowed INTEGER NOT NULL DEFAULT 0,
            review_status TEXT NOT NULL DEFAULT 'needs_review' CHECK(review_status IN ('approved','blocked','needs_review','broken')),
            raw_view_count INTEGER,
            raw_like_count INTEGER,
            raw_comment_count INTEGER,
            educator_notes TEXT DEFAULT '',
            fallback_video_id TEXT DEFAULT '',
            reviewed_by TEXT,
            reviewed_at TEXT,
            updated_at TEXT NOT NULL,
            UNIQUE(subject_id, chapter_id)
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_video_watch (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            video_id TEXT NOT NULL,
            watched_seconds INTEGER NOT NULL DEFAULT 0,
            replay_seconds INTEGER NOT NULL DEFAULT 0,
            last_position_seconds REAL NOT NULL DEFAULT 0.0,
            updated_at TEXT NOT NULL,
            UNIQUE(student_id, chapter_id, video_id)
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_video_events (
            event_key TEXT PRIMARY KEY,
            student_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            video_id TEXT NOT NULL,
            delta_seconds INTEGER NOT NULL,
            created_at TEXT NOT NULL
        )
        """
    )

    # 7. Slide-derived 10-MCQ quizzes & attempts (server-enforced chat lock while active)
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_quizzes (
            quiz_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            deck_version INTEGER NOT NULL,
            questions_json TEXT NOT NULL,
            created_at TEXT NOT NULL,
            UNIQUE(subject_id, chapter_id, deck_version)
        )
        """
    )

    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS chapter_quiz_attempts (
            attempt_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            deck_version INTEGER NOT NULL,
            quiz_id TEXT NOT NULL,
            questions_snapshot_json TEXT NOT NULL,
            answers_json TEXT NOT NULL DEFAULT '{}',
            status TEXT NOT NULL DEFAULT 'in_progress' CHECK(status IN ('in_progress','submitted')),
            score REAL,
            max_score REAL NOT NULL DEFAULT 10.0,
            submit_idempotency_key TEXT,
            started_at TEXT NOT NULL,
            submitted_at TEXT
        )
        """
    )
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_chapter_quiz_attempts_active ON chapter_quiz_attempts(student_id, status)"
    )


def downgrade(conn: sqlite3.Connection) -> None:
    conn.execute("DROP TABLE IF EXISTS chapter_quiz_attempts")
    conn.execute("DROP TABLE IF EXISTS chapter_quizzes")
    conn.execute("DROP TABLE IF EXISTS chapter_video_events")
    conn.execute("DROP TABLE IF EXISTS chapter_video_watch")
    conn.execute("DROP TABLE IF EXISTS chapter_videos")
    conn.execute("DROP TABLE IF EXISTS chapter_learning_state")
    conn.execute("DROP TABLE IF EXISTS chapter_slide_events")
    conn.execute("DROP TABLE IF EXISTS chapter_slide_progress")
    conn.execute("DROP TABLE IF EXISTS chapter_decks")
    if settings.is_demo_mode:
        conn.execute(
            "UPDATE users SET display_name = 'Demo Student (Std X)', standard = 10 WHERE user_id = 'usr_demo_student'"
        )
