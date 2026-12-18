"""Knowledge, citation preview, entity-fact lookup, and faculty resource review/publication routes."""
from __future__ import annotations

import json
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from backend.core.security import record_audit_log
from backend.database.connection import get_db_connection
from backend.repositories.uploaded_resource_repository import get_uploaded_resource_repository
from backend.schemas_v2 import UserProfile
from backend.services.auth_service import assert_classroom_access, require_admin, require_faculty, require_user
from backend.services.knowledge.entity_graph import lookup_entity_facts
from backend.services.knowledge.ingestion import (
    ingest_subject_chapters_v2,
    quarantine_orphaned_legacy_chunks,
    sync_curriculum_metadata_to_db,
)
from backend.services.knowledge.sanitizer import sanitize_evidence_text

router = APIRouter(tags=["Knowledge & Citations"])


class ResourceReviewRequest(BaseModel):
    review_status: str = Field(..., pattern="^(pending|approved|quarantined|revoked)$")
    reason: Optional[str] = None


@router.get("/api/citations/{chunk_id}/preview")
def preview_citation(
    chunk_id: str,
    user: UserProfile = Depends(require_user),
) -> dict:
    """Return authenticated safe excerpt & page metadata for a textbook or approved upload citation."""
    with get_db_connection() as conn:
        row = conn.execute(
            """
            SELECT tc.chunk_id, tc.source_id, tc.subject_id, tc.chapter_id, tc.board_id, tc.standard,
                   tc.physical_page, tc.printed_page, tc.content, tc.metadata_json,
                   sd.title, sd.approval_status, sd.source_type, sd.classroom_id
            FROM textbook_chunks tc
            JOIN source_documents sd ON sd.source_id = tc.source_id
            WHERE tc.chunk_id = ?
            """,
            (chunk_id,),
        ).fetchone()
        if row:
            if row["approval_status"] != "approved":
                raise HTTPException(status_code=403, detail="This source is not approved for student viewing.")
            if row["classroom_id"]:
                assert_classroom_access(user, row["classroom_id"])
            md = json.loads(row["metadata_json"]) if row["metadata_json"] else {}
            return {
                "chunk_id": row["chunk_id"],
                "source_id": row["source_id"],
                "subject_id": row["subject_id"],
                "chapter_id": row["chapter_id"],
                "chapter_title": md.get("chapter_title") or row["title"],
                "board_id": row["board_id"],
                "standard": row["standard"],
                "physical_page": row["physical_page"],
                "printed_page": row["printed_page"],
                "source_type": row["source_type"],
                "snippet": sanitize_evidence_text(row["content"]),
            }

    # Check approved faculty uploads in Chroma
    from backend.services.retrieval_service import get_chroma_client
    from backend.config import settings

    try:
        coll = get_chroma_client().get_or_create_collection(settings.faculty_collection_name)
        res = coll.get(ids=[chunk_id], include=["documents", "metadatas"])
        if res and res.get("ids"):
            md = (res.get("metadatas") or [{}])[0] or {}
            doc = (res.get("documents") or [""])[0]
            rid = md.get("resource_id")
            if rid:
                ur = get_uploaded_resource_repository().get_resource(rid)
                if not ur or not ur.get("classroom_id") or ur.get("review_status") != "approved":
                    raise HTTPException(status_code=403, detail="Uploaded resource is not approved.")
                if ur.get("classroom_id"):
                    assert_classroom_access(user, ur["classroom_id"])
                return {
                    "chunk_id": chunk_id,
                    "source_id": rid,
                    "subject_id": ur["subject_id"],
                    "chapter_id": ur["chapter_id"],
                    "chapter_title": ur["chapter_name"],
                    "board_id": ur.get("board_id", "maharashtra_ssc"),
                    "standard": ur.get("class_number"),
                    "physical_page": md.get("page_number") or md.get("pdf_page"),
                    "printed_page": None,
                    "source_type": "faculty_approved",
                    "snippet": sanitize_evidence_text(doc),
                }
    except HTTPException:
        raise
    except Exception:
        pass

    raise HTTPException(status_code=404, detail="Citation chunk not found.")


@router.post("/api/faculty/uploads/{resource_id}/review")
def review_uploaded_resource(
    resource_id: str,
    payload: ResourceReviewRequest,
    faculty: UserProfile = Depends(require_faculty),
) -> dict:
    """Approve, quarantine, or revoke a faculty-uploaded resource."""
    repo = get_uploaded_resource_repository()
    res = repo.get_resource(resource_id)
    if not res:
        raise HTTPException(status_code=404, detail="Uploaded resource not found.")
    if res.get("uploaded_by") != faculty.user_id and not faculty.is_admin:
        raise HTTPException(403, "Only the uploader may review this resource.")
    if res.get("classroom_id"):
        assert_classroom_access(faculty, res["classroom_id"])

    updated = repo.update_review_status(
        resource_id=resource_id,
        review_status=payload.review_status,
        reviewed_by=faculty.user_id,
        reason=payload.reason,
    )
    record_audit_log(
        faculty.user_id,
        "review_resource",
        "uploaded_resource",
        resource_id,
        payload.review_status,
        {"reason": payload.reason},
    )
    return {"status": "updated", "resource": updated}


@router.get("/api/knowledge/facts")
def get_entity_facts(
    subject_id: str,
    query: str = "",
    persona_id: Optional[str] = None,
    user: UserProfile = Depends(require_user),
) -> dict:
    facts = lookup_entity_facts(query=query or subject_id, subject_id=subject_id, persona_id=persona_id)
    return {"subject_id": subject_id, "facts": facts}


@router.post("/api/knowledge/ingest")
def trigger_v2_ingestion(
    subject_id: Optional[str] = None,
    force: bool = False,
    admin: UserProfile = Depends(require_admin),
) -> dict:
    sync_curriculum_metadata_to_db()
    q_report = quarantine_orphaned_legacy_chunks()
    ing = ingest_subject_chapters_v2(subject_filter=subject_id, force=force, embed_vectors=True)
    return {"quarantine": q_report, "ingestion": ing}
