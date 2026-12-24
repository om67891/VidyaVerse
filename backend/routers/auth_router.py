"""Authentication, session, password, and staff-only account provisioning routes."""
from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field

from backend.config import settings
from backend.core.security import hash_password, record_audit_log, verify_password
from backend.database.connection import get_db_connection
from backend.schemas_v2 import AuthSessionResponse, GenderCode, LoginRequest, RegisterRequest, UserProfile
from backend.services.auth_service import (
    authenticate_user,
    get_optional_auth,
    provision_user,
    register_student,
    require_admin,
    require_user,
    revoke_session_by_token,
    _extract_raw_token,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=120)
    display_name: str = Field(..., min_length=2, max_length=160)
    role: str = Field(..., pattern="^(student|faculty|admin)$")
    password: str = Field(..., min_length=8, max_length=256)
    standard: int | None = None
    board_id: str = "maharashtra_ssc"
    classroom_id: str | None = None
    preferred_language: str = "en"
    gender: GenderCode | None = None


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(..., min_length=8, max_length=256)


class AdminResetPasswordRequest(BaseModel):
    user_id: str
    new_password: str = Field(..., min_length=8, max_length=256)


def _set_auth_cookies(response: Response, raw_tok: str, csrf_tok: str) -> None:
    max_age = settings.auth_session_ttl_hours * 3600
    response.set_cookie(
        key=settings.auth_cookie_name,
        value=raw_tok,
        httponly=True,
        samesite="lax",
        secure=settings.auth_cookie_secure,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.auth_csrf_cookie_name,
        value=csrf_tok,
        httponly=False,
        samesite="lax",
        secure=settings.auth_cookie_secure,
        max_age=max_age,
        path="/",
    )


@router.post("/login", response_model=AuthSessionResponse)
def login(payload: LoginRequest, request: Request, response: Response) -> AuthSessionResponse:
    client_ip = request.client.host if request.client else "local"
    ua = request.headers.get("User-Agent", "")
    user, raw_tok, csrf_tok, expires_at = authenticate_user(
        username=payload.username,
        password=payload.password,
        portal=payload.portal,
        gender=payload.gender,
        client_ip=client_ip,
        user_agent=ua,
    )
    _set_auth_cookies(response, raw_tok, csrf_tok)
    return AuthSessionResponse(
        authenticated=True,
        user=user,
        csrf_token=csrf_tok,
        expires_at=expires_at,
    )


@router.post("/register", response_model=AuthSessionResponse)
def register(payload: RegisterRequest, request: Request, response: Response) -> AuthSessionResponse:
    client_ip = request.client.host if request.client else "local"
    ua = request.headers.get("User-Agent", "")
    user, raw_tok, csrf_tok, expires_at = register_student(
        username=payload.username,
        display_name=payload.display_name,
        password=payload.password,
        gender=payload.gender,
        standard=payload.standard,
        preferred_language=payload.preferred_language,
        client_ip=client_ip,
        user_agent=ua,
    )
    _set_auth_cookies(response, raw_tok, csrf_tok)
    return AuthSessionResponse(
        authenticated=True,
        user=user,
        csrf_token=csrf_tok,
        expires_at=expires_at,
    )


@router.post("/logout")
def logout(request: Request, response: Response) -> dict[str, str]:
    raw_tok, _ = _extract_raw_token(request)
    if raw_tok:
        revoke_session_by_token(raw_tok)
    response.delete_cookie(settings.auth_cookie_name, path="/")
    response.delete_cookie(settings.auth_csrf_cookie_name, path="/")
    return {"status": "logged_out"}


@router.get("/me", response_model=AuthSessionResponse)
def me(request: Request) -> AuthSessionResponse:
    res = get_optional_auth(request)
    if not res:
        return AuthSessionResponse(authenticated=False, user=None, csrf_token=None, expires_at=None)
    user, sess, _ = res
    return AuthSessionResponse(
        authenticated=True,
        user=user,
        csrf_token=sess["csrf_token"],
        expires_at=sess["expires_at"],
    )


@router.post("/users", response_model=UserProfile)
def admin_create_user(
    payload: CreateUserRequest,
    actor: UserProfile = Depends(require_admin),
) -> UserProfile:
    return provision_user(
        actor=actor,
        username=payload.username,
        display_name=payload.display_name,
        role=payload.role,
        password=payload.password,
        standard=payload.standard,
        board_id=payload.board_id,
        classroom_id=payload.classroom_id,
        preferred_language=payload.preferred_language,
        gender=payload.gender,
    )


@router.post("/change-password")
def change_password(
    payload: ChangePasswordRequest,
    user: UserProfile = Depends(require_user),
) -> dict[str, str]:
    with get_db_connection() as conn:
        row = conn.execute("SELECT password_hash FROM users WHERE user_id = ?", (user.user_id,)).fetchone()
        if not row or not verify_password(payload.current_password, row["password_hash"]):
            raise HTTPException(status_code=401, detail="Current password is incorrect.")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?",
            (hash_password(payload.new_password), user.user_id),
        )
        conn.commit()
    record_audit_log(user.user_id, "change_password", "user", user.user_id, "success")
    return {"status": "password_updated"}


@router.post("/admin-reset-password")
def admin_reset_password(
    payload: AdminResetPasswordRequest,
    actor: UserProfile = Depends(require_admin),
) -> dict[str, str]:
    with get_db_connection() as conn:
        row = conn.execute(
            "SELECT user_id FROM users WHERE user_id = ? AND school_id = ?",
            (payload.user_id, actor.school_id),
        ).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="User not found.")
        conn.execute(
            "UPDATE users SET password_hash = ? WHERE user_id = ?",
            (hash_password(payload.new_password), payload.user_id),
        )
        conn.execute("UPDATE auth_sessions SET revoked = 1 WHERE user_id = ?", (payload.user_id,))
        conn.commit()
    record_audit_log(actor.user_id, "admin_reset_password", "user", payload.user_id, "success")
    return {"status": "password_reset"}


@router.get("/demo-config")
def demo_config() -> dict[str, bool]:
    return {"demo_mode": settings.is_demo_mode}


@router.get("/my-classrooms")
def my_classrooms(user: UserProfile = Depends(require_user)) -> dict:
    with get_db_connection() as conn:
        if user.is_admin or user.role == "admin":
            rows = conn.execute(
                "SELECT classroom_id, name, board_id, standard, section FROM classrooms WHERE school_id = ? AND is_active = 1 ORDER BY standard, section",
                (user.school_id,),
            ).fetchall()
        elif user.role == "faculty":
            rows = conn.execute(
                """
                SELECT DISTINCT c.classroom_id, c.name, c.board_id, c.standard, c.section
                FROM classrooms c
                JOIN faculty_assignments fa ON fa.classroom_id = c.classroom_id
                WHERE fa.faculty_id = ? AND c.is_active = 1
                ORDER BY c.standard, c.section
                """,
                (user.user_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT DISTINCT c.classroom_id, c.name, c.board_id, c.standard, c.section
                FROM classrooms c
                JOIN classroom_enrollments ce ON ce.classroom_id = c.classroom_id
                WHERE ce.student_id = ? AND c.is_active = 1
                ORDER BY c.standard, c.section
                """,
                (user.user_id,),
            ).fetchall()
        return {"classrooms": [dict(r) for r in rows]}
