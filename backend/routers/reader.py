"""Standard IV lesson reader. Student responses use an explicit field allowlist.

Supports History (18 chapters), Mathematics (Ch 1-2 interactive visual lessons),
and English (Ch 1-2 interactive language lessons).
"""
import re
import uuid
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from backend.database.connection import get_db_connection
from backend.services.auth_service import require_student, require_faculty, require_user
from backend.services.standard4.catalog_std4 import get_std4_subjects, get_std4_chapter
from backend.services.standard4.youtube_service import get_chapter_video_for_student
from backend.services.standard4.reader import (
    chapters,
    subject_of,
    media,
    artwork,
    artwork_info,
    revision,
    reviewed,
    progress,
    questions,
    AUDIO,
    settings,
)

router = APIRouter(prefix="/api/reader")


def chapter(cid):
    c = chapters().get(cid)
    if not c:
        raise HTTPException(404, "Lesson unavailable")
    sub = subject_of(c)
    if not get_std4_chapter(cid, sub):
        raise HTTPException(404, "Lesson unavailable")
    return c


@router.get("/catalog")
def catalog(user=Depends(require_student)):
    with get_db_connection() as db:
        rows_state = db.execute(
            """SELECT subject_id,chapter_id,completion_pct,last_activity_at
            FROM chapter_learning_state WHERE student_id=? ORDER BY last_activity_at DESC""",
            (user.user_id,),
        ).fetchall()
        states = {r["chapter_id"]: dict(r) for r in rows_state}
        out = []
        meta_by_ch = {}
        for sub in get_std4_subjects():
            rows = []
            for ch in sub.chapters:
                cid = ch.chapter_id
                c = chapters().get(cid)
                pct = states.get(cid, {}).get("completion_pct", 0)
                rows.append(
                    dict(
                        id=cid,
                        title=ch.title,
                        number=ch.chapter_number,
                        ready=ch.available,
                        illustrated=bool(c),
                        thumb=artwork(c["scenes"][0], True) if c else None,
                        pct=pct,
                    )
                )
                meta_by_ch[cid] = dict(
                    subject_id=sub.subject_id,
                    chapter_id=cid,
                    title=ch.title,
                    number=ch.chapter_number,
                    pct=pct,
                )
            out.append(
                dict(
                    id=sub.subject_id,
                    title=sub.name,
                    chapters=rows,
                    pct=round(sum(x["pct"] for x in rows) / max(len(rows), 1)),
                )
            )
        last_visit = None
        for r in rows_state:
            info = meta_by_ch.get(r["chapter_id"])
            if info:
                last_visit = {**info, "last_activity_at": r["last_activity_at"]}
                break
        return dict(
            subjects=out,
            last=last_visit["chapter_id"] if last_visit else None,
            last_visit=last_visit,
        )


class VisitEvent(BaseModel):
    subject_id: str = Field(min_length=2, max_length=40)
    chapter_id: str = Field(min_length=2, max_length=80)


@router.post("/visit")
def record_visit(body: VisitEvent, user=Depends(require_student)):
    ch = get_std4_chapter(body.chapter_id, body.subject_id)
    if not ch:
        raise HTTPException(404, "Chapter not found for this subject")
    with get_db_connection() as db:
        db.execute(
            """INSERT INTO chapter_learning_state
            (state_id,student_id,subject_id,chapter_id,last_slide_number,last_slide_id,completion_pct,quiz_unlocked,last_activity_at)
            VALUES(?,?,?,?,1,'slide_01',0,0,strftime('%Y-%m-%dT%H:%M:%fZ','now'))
            ON CONFLICT(student_id,chapter_id) DO UPDATE SET last_activity_at=excluded.last_activity_at""",
            (uuid.uuid4().hex, user.user_id, body.subject_id, body.chapter_id),
        )
        db.commit()
    return dict(ok=True, subject_id=body.subject_id, chapter_id=body.chapter_id)


@router.get("/book/{subject}/{cid}")
def book(subject: str, cid: str, user=Depends(require_user)):
    if not get_std4_chapter(cid, subject) or not re.fullmatch(re.escape(subject) + r"_chapter_\d\d", cid):
        raise HTTPException(404)
    path = settings.std4_textbooks_dir / "chapters" / (cid + ".pdf")
    if not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="application/pdf")


@router.get("/audio/{key}")
def audio(key: str, user=Depends(require_user)):
    # Strict allowlist prevents any path traversal; supports History, Math, English, and Marathi tracks.
    if not re.fullmatch(r"(history|mathematics|english|marathi|evs1)_chapter_\d\d_s\d\d(\.en)?", key):
        raise HTTPException(404)
    path = (AUDIO / (key + ".wav")).resolve()
    if not path.is_relative_to(AUDIO.resolve()) or not path.is_file():
        raise HTTPException(404)
    return FileResponse(path, media_type="audio/wav", headers={"Cache-Control": "private, max-age=3600"})


@router.get("/lesson/{cid}")
def lesson(cid: str, user=Depends(require_student)):
    c = chapter(cid)
    sub = subject_of(c)
    with get_db_connection() as db:
        state = progress(db, user.user_id, c)
    v = get_chapter_video_for_student(user.user_id, sub, cid)
    vid = v.get("youtube_video_id", "")
    video = None
    if v.get("can_play") and v.get("review_status") == "approved" and re.fullmatch(r"[\w-]{11}", vid, re.ASCII):
        video = dict(id=vid, title=v["title"], channel=v["channel_title"])
    # Explicit public field allowlist: never expose correct_index or explanations pre-submit
    return dict(
        id=cid,
        subject_id=sub,
        title=c["title"],
        objective=c["learning_objective"],
        pages=c["printed_pages"],
        version=revision(c),
        status="Draft · teacher review pending" if not state["reviewed"] else "Reviewed",
        review_status=c.get("review_status", "needs_review"),
        quiz_count=c.get("quiz_count", len(c["checkpoints"]) or 10),
        captions_language="mr-IN" if sub == "marathi" else "en-IN",
        progress=state,
        video=video,
        scenes=[
            dict(
                id=s["id"],
                title=s["title"],
                text=s["narration"],
                narration_hi=s.get("narration_hi"),
                alt_text=s.get("alt_text"),
                objective_ids=s.get("objective_ids", []),
                evidence_ids=s.get("evidence_ids", []),
                image=artwork_info(s)[0],
                image_kind=artwork_info(s)[1],
                thumb=artwork_info(s, True)[0],
                visual_type=s.get("visual_type"),
                visual_data=s.get("visual_data"),
                captions=[x["text"] for x in s["caption_segments"]],
                **media(s),
            )
            for s in c["scenes"]
        ],
        checks=[
            dict(
                id=q["id"],
                after_scene=q["after_scene"],
                question=q.get("question") or q.get("prompt"),
                options=q["options"],
            )
            for q in c["checkpoints"]
        ],
    )


class Event(BaseModel):
    scene: str
    version: str
    done: bool = False
    event: str = Field(min_length=5, max_length=100)


@router.post("/lesson/{cid}/progress")
def record(cid: str, body: Event, user=Depends(require_student)):
    c = chapter(cid)
    sub = subject_of(c)
    slide = next((s for s in c["scenes"] if s["id"] == body.scene), None)
    if not slide or body.version != revision(c):
        raise HTTPException(409, "Reload this lesson.")
    with get_db_connection() as db:
        added = db.execute(
            "INSERT OR IGNORE INTO reader_events VALUES(?,?,?,?,?,?)",
            (user.user_id, cid, body.version, body.event, body.scene, int(body.done)),
        ).rowcount
        state = progress(db, user.user_id, c)
        if added:
            db.execute(
                """INSERT INTO chapter_learning_state
                (state_id,student_id,subject_id,chapter_id,last_slide_number,last_slide_id,completion_pct,quiz_unlocked,last_activity_at)
                VALUES(?,?,?,?,?,?,?,?,strftime('%Y-%m-%dT%H:%M:%fZ','now'))
                ON CONFLICT(student_id,chapter_id) DO UPDATE SET last_slide_number=excluded.last_slide_number,
                last_slide_id=excluded.last_slide_id,completion_pct=CASE WHEN completed THEN 100 ELSE excluded.completion_pct END,
                quiz_unlocked=excluded.quiz_unlocked,last_activity_at=excluded.last_activity_at""",
                (
                    uuid.uuid4().hex,
                    user.user_id,
                    sub,
                    cid,
                    slide["order"],
                    slide["id"],
                    round(90 * len(state["done"]) / len(c["scenes"]), 2),
                    int(state["unlocked"] and state["reviewed"]),
                ),
            )
            db.commit()
        return state


@router.post("/lesson/{cid}/check/{qid}/{option}")
def check(cid: str, qid: str, option: str, user=Depends(require_student)):
    for q in chapter(cid)["checkpoints"]:
        if q["id"] == qid and option in {x["id"] for x in q["options"]}:
            return dict(
                correct=option == q["correct_option_id"],
                feedback=q.get("feedback") or q.get("explanation", ""),
            )
    raise HTTPException(404)


@router.get("/review")
def review(user=Depends(require_faculty)):
    with get_db_connection() as db:
        out = []
        for c in chapters().values():
            sub = subject_of(c)
            art_new = sum(1 for s in c["scenes"] if artwork_info(s)[1] in ("new_native", "interactive_visual"))
            audio_en = sum(1 for s in c["scenes"] if media(s).get("audio"))
            out.append(
                dict(
                    id=c["id"],
                    subject_id=sub,
                    title=c["title"],
                    version=revision(c),
                    reviewed=reviewed(db, c),
                    scene_count=len(c["scenes"]),
                    art_ready=art_new,
                    audio_en_ready=audio_en,
                    audio_hi_ready=0,
                    quiz_count=c.get("quiz_count", len(c["checkpoints"]) or 10),
                )
            )
        return out


@router.get("/review/{cid}")
def preview(cid: str, user=Depends(require_faculty)):
    c = chapter(cid)
    return dict(
        questions=questions(c),
        pages=c["printed_pages"],
        objective=c["learning_objective"],
        subject_id=subject_of(c),
    )


@router.post("/review/{cid}/{version}")
def approve(cid: str, version: str, approved: bool, user=Depends(require_faculty)):
    c = chapter(cid)
    sub = subject_of(c)
    if revision(c) != version:
        raise HTTPException(409, "Content updated. Review again.")
    with get_db_connection() as db:
        if approved:
            db.execute(
                "INSERT OR REPLACE INTO reader_reviews(chapter,version,teacher) VALUES(?,?,?)",
                (cid, version, user.user_id),
            )
        else:
            db.execute("DELETE FROM reader_reviews WHERE chapter=? AND version=?", (cid, version))
        db.execute(
            """UPDATE chapter_learning_state SET quiz_unlocked =
                    CASE WHEN ? AND (SELECT COUNT(DISTINCT scene) FROM reader_events
                         WHERE chapter=? AND version=? AND student=chapter_learning_state.student_id
                         AND done=1)=? THEN 1 ELSE 0 END
                    WHERE subject_id=? AND chapter_id=?""",
            (int(approved), cid, version, len(c["scenes"]), sub, cid),
        )
        db.commit()
    return {"reviewed": approved}


def shared_notes(uid):
    with get_db_connection() as db:
        rows = db.execute(
            """SELECT DISTINCT r.resource_id,r.original_filename,r.stored_path
             FROM uploaded_resources r JOIN classroom_enrollments e ON e.classroom_id=r.classroom_id
             JOIN classrooms c ON c.classroom_id=e.classroom_id
             WHERE e.student_id=? AND c.is_active=1 AND r.review_status='approved'
             AND r.processing_status='indexed' AND r.standard=4""",
            (uid,),
        ).fetchall()
        return rows


@router.get("/notes")
def notes(user=Depends(require_student)):
    return [dict(id=r[0], title=r[1]) for r in shared_notes(user.user_id)]


@router.get("/notes/{rid}")
def download(rid: str, user=Depends(require_student)):
    from pathlib import Path

    for key, title, stored in shared_notes(user.user_id):
        if rid == key and stored:
            path = Path(stored).resolve()
            if path.is_relative_to(settings.upload_dir.resolve()) and path.is_file():
                return FileResponse(path, filename=Path(title).name, media_type="application/octet-stream")
    raise HTTPException(404)
