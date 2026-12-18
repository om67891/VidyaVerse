"""Migration 001: Complete product foundation schema across all 8 domains."""
from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from argon2 import PasswordHasher

VERSION = 1
NAME = "001_product_foundation"

_PH = PasswordHasher()


def _column_exists(conn: sqlite3.Connection, table: str, column: str) -> bool:
    rows = conn.execute(f"PRAGMA table_info({table})").fetchall()
    return any(r[1] == column for r in rows)


def _add_col_if_missing(conn: sqlite3.Connection, table: str, column: str, col_def: str) -> None:
    if not _column_exists(conn, table, column):
        conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {col_def}")


def upgrade(conn: sqlite3.Connection) -> None:
    now = datetime.now(timezone.utc).isoformat()

    # ── 1. Identity & Classroom Domain ─────────────────────────────────────
    conn.executescript(
        """
        CREATE TABLE IF NOT EXISTS schools (
            school_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            board_default TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            city TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS users (
            user_id TEXT PRIMARY KEY,
            school_id TEXT NOT NULL REFERENCES schools(school_id) ON DELETE CASCADE,
            username TEXT NOT NULL UNIQUE,
            display_name TEXT NOT NULL,
            role TEXT NOT NULL CHECK(role IN ('student','faculty','admin')),
            password_hash TEXT NOT NULL,
            standard INTEGER,
            board_id TEXT DEFAULT 'maharashtra_ssc',
            preferred_language TEXT NOT NULL DEFAULT 'en',
            is_admin INTEGER NOT NULL DEFAULT 0,
            is_active INTEGER NOT NULL DEFAULT 1,
            created_by TEXT,
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS auth_sessions (
            session_id TEXT PRIMARY KEY,
            token_hash TEXT NOT NULL UNIQUE,
            csrf_token TEXT NOT NULL,
            user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            portal TEXT NOT NULL CHECK(portal IN ('student','faculty')),
            expires_at TEXT NOT NULL,
            revoked INTEGER NOT NULL DEFAULT 0,
            user_agent TEXT DEFAULT '',
            ip_address TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            last_seen_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS classrooms (
            classroom_id TEXT PRIMARY KEY,
            school_id TEXT NOT NULL REFERENCES schools(school_id) ON DELETE CASCADE,
            name TEXT NOT NULL,
            board_id TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            standard INTEGER NOT NULL,
            section TEXT DEFAULT 'A',
            academic_year TEXT DEFAULT '2026-27',
            is_active INTEGER NOT NULL DEFAULT 1,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS classroom_enrollments (
            enrollment_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            roll_number TEXT DEFAULT '',
            enrolled_at TEXT NOT NULL,
            UNIQUE(classroom_id, student_id)
        );

        CREATE TABLE IF NOT EXISTS faculty_assignments (
            assignment_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            faculty_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT DEFAULT NULL,
            assigned_at TEXT NOT NULL,
            UNIQUE(classroom_id, faculty_id, subject_id)
        );

        CREATE TABLE IF NOT EXISTS audit_logs (
            audit_id TEXT PRIMARY KEY,
            user_id TEXT,
            action TEXT NOT NULL,
            resource_type TEXT NOT NULL,
            resource_id TEXT,
            status TEXT NOT NULL,
            detail_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );

        -- ── 2. Curriculum Domain ────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS boards (
            board_id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            short_name TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS curricula (
            curriculum_id TEXT PRIMARY KEY,
            board_id TEXT NOT NULL REFERENCES boards(board_id),
            standard INTEGER NOT NULL,
            medium TEXT NOT NULL DEFAULT 'English',
            academic_year TEXT NOT NULL DEFAULT '2026-27',
            UNIQUE(board_id, standard, medium)
        );

        CREATE TABLE IF NOT EXISTS subjects (
            subject_id TEXT PRIMARY KEY,
            curriculum_id TEXT REFERENCES curricula(curriculum_id),
            board_id TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            standard INTEGER NOT NULL DEFAULT 10,
            display_name TEXT NOT NULL,
            medium TEXT NOT NULL DEFAULT 'English',
            collection_name TEXT NOT NULL,
            default_persona_id TEXT,
            status TEXT NOT NULL DEFAULT 'available',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS textbooks (
            textbook_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            edition TEXT NOT NULL DEFAULT 'Maharashtra State Board',
            language TEXT NOT NULL DEFAULT 'en',
            source_pdf_path TEXT NOT NULL,
            sha256 TEXT DEFAULT '',
            total_pages INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS chapters (
            chapter_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL REFERENCES subjects(subject_id) ON DELETE CASCADE,
            textbook_id TEXT REFERENCES textbooks(textbook_id) ON DELETE SET NULL,
            chapter_number INTEGER NOT NULL,
            title TEXT NOT NULL,
            pdf_path TEXT DEFAULT '',
            start_page INTEGER,
            end_page INTEGER,
            printed_page_start TEXT,
            printed_page_end TEXT,
            metadata_json TEXT NOT NULL DEFAULT '{}'
        );

        CREATE TABLE IF NOT EXISTS topics (
            topic_id TEXT PRIMARY KEY,
            chapter_id TEXT NOT NULL REFERENCES chapters(chapter_id) ON DELETE CASCADE,
            title TEXT NOT NULL,
            objective_code TEXT DEFAULT '',
            summary TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS source_documents (
            source_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            board_id TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            standard INTEGER,
            classroom_id TEXT,
            school_id TEXT DEFAULT 'school_default',
            source_type TEXT NOT NULL CHECK(source_type IN ('textbook','faculty_note','scanned_page','curriculum_pack')),
            title TEXT NOT NULL,
            file_path TEXT NOT NULL,
            sha256 TEXT NOT NULL,
            approval_status TEXT NOT NULL DEFAULT 'approved' CHECK(approval_status IN ('pending','approved','quarantined','revoked')),
            uploaded_by TEXT,
            approved_by TEXT,
            ocr_used INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS textbook_chunks (
            chunk_id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL REFERENCES source_documents(source_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            board_id TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            standard INTEGER,
            language TEXT NOT NULL DEFAULT 'en',
            physical_page INTEGER,
            printed_page TEXT,
            chunk_index INTEGER NOT NULL DEFAULT 0,
            content TEXT NOT NULL,
            clean_text TEXT NOT NULL,
            metadata_json TEXT NOT NULL DEFAULT '{}',
            embedding_version TEXT NOT NULL DEFAULT 'e5-small-cosine-v2'
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS textbook_chunks_fts USING fts5(
            chunk_id UNINDEXED,
            subject_id UNINDEXED,
            chapter_id UNINDEXED,
            clean_text,
            tokenize='unicode61'
        );

        CREATE TABLE IF NOT EXISTS page_maps (
            map_id TEXT PRIMARY KEY,
            source_id TEXT NOT NULL REFERENCES source_documents(source_id) ON DELETE CASCADE,
            physical_page INTEGER NOT NULL,
            printed_page TEXT,
            chapter_id TEXT,
            ocr_confidence REAL,
            UNIQUE(source_id, physical_page)
        );

        CREATE TABLE IF NOT EXISTS syllabus_plans (
            plan_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            faculty_id TEXT NOT NULL REFERENCES users(user_id),
            version INTEGER NOT NULL DEFAULT 1,
            plan_json TEXT NOT NULL DEFAULT '{}',
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS exam_blueprints (
            blueprint_id TEXT PRIMARY KEY,
            board_id TEXT NOT NULL,
            standard INTEGER NOT NULL,
            subject_id TEXT NOT NULL,
            name TEXT NOT NULL,
            blueprint_json TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        -- ── 3. Persona & Entity Graph Domain ────────────────────────────────
        CREATE TABLE IF NOT EXISTS persona_profiles (
            persona_id TEXT PRIMARY KEY,
            subject_id TEXT NOT NULL,
            display_name TEXT NOT NULL,
            persona_type TEXT NOT NULL,
            short_description TEXT NOT NULL,
            avatar_path TEXT NOT NULL,
            approval_status TEXT NOT NULL DEFAULT 'approved' CHECK(approval_status IN ('approved','pending','rejected')),
            version INTEGER NOT NULL DEFAULT 1,
            profile_json TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS persona_aliases (
            alias TEXT NOT NULL,
            canonical_persona_id TEXT NOT NULL REFERENCES persona_profiles(persona_id) ON DELETE CASCADE,
            PRIMARY KEY (alias, canonical_persona_id)
        );

        CREATE TABLE IF NOT EXISTS persona_permissions (
            persona_id TEXT NOT NULL REFERENCES persona_profiles(persona_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            allowed INTEGER NOT NULL DEFAULT 1,
            PRIMARY KEY (persona_id, subject_id, chapter_id)
        );

        CREATE TABLE IF NOT EXISTS persona_facts (
            fact_id TEXT PRIMARY KEY,
            entity_name TEXT NOT NULL,
            relation TEXT NOT NULL,
            target_entity TEXT NOT NULL,
            persona_id TEXT,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            evidence_chunk_id TEXT,
            evidence_excerpt TEXT NOT NULL,
            confidence REAL NOT NULL DEFAULT 1.0
        );

        CREATE TABLE IF NOT EXISTS persona_proposals (
            proposal_id TEXT PRIMARY KEY,
            proposed_by TEXT NOT NULL REFERENCES users(user_id),
            subject_id TEXT NOT NULL,
            candidate_name TEXT NOT NULL,
            evidence_json TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'pending' CHECK(status IN ('pending','approved','rejected')),
            reviewed_by TEXT,
            reviewed_at TEXT,
            created_at TEXT NOT NULL
        );

        -- ── 4. Extended Conversation Tables ─────────────────────────────────
        CREATE TABLE IF NOT EXISTS attachments (
            attachment_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            conversation_id TEXT REFERENCES conversations(conversation_id) ON DELETE SET NULL,
            filename TEXT NOT NULL,
            mime_type TEXT NOT NULL,
            size_bytes INTEGER NOT NULL,
            sha256 TEXT NOT NULL,
            storage_path TEXT NOT NULL,
            ocr_text TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS response_blocks (
            block_id TEXT PRIMARY KEY,
            message_id TEXT NOT NULL REFERENCES messages(message_id) ON DELETE CASCADE,
            block_order INTEGER NOT NULL,
            block_type TEXT NOT NULL,
            title TEXT,
            payload_json TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS message_citations (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id TEXT NOT NULL REFERENCES messages(message_id) ON DELETE CASCADE,
            evidence_id TEXT NOT NULL,
            chunk_id TEXT,
            source_id TEXT,
            title TEXT NOT NULL,
            chapter_id TEXT,
            physical_page INTEGER,
            printed_page TEXT,
            score REAL NOT NULL DEFAULT 0.0,
            snippet TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS action_events (
            event_id TEXT PRIMARY KEY,
            conversation_id TEXT NOT NULL REFERENCES conversations(conversation_id) ON DELETE CASCADE,
            message_id TEXT,
            user_id TEXT NOT NULL REFERENCES users(user_id),
            action_id TEXT NOT NULL,
            action_kind TEXT NOT NULL,
            params_json TEXT NOT NULL DEFAULT '{}',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS legacy_import_records (
            import_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(user_id),
            legacy_key TEXT NOT NULL,
            imported_conversations INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            UNIQUE(user_id, legacy_key)
        );

        -- ── 5. Learning Domain ──────────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS objective_mastery (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            topic_id TEXT,
            mastery_score REAL NOT NULL DEFAULT 0.0,
            attempts_count INTEGER NOT NULL DEFAULT 0,
            correct_count INTEGER NOT NULL DEFAULT 0,
            last_practiced_at TEXT NOT NULL,
            UNIQUE(student_id, subject_id, chapter_id, topic_id)
        );

        CREATE TABLE IF NOT EXISTS practice_attempts (
            attempt_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            topic TEXT NOT NULL,
            question_text TEXT NOT NULL,
            student_answer TEXT NOT NULL,
            is_correct INTEGER NOT NULL DEFAULT 0,
            score REAL NOT NULL DEFAULT 0.0,
            feedback TEXT DEFAULT '',
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS quiz_sessions (
            quiz_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            conversation_id TEXT REFERENCES conversations(conversation_id) ON DELETE SET NULL,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            questions_json TEXT NOT NULL,
            answers_json TEXT NOT NULL DEFAULT '{}',
            score REAL,
            max_score REAL,
            status TEXT NOT NULL DEFAULT 'active' CHECK(status IN ('active','submitted')),
            created_at TEXT NOT NULL,
            submitted_at TEXT
        );

        CREATE TABLE IF NOT EXISTS lesson_progress (
            progress_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            completion_pct REAL NOT NULL DEFAULT 0.0,
            explored_moments_json TEXT NOT NULL DEFAULT '[]',
            completed_objectives_json TEXT NOT NULL DEFAULT '[]',
            last_stage TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(student_id, subject_id, chapter_id)
        );

        CREATE TABLE IF NOT EXISTS flashcard_items (
            card_id TEXT PRIMARY KEY,
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            term TEXT NOT NULL,
            definition TEXT NOT NULL,
            ease_factor REAL NOT NULL DEFAULT 2.5,
            interval_days INTEGER NOT NULL DEFAULT 1,
            next_review_at TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS user_preferences (
            user_id TEXT PRIMARY KEY REFERENCES users(user_id) ON DELETE CASCADE,
            preferred_language TEXT NOT NULL DEFAULT 'en',
            length_preference TEXT NOT NULL DEFAULT 'standard',
            voice_enabled INTEGER NOT NULL DEFAULT 1,
            updated_at TEXT NOT NULL
        );

        -- ── 6. Faculty & Assessment Domain ──────────────────────────────────
        CREATE TABLE IF NOT EXISTS syllabus_schedules (
            schedule_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            subject_id TEXT NOT NULL,
            chapter_id TEXT NOT NULL,
            faculty_id TEXT NOT NULL REFERENCES users(user_id),
            target_date TEXT,
            status TEXT NOT NULL DEFAULT 'planned' CHECK(status IN ('planned','in_progress','completed')),
            notes TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(classroom_id, subject_id, chapter_id)
        );

        CREATE TABLE IF NOT EXISTS question_bank_items (
            question_id TEXT PRIMARY KEY,
            school_id TEXT NOT NULL DEFAULT 'school_default',
            created_by TEXT NOT NULL REFERENCES users(user_id),
            board_id TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            standard INTEGER NOT NULL DEFAULT 10,
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            question_type TEXT NOT NULL CHECK(question_type IN ('mcq','short_answer','long_answer','numeric','diagram_label')),
            difficulty TEXT NOT NULL DEFAULT 'medium' CHECK(difficulty IN ('easy','medium','hard')),
            marks INTEGER NOT NULL DEFAULT 1,
            prompt_text TEXT NOT NULL,
            options_json TEXT NOT NULL DEFAULT '[]',
            answer_key_json TEXT NOT NULL DEFAULT '{}',
            rubric_json TEXT NOT NULL DEFAULT '{}',
            citation_chunk_id TEXT,
            status TEXT NOT NULL DEFAULT 'approved' CHECK(status IN ('draft','approved','archived')),
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS assessments (
            assessment_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            faculty_id TEXT NOT NULL REFERENCES users(user_id),
            title TEXT NOT NULL,
            kind TEXT NOT NULL CHECK(kind IN ('chapter_quiz','unit_test','board_paper','assignment')),
            subject_id TEXT NOT NULL,
            chapter_id TEXT,
            board_id TEXT NOT NULL DEFAULT 'maharashtra_ssc',
            standard INTEGER NOT NULL DEFAULT 10,
            duration_minutes INTEGER NOT NULL DEFAULT 30,
            total_marks INTEGER NOT NULL DEFAULT 20,
            published_version_id TEXT,
            status TEXT NOT NULL DEFAULT 'draft' CHECK(status IN ('draft','published','closed')),
            due_at TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS assessment_versions (
            version_id TEXT PRIMARY KEY,
            assessment_id TEXT NOT NULL REFERENCES assessments(assessment_id) ON DELETE CASCADE,
            version_number INTEGER NOT NULL,
            questions_snapshot_json TEXT NOT NULL,
            published_at TEXT NOT NULL,
            UNIQUE(assessment_id, version_number)
        );

        CREATE TABLE IF NOT EXISTS assessment_questions (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            assessment_id TEXT NOT NULL REFERENCES assessments(assessment_id) ON DELETE CASCADE,
            question_id TEXT NOT NULL REFERENCES question_bank_items(question_id),
            position INTEGER NOT NULL,
            marks_override INTEGER
        );

        CREATE TABLE IF NOT EXISTS assessment_attempts (
            attempt_id TEXT PRIMARY KEY,
            assessment_id TEXT NOT NULL REFERENCES assessments(assessment_id) ON DELETE CASCADE,
            version_id TEXT NOT NULL REFERENCES assessment_versions(version_id),
            student_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            started_at TEXT NOT NULL,
            server_deadline_at TEXT NOT NULL,
            submitted_at TEXT,
            status TEXT NOT NULL DEFAULT 'in_progress' CHECK(status IN ('in_progress','submitted','graded','released','timed_out')),
            auto_score REAL DEFAULT 0.0,
            manual_score REAL DEFAULT 0.0,
            final_score REAL DEFAULT 0.0,
            max_score REAL NOT NULL DEFAULT 0.0,
            released_by TEXT,
            released_at TEXT,
            UNIQUE(assessment_id, version_id, student_id)
        );

        CREATE TABLE IF NOT EXISTS assessment_answers (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            attempt_id TEXT NOT NULL REFERENCES assessment_attempts(attempt_id) ON DELETE CASCADE,
            question_id TEXT NOT NULL,
            answer_json TEXT NOT NULL DEFAULT '{}',
            is_correct INTEGER,
            awarded_marks REAL DEFAULT 0.0,
            max_marks REAL NOT NULL DEFAULT 1.0,
            rubric_feedback TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            UNIQUE(attempt_id, question_id)
        );

        CREATE TABLE IF NOT EXISTS grade_overrides (
            override_id TEXT PRIMARY KEY,
            attempt_id TEXT NOT NULL REFERENCES assessment_attempts(attempt_id) ON DELETE CASCADE,
            question_id TEXT NOT NULL,
            faculty_id TEXT NOT NULL REFERENCES users(user_id),
            old_marks REAL NOT NULL,
            new_marks REAL NOT NULL,
            reason TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS teacher_feedback (
            feedback_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            faculty_id TEXT NOT NULL REFERENCES users(user_id),
            student_id TEXT NOT NULL REFERENCES users(user_id),
            subject_id TEXT,
            message TEXT NOT NULL,
            recommended_action_json TEXT NOT NULL DEFAULT '{}',
            acknowledged INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS announcements (
            announcement_id TEXT PRIMARY KEY,
            classroom_id TEXT NOT NULL REFERENCES classrooms(classroom_id) ON DELETE CASCADE,
            faculty_id TEXT NOT NULL REFERENCES users(user_id),
            title TEXT NOT NULL,
            body TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        -- ── 7. Media & Ops Domain ───────────────────────────────────────────
        CREATE TABLE IF NOT EXISTS media_jobs (
            job_id TEXT PRIMARY KEY,
            user_id TEXT NOT NULL REFERENCES users(user_id) ON DELETE CASCADE,
            conversation_id TEXT REFERENCES conversations(conversation_id) ON DELETE SET NULL,
            job_type TEXT NOT NULL CHECK(job_type IN ('image_gen','video_narrated','video_gen','tts','ocr')),
            prompt_or_spec TEXT NOT NULL,
            cache_key TEXT,
            status TEXT NOT NULL DEFAULT 'queued' CHECK(status IN ('queued','running','completed','unavailable','failed','cancelled')),
            asset_path TEXT,
            caption TEXT DEFAULT '',
            error_message TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS provider_usage_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            role TEXT,
            provider TEXT NOT NULL,
            model_id TEXT NOT NULL,
            tokens_in INTEGER NOT NULL DEFAULT 0,
            tokens_out INTEGER NOT NULL DEFAULT 0,
            latency_ms INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS rate_limit_buckets (
            bucket_key TEXT PRIMARY KEY,
            window_start INTEGER NOT NULL,
            count INTEGER NOT NULL DEFAULT 0
        );

        CREATE TABLE IF NOT EXISTS feature_flags (
            flag_key TEXT PRIMARY KEY,
            enabled INTEGER NOT NULL DEFAULT 0,
            description TEXT DEFAULT '',
            updated_at TEXT NOT NULL
        );
        """
    )

    # ── Safely extend pre-existing tables without dropping data ────────────
    _add_col_if_missing(conn, "conversations", "user_id", "TEXT DEFAULT 'usr_student1'")
    _add_col_if_missing(conn, "conversations", "school_id", "TEXT DEFAULT 'school_default'")
    _add_col_if_missing(conn, "conversations", "classroom_id", "TEXT")
    _add_col_if_missing(conn, "conversations", "board_id", "TEXT DEFAULT 'maharashtra_ssc'")
    _add_col_if_missing(conn, "conversations", "standard", "INTEGER")
    _add_col_if_missing(conn, "conversations", "mode", "TEXT DEFAULT 'chat'")
    _add_col_if_missing(conn, "conversations", "language", "TEXT DEFAULT 'en'")
    _add_col_if_missing(conn, "conversations", "story_stage", "TEXT")
    _add_col_if_missing(conn, "conversations", "summary_text", "TEXT DEFAULT ''")
    _add_col_if_missing(conn, "conversations", "active_entities_json", "TEXT DEFAULT '[]'")
    _add_col_if_missing(conn, "conversations", "scope_locked", "INTEGER NOT NULL DEFAULT 1")
    _add_col_if_missing(conn, "conversations", "is_deleted", "INTEGER NOT NULL DEFAULT 0")

    _add_col_if_missing(conn, "messages", "client_message_id", "TEXT")
    _add_col_if_missing(conn, "messages", "speaker_persona_id", "TEXT")
    _add_col_if_missing(conn, "messages", "mode", "TEXT DEFAULT 'chat'")
    _add_col_if_missing(conn, "messages", "status", "TEXT DEFAULT 'completed'")
    _add_col_if_missing(conn, "messages", "error_code", "TEXT")
    _add_col_if_missing(conn, "messages", "model_provider", "TEXT")
    _add_col_if_missing(conn, "messages", "model_id", "TEXT")
    _add_col_if_missing(conn, "messages", "latency_ms", "INTEGER")
    _add_col_if_missing(conn, "messages", "tokens_in", "INTEGER")
    _add_col_if_missing(conn, "messages", "tokens_out", "INTEGER")
    _add_col_if_missing(conn, "messages", "is_deleted", "INTEGER NOT NULL DEFAULT 0")

    _add_col_if_missing(conn, "uploaded_resources", "school_id", "TEXT DEFAULT 'school_default'")
    _add_col_if_missing(conn, "uploaded_resources", "classroom_id", "TEXT")
    _add_col_if_missing(conn, "uploaded_resources", "uploaded_by", "TEXT")
    _add_col_if_missing(conn, "uploaded_resources", "board_id", "TEXT DEFAULT 'maharashtra_ssc'")
    _add_col_if_missing(conn, "uploaded_resources", "standard", "INTEGER")
    _add_col_if_missing(conn, "uploaded_resources", "review_status", "TEXT DEFAULT 'pending'")
    _add_col_if_missing(conn, "uploaded_resources", "reviewed_by", "TEXT")
    _add_col_if_missing(conn, "uploaded_resources", "reviewed_at", "TEXT")
    _add_col_if_missing(conn, "uploaded_resources", "quarantine_reason", "TEXT")
    _add_col_if_missing(conn, "uploaded_resources", "sha256", "TEXT")
    _add_col_if_missing(conn, "uploaded_resources", "ocr_used", "INTEGER NOT NULL DEFAULT 0")

    conn.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_conv_user ON conversations(user_id, is_deleted, updated_at DESC);
        CREATE UNIQUE INDEX IF NOT EXISTS idx_msg_idempotency
            ON messages(conversation_id, client_message_id)
            WHERE client_message_id IS NOT NULL;
        CREATE INDEX IF NOT EXISTS idx_sessions_token ON auth_sessions(token_hash);
        CREATE INDEX IF NOT EXISTS idx_chunks_scope ON textbook_chunks(subject_id, chapter_id, board_id, standard);
        CREATE INDEX IF NOT EXISTS idx_enroll_student ON classroom_enrollments(student_id);
        CREATE INDEX IF NOT EXISTS idx_fac_assign ON faculty_assignments(faculty_id);
        CREATE INDEX IF NOT EXISTS idx_attempts_student ON assessment_attempts(student_id, assessment_id);
        """
    )

    # ── Baseline Seed Data (Idempotent) ────────────────────────────────────
    conn.execute(
        "INSERT OR IGNORE INTO schools (school_id, name, board_default, city, created_at) VALUES (?, ?, ?, ?, ?)",
        ("school_default", "VidyaVerse Model School", "maharashtra_ssc", "Pune", now),
    )
    conn.executemany(
        "INSERT OR IGNORE INTO boards (board_id, name, short_name) VALUES (?, ?, ?)",
        [
            ("maharashtra_ssc", "Maharashtra State Board (SSC)", "SSC"),
            ("cbse", "Central Board of Secondary Education", "CBSE"),
        ],
    )

    users_seed = [
        ("usr_student1", "student1", "Aarav Sharma (Student)", "student", "Student@123", 10, "maharashtra_ssc", "en", 0),
        ("usr_student2", "student2", "Meera Patil (Student)", "student", "Student@123", 10, "maharashtra_ssc", "mr", 0),
        ("usr_faculty1", "faculty1", "Prof. Kulkarni (Faculty)", "faculty", "Faculty@123", None, "maharashtra_ssc", "en", 0),
        ("usr_faculty2", "faculty2", "Prof. Deshmukh (Faculty)", "faculty", "Faculty@123", None, "maharashtra_ssc", "en", 0),
        ("usr_admin1", "admin1", "VidyaVerse Admin", "admin", "Admin@123", None, "maharashtra_ssc", "en", 1),
    ]
    for uid, uname, dname, role, raw_pw, std, board, lang, is_adm in users_seed:
        exists = conn.execute("SELECT 1 FROM users WHERE user_id = ?", (uid,)).fetchone()
        if not exists:
            pw_hash = _PH.hash(raw_pw)
            conn.execute(
                """
                INSERT INTO users (user_id, school_id, username, display_name, role, password_hash, standard, board_id, preferred_language, is_admin, is_active, created_by, created_at, updated_at)
                VALUES (?, 'school_default', ?, ?, ?, ?, ?, ?, ?, ?, 1, 'system_seed', ?, ?)
                """,
                (uid, uname, dname, role, pw_hash, std, board, lang, is_adm, now, now),
            )

    classrooms_seed = [
        ("cls_std4_hist", "Std IV History — Swaraj Batch", "maharashtra_ssc", 4, "A"),
        ("cls_std5_evs", "Std V EVS — Evolution & Civilization", "maharashtra_ssc", 5, "A"),
        ("cls_std10_a", "Std X — SSC Board Batch A", "maharashtra_ssc", 10, "A"),
        ("cls_std10_b", "Std X — SSC Board Batch B", "maharashtra_ssc", 10, "B"),
    ]
    for cid, cname, brd, std, sec in classrooms_seed:
        conn.execute(
            "INSERT OR IGNORE INTO classrooms (classroom_id, school_id, name, board_id, standard, section, created_at) VALUES (?, 'school_default', ?, ?, ?, ?, ?)",
            (cid, cname, brd, std, sec, now),
        )

    enroll_seed = [
        ("enr_s1_4h", "cls_std4_hist", "usr_student1", "401"),
        ("enr_s1_5e", "cls_std5_evs", "usr_student1", "501"),
        ("enr_s1_10a", "cls_std10_a", "usr_student1", "1001"),
        ("enr_s2_10b", "cls_std10_b", "usr_student2", "1002"),
    ]
    for eid, cid, sid, roll in enroll_seed:
        conn.execute(
            "INSERT OR IGNORE INTO classroom_enrollments (enrollment_id, classroom_id, student_id, roll_number, enrolled_at) VALUES (?, ?, ?, ?, ?)",
            (eid, cid, sid, roll, now),
        )

    assign_seed = [
        ("asg_f1_4h", "cls_std4_hist", "usr_faculty1", None),
        ("asg_f1_5e", "cls_std5_evs", "usr_faculty1", None),
        ("asg_f1_10a", "cls_std10_a", "usr_faculty1", None),
        ("asg_f2_10b", "cls_std10_b", "usr_faculty2", None),
        ("asg_adm_all", "cls_std10_a", "usr_admin1", None),
    ]
    for aid, cid, fid, sub in assign_seed:
        conn.execute(
            "INSERT OR IGNORE INTO faculty_assignments (assignment_id, classroom_id, faculty_id, subject_id, assigned_at) VALUES (?, ?, ?, ?, ?)",
            (aid, cid, fid, sub, now),
        )

    # Bind existing legacy conversations safely to student1
    conn.execute("UPDATE conversations SET user_id = 'usr_student1', school_id = 'school_default' WHERE user_id IS NULL OR user_id = ''")


def downgrade(conn: sqlite3.Connection) -> None:
    """Reversible downgrade drops newly created v2 tables while preserving core conversations/messages."""
    for tbl in [
        "feature_flags", "rate_limit_buckets", "provider_usage_logs", "media_jobs",
        "announcements", "teacher_feedback", "grade_overrides", "assessment_answers",
        "assessment_attempts", "assessment_questions", "assessment_versions", "assessments",
        "question_bank_items", "syllabus_schedules", "user_preferences", "flashcard_items",
        "lesson_progress", "quiz_sessions", "practice_attempts", "objective_mastery",
        "legacy_import_records", "action_events", "message_citations", "response_blocks",
        "attachments", "persona_proposals", "persona_facts", "persona_permissions",
        "persona_aliases", "persona_profiles", "exam_blueprints", "syllabus_plans",
        "page_maps", "textbook_chunks_fts", "textbook_chunks", "source_documents",
        "topics", "chapters", "textbooks", "subjects", "curricula", "boards",
        "audit_logs", "faculty_assignments", "classroom_enrollments", "classrooms",
        "auth_sessions", "users", "schools",
    ]:
        conn.execute(f"DROP TABLE IF EXISTS {tbl}")
