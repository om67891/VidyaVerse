"""Authentication, session validation, CSRF protection, and RBAC ownership guards."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from fastapi import Depends, HTTPException, Request

from backend.config import settings
from backend.core.security import (
    check_rate_limit,
    generate_token,
    hash_password,
    hash_token,
    record_audit_log,
    verify_password,
)
from backend.database.connection import get_db_connection
from backend.schemas_v2 import UserProfile


def _row_to_user_profile(row: Any) -> UserProfile:
    raw_gender = row["gender"] if "gender" in row.keys() else None
    valid_gender = raw_gender if raw_gender in ("male", "female") else None
    return UserProfile(
        user_id=row["user_id"],
        username=row["username"],
        display_name=row["display_name"],
        role=row["role"],
        school_id=row["school_id"],
        standard=row["standard"],
        board_id=row["board_id"],
        preferred_language=row["preferred_language"] or "en",
        gender=valid_gender,
        is_admin=bool(row["is_admin"]),
        is_active=bool(row["is_active"]),
    )


def _issue_session(
    conn: Any,
    user_id: str,
    portal: str,
    client_ip: str = "",
    user_agent: str = "",
) -> tuple[str, str, str, str]:
    raw_token = generate_token(32)
    csrf_token = generate_token(24)
    token_h = hash_token(raw_token)
    now_dt = datetime.now(timezone.utc)
    expires_dt = now_dt + timedelta(hours=settings.auth_session_ttl_hours)
    session_id = f"sess_{uuid.uuid4().hex[:16]}"
    conn.execute(
        """
        INSERT INTO auth_sessions
        (session_id, token_hash, csrf_token, user_id, portal, expires_at, revoked, user_agent, ip_address, created_at, last_seen_at)
        VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?)
        """,
        (
            session_id,
            token_h,
            csrf_token,
            user_id,
            portal,
            expires_dt.isoformat(),
            (user_agent or "")[:200],
            client_ip[:64],
            now_dt.isoformat(),
            now_dt.isoformat(),
        ),
    )
    return session_id, raw_token, csrf_token, expires_dt.isoformat()


def authenticate_user(
    username: str,
    password: str,
    portal: str,
    gender: str | None = None,
    client_ip: str = "",
    user_agent: str = "",
) -> tuple[UserProfile, str, str, str]:
    """Authenticate credentials against portal role rules and issue opaque session + CSRF token."""
    clean_username = (username or "").strip().lower()
    check_rate_limit(f"login:{client_ip or 'local'}:{clean_username}", settings.rate_limit_login_per_min)

    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT * FROM users WHERE lower(username) = ? AND is_active = 1",
            (clean_username,),
        ).fetchone()
        if not row or not verify_password(password, row["password_hash"]):
            record_audit_log(None, "login", "auth", clean_username, "failed", {"portal": portal, "ip": client_ip})
            raise HTTPException(status_code=401, detail="Invalid username or password")

        user_role = row["role"]
        if portal == "student" and user_role != "student":
            record_audit_log(row["user_id"], "login_portal_mismatch", "auth", row["user_id"], "denied", {"portal": portal})
            raise HTTPException(
                status_code=403,
                detail="Faculty or admin accounts must sign in using Faculty Login.",
            )
        if portal == "faculty" and user_role not in ("faculty", "admin"):
            record_audit_log(row["user_id"], "login_portal_mismatch", "auth", row["user_id"], "denied", {"portal": portal})
            raise HTTPException(
                status_code=403,
                detail="Student accounts must sign in using Student Login.",
            )

        now_iso = datetime.now(timezone.utc).isoformat()
        if gender in ("male", "female"):
            conn.execute(
                "UPDATE users SET gender = ?, updated_at = ? WHERE user_id = ?",
                (gender, now_iso, row["user_id"]),
            )
            row = conn.execute("SELECT * FROM users WHERE user_id = ?", (row["user_id"],)).fetchone()

        session_id, raw_token, csrf_token, expires_at = _issue_session(
            conn, row["user_id"], portal, client_ip=client_ip, user_agent=user_agent
        )
        conn.commit()
        user = _row_to_user_profile(row)
        record_audit_log(user.user_id, "login", "auth", session_id, "success", {"portal": portal})
        return user, raw_token, csrf_token, expires_at


def register_student(
    username: str,
    display_name: str,
    password: str,
    gender: str,
    standard: int = 4,
    preferred_language: str = "en",
    client_ip: str = "",
    user_agent: str = "",
) -> tuple[UserProfile, str, str, str]:
    """Public student self-registration capturing required gender for chat avatar selection."""
    clean_u = (username or "").strip().lower()
    clean_name = (display_name or "").strip()
    check_rate_limit(f"register:{client_ip or 'local'}:{clean_u}", settings.rate_limit_login_per_min)

    if len(clean_u) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters.")
    if len(clean_name) < 2:
        raise HTTPException(status_code=400, detail="Full name must be at least 2 characters.")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    if gender not in ("male", "female"):
        raise HTTPException(status_code=400, detail="Please select male or female.")
    if standard not in (4,):
        standard = 4

    uid = f"usr_{uuid.uuid4().hex[:10]}"
    now_iso = datetime.now(timezone.utc).isoformat()
    pw_hash = hash_password(password)
    school_id = "school_default"
    board_id = "maharashtra_ssc"

    with get_db_connection() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE lower(username) = ?", (clean_u,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="Username is already taken. Please choose another.")

        school_row = conn.execute("SELECT school_id FROM schools WHERE school_id = ? LIMIT 1", (school_id,)).fetchone()
        if not school_row:
            any_school = conn.execute("SELECT school_id FROM schools LIMIT 1").fetchone()
            if any_school:
                school_id = any_school["school_id"]

        conn.execute(
            """
            INSERT INTO users
            (user_id, school_id, username, display_name, role, password_hash, standard, board_id, preferred_language, gender, is_admin, is_active, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'student', ?, ?, ?, ?, ?, 0, 1, 'self_register', ?, ?)
            """,
            (uid, school_id, clean_u, clean_name, pw_hash, standard, board_id, preferred_language, gender, now_iso, now_iso),
        )

        # Enroll in active Standard IV classroom if present so subjects/tests/announcements work out of the box
        cls_row = conn.execute(
            """
            SELECT classroom_id FROM classrooms
            WHERE school_id = ? AND is_active = 1 AND standard = ?
            ORDER BY CASE WHEN classroom_id = 'cls_demo_std4' THEN 0 ELSE 1 END, created_at ASC
            LIMIT 1
            """,
            (school_id, standard),
        ).fetchone()
        if cls_row:
            conn.execute(
                "INSERT OR IGNORE INTO classroom_enrollments (enrollment_id, classroom_id, student_id, enrolled_at) VALUES (?, ?, ?, ?)",
                (f"enr_{uuid.uuid4().hex[:10]}", cls_row["classroom_id"], uid, now_iso),
            )

        row = conn.execute("SELECT * FROM users WHERE user_id = ?", (uid,)).fetchone()
        session_id, raw_token, csrf_token, expires_at = _issue_session(
            conn, uid, "student", client_ip=client_ip, user_agent=user_agent
        )
        conn.commit()
        user = _row_to_user_profile(row)
        record_audit_log(uid, "register_student", "auth", session_id, "success", {"gender": gender, "standard": standard})
        return user, raw_token, csrf_token, expires_at


def get_session_context(raw_token: str) -> tuple[UserProfile, dict[str, Any]] | None:
    if not raw_token:
        return None
    token_h = hash_token(raw_token)
    now_dt = datetime.now(timezone.utc)
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT s.session_id, s.csrf_token, s.portal, s.expires_at, s.revoked, s.last_seen_at,
                   u.user_id, u.school_id, u.username, u.display_name, u.role, u.standard,
                   u.board_id, u.preferred_language, u.gender, u.is_admin, u.is_active
            FROM auth_sessions s
            JOIN users u ON u.user_id = s.user_id
            WHERE s.token_hash = ? AND s.revoked = 0 AND u.is_active = 1
            """,
            (token_h,),
        ).fetchone()
        if not row:
            return None
        try:
            exp = datetime.fromisoformat(row["expires_at"])
            if exp <= now_dt:
                return None
        except Exception:
            return None
        user = _row_to_user_profile(row)
        sess = {
            "session_id": row["session_id"],
            "csrf_token": row["csrf_token"],
            "portal": row["portal"],
            "expires_at": row["expires_at"],
        }
        return user, sess


def revoke_session_by_token(raw_token: str) -> None:
    if not raw_token:
        return
    token_h = hash_token(raw_token)
    with get_db_connection() as conn:
        conn.execute("UPDATE auth_sessions SET revoked = 1 WHERE token_hash = ?", (token_h,))
        conn.commit()


def _extract_raw_token(request: Request) -> tuple[str | None, str]:
    cookie_tok = request.cookies.get(settings.auth_cookie_name)
    if cookie_tok:
        return cookie_tok, "cookie"
    auth_hdr = request.headers.get("Authorization", "")
    if auth_hdr.lower().startswith("bearer "):
        return auth_hdr[7:].strip(), "bearer"
    return None, "none"


def get_optional_auth(request: Request) -> tuple[UserProfile, dict[str, Any], str] | None:
    raw_tok, via = _extract_raw_token(request)
    if not raw_tok:
        return None
    ctx = get_session_context(raw_tok)
    if not ctx:
        return None
    user, sess = ctx
    return user, sess, via


def get_optional_user(request: Request) -> UserProfile | None:
    res = get_optional_auth(request)
    return res[0] if res else None


def require_user(request: Request) -> UserProfile:
    res = get_optional_auth(request)
    if not res:
        raise HTTPException(status_code=401, detail="Authentication required. Please sign in.")
    user, sess, via = res
    if via == "cookie" and request.method.upper() in ("POST", "PUT", "PATCH", "DELETE"):
        csrf_hdr = request.headers.get("X-CSRF-Token", "")
        if not csrf_hdr or csrf_hdr != sess["csrf_token"]:
            raise HTTPException(status_code=403, detail="Invalid or missing CSRF token.")
    request.state.user = user
    request.state.session = sess
    return user


def require_student(user: UserProfile = Depends(require_user)) -> UserProfile:
    if user.role != "student":
        raise HTTPException(status_code=403, detail="Student account required.")
    return user


def require_faculty(user: UserProfile = Depends(require_user)) -> UserProfile:
    if user.role not in ("faculty", "admin"):
        raise HTTPException(status_code=403, detail="Faculty authorization required.")
    return user


def require_admin(user: UserProfile = Depends(require_user)) -> UserProfile:
    if not (user.is_admin or user.role == "admin"):
        raise HTTPException(status_code=403, detail="Administrator authorization required.")
    return user


def assert_classroom_access(user: UserProfile, classroom_id: str) -> None:
    if user.is_admin or user.role == "admin":
        return
    with get_db_connection() as conn:
        cls_row = conn.execute("SELECT school_id FROM classrooms WHERE classroom_id = ?", (classroom_id,)).fetchone()
        if not cls_row or cls_row["school_id"] != user.school_id:
            raise HTTPException(status_code=404, detail="Classroom not found.")
        if user.role == "faculty":
            assigned = conn.execute(
                "SELECT 1 FROM faculty_assignments WHERE classroom_id = ? AND faculty_id = ?",
                (classroom_id, user.user_id),
            ).fetchone()
            if not assigned:
                raise HTTPException(status_code=403, detail="You are not assigned to this classroom.")
            return
        if user.role == "student":
            enrolled = conn.execute(
                "SELECT 1 FROM classroom_enrollments WHERE classroom_id = ? AND student_id = ?",
                (classroom_id, user.user_id),
            ).fetchone()
            if not enrolled:
                raise HTTPException(status_code=403, detail="You are not enrolled in this classroom.")
            return
    raise HTTPException(status_code=403, detail="Access denied.")


def assert_conversation_access(user: UserProfile, conversation: dict[str, Any]) -> None:
    if user.is_admin or user.role == "admin":
        return
    owner_id = conversation.get("user_id")
    if owner_id != user.user_id:
        raise HTTPException(status_code=403, detail="You do not have access to this conversation.")


def provision_user(
    actor: UserProfile,
    username: str,
    display_name: str,
    role: str,
    password: str,
    standard: int | None = None,
    board_id: str = "maharashtra_ssc",
    classroom_id: str | None = None,
    preferred_language: str = "en",
    gender: str | None = None,
) -> UserProfile:
    if not (actor.is_admin or actor.role == "admin"):
        raise HTTPException(status_code=403, detail="Only administrators can provision user accounts.")
    if role not in ("student", "faculty", "admin"):
        raise HTTPException(status_code=400, detail="Invalid role.")
    clean_u = username.strip().lower()
    if len(clean_u) < 3:
        raise HTTPException(status_code=400, detail="Username must be at least 3 characters.")
    if len(password) < 8:
        raise HTTPException(status_code=400, detail="Password must be at least 8 characters.")
    valid_gender = gender if gender in ("male", "female") else None
    uid = f"usr_{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc).isoformat()
    is_adm = 1 if role == "admin" else 0
    pw_hash = hash_password(password)
    with get_db_connection() as conn:
        exists = conn.execute("SELECT 1 FROM users WHERE lower(username) = ?", (clean_u,)).fetchone()
        if exists:
            raise HTTPException(status_code=409, detail="Username already exists.")
        conn.execute(
            """
            INSERT INTO users (user_id, school_id, username, display_name, role, password_hash, standard, board_id, preferred_language, gender, is_admin, is_active, created_by, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
            """,
            (uid, actor.school_id, clean_u, display_name.strip(), role, pw_hash, standard, board_id, preferred_language, valid_gender, is_adm, actor.user_id, now, now),
        )
        if classroom_id:
            cls_row = conn.execute("SELECT school_id FROM classrooms WHERE classroom_id = ?", (classroom_id,)).fetchone()
            if not cls_row or cls_row["school_id"] != actor.school_id:
                raise HTTPException(status_code=404, detail="Target classroom not found in your school.")
            if role == "student":
                conn.execute(
                    "INSERT OR IGNORE INTO classroom_enrollments (enrollment_id, classroom_id, student_id, enrolled_at) VALUES (?, ?, ?, ?)",
                    (f"enr_{uuid.uuid4().hex[:10]}", classroom_id, uid, now),
                )
            else:
                conn.execute(
                    "INSERT OR IGNORE INTO faculty_assignments (assignment_id, classroom_id, faculty_id, assigned_at) VALUES (?, ?, ?, ?)",
                    (f"asg_{uuid.uuid4().hex[:10]}", classroom_id, uid, now),
                )
        conn.commit()
    record_audit_log(actor.user_id, "provision_user", "user", uid, "success", {"role": role})
    return UserProfile(
        user_id=uid,
        username=clean_u,
        display_name=display_name.strip(),
        role=role,  # type: ignore[arg-type]
        school_id=actor.school_id,
        standard=standard,
        board_id=board_id,
        preferred_language=preferred_language,  # type: ignore[arg-type]
        gender=valid_gender,  # type: ignore[arg-type]
        is_admin=bool(is_adm),
        is_active=True,
    )
