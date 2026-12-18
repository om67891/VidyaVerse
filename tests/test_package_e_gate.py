"""Package E Gate Tests: Classroom RBAC, Question Bank, Versioned Assessments, Answer Key Stripping, Timed Runner, Overrides, Analytics & CSV."""
from __future__ import annotations

import csv
import io
import unittest

from fastapi.testclient import TestClient

from backend.database.connection import get_db_connection
from backend.main import app


class PackageEGateTest(unittest.TestCase):
    @classmethod
    def tearDownClass(cls) -> None:
        with get_db_connection() as conn:
            conn.execute("DELETE FROM grade_overrides WHERE reason LIKE 'PackageE%'")
            conn.execute("DELETE FROM assessments WHERE title LIKE 'PackageE%'")
            conn.execute("DELETE FROM question_bank_items WHERE prompt_text LIKE 'PackageE%'")
            conn.execute("DELETE FROM announcements WHERE title LIKE 'PackageE%'")
            conn.execute("DELETE FROM teacher_feedback WHERE message LIKE 'PackageE%'")
            conn.commit()

    def test_01_full_assessment_lifecycle_and_rbac(self) -> None:
        f1 = TestClient(app)
        f1_csrf = f1.post("/api/auth/login", json={"username": "faculty1", "password": "Faculty@123", "portal": "faculty"}).json()["csrf_token"]

        f2 = TestClient(app)
        f2_csrf = f2.post("/api/auth/login", json={"username": "faculty2", "password": "Faculty@123", "portal": "faculty"}).json()["csrf_token"]

        s1 = TestClient(app)
        s1_csrf = s1.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"}).json()["csrf_token"]

        s2 = TestClient(app)
        s2_csrf = s2.post("/api/auth/login", json={"username": "student2", "password": "Student@123", "portal": "student"}).json()["csrf_token"]

        # Unassigned faculty2 blocked from cls_std10_a analytics & roster
        self.assertEqual(f2.get("/api/faculty/classrooms/cls_std10_a/roster").status_code, 403)
        self.assertEqual(f2.get("/api/faculty/classrooms/cls_std10_a/analytics").status_code, 403)

        # Faculty1 creates 3 questions (MCQ, Numeric, Short Answer)
        q1 = f1.post(
            "/api/faculty/question-bank",
            json={
                "subject_id": "mathematics",
                "chapter_id": "mathematics_chapter_02",
                "question_type": "mcq",
                "marks": 2,
                "prompt_text": "PackageE MCQ: What is 3^2 + 4^2?",
                "options": ["25", "12", "49"],
                "answer_key": {"correct_index": 0},
            },
            headers={"X-CSRF-Token": f1_csrf},
        ).json()

        q2 = f1.post(
            "/api/faculty/question-bank",
            json={
                "subject_id": "mathematics",
                "chapter_id": "mathematics_chapter_02",
                "question_type": "numeric",
                "marks": 3,
                "prompt_text": "PackageE Numeric: Hypotenuse 13, leg 5 -> other leg?",
                "options": [],
                "answer_key": {"expected_value": 12, "tolerance": 0.01},
            },
            headers={"X-CSRF-Token": f1_csrf},
        ).json()

        q3 = f1.post(
            "/api/faculty/question-bank",
            json={
                "subject_id": "mathematics",
                "chapter_id": "mathematics_chapter_02",
                "question_type": "short_answer",
                "marks": 5,
                "prompt_text": "PackageE Short: State Pythagoras theorem.",
                "options": [],
                "answer_key": {},
                "rubric": {"keywords": ["right", "hypotenuse", "square"]},
            },
            headers={"X-CSRF-Token": f1_csrf},
        ).json()

        # Faculty1 builds & publishes assessment in cls_std10_a
        ass = f1.post(
            "/api/faculty/assessments",
            json={
                "classroom_id": "cls_std10_a",
                "title": "PackageE Std X Chapter 2 Quiz",
                "kind": "chapter_quiz",
                "subject_id": "mathematics",
                "duration_minutes": 25,
                "question_ids": [q1["question_id"], q2["question_id"], q3["question_id"]],
            },
            headers={"X-CSRF-Token": f1_csrf},
        ).json()
        ass_id = ass["assessment_id"]
        pub = f1.post(f"/api/faculty/assessments/{ass_id}/publish", headers={"X-CSRF-Token": f1_csrf})
        self.assertEqual(pub.status_code, 200)
        self.assertEqual(pub.json()["total_marks"], 10)

        # Student2 (cls_std10_b) CANNOT start cls_std10_a assessment
        self.assertEqual(s2.get(f"/api/student/assessments/{ass_id}/start").status_code, 403)

        # Student1 starts attempt -> answer keys MUST NOT be exposed
        start = s1.get(f"/api/student/assessments/{ass_id}/start")
        self.assertEqual(start.status_code, 200)
        s_data = start.json()
        att_id = s_data["attempt_id"]
        for sq in s_data["questions"]:
            self.assertNotIn("answer_key", sq)
            self.assertNotIn("rubric", sq)

        # Autosave + submit once + reject duplicate submit
        save = s1.post(
            f"/api/student/assessments/attempts/{att_id}/autosave",
            json={"question_id": q1["question_id"], "answer": {"selected_index": 0}},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(save.status_code, 200)

        sub = s1.post(
            f"/api/student/assessments/attempts/{att_id}/submit",
            json={
                "answers": {
                    q1["question_id"]: {"selected_index": 0},
                    q2["question_id"]: {"value": "12"},
                    q3["question_id"]: {"text": "In a right angled triangle square of hypotenuse equals sum of squares of sides"},
                }
            },
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(sub.status_code, 200)
        self.assertNotIn("auto_score", sub.json())
        from backend.database.connection import get_db_connection
        with get_db_connection() as conn:
            self.assertEqual(conn.execute("SELECT auto_score FROM assessment_attempts WHERE attempt_id=?", (att_id,)).fetchone()[0], 10.0)
        dashboard = s1.get("/api/student/dashboard").json()
        self.assertIsNone(next(a for a in dashboard["assigned_assessments"] if a["attempt_id"] == att_id)["final_score"])

        dup = s1.post(
            f"/api/student/assessments/attempts/{att_id}/submit",
            json={"answers": {}},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(dup.status_code, 400)

        # Faculty2 CANNOT grade cls_std10_a attempt; Faculty1 overrides Q3 with mandatory reason & releases
        self.assertEqual(
            f2.post(
                f"/api/faculty/assessments/attempts/{att_id}/grade",
                json={"overrides": [], "release": True},
                headers={"X-CSRF-Token": f2_csrf},
            ).status_code,
            403,
        )
        grade_res = f1.post(
            f"/api/faculty/assessments/attempts/{att_id}/grade",
            json={
                "overrides": [{"question_id": q3["question_id"], "new_marks": 4, "reason": "PackageE test override audit"}],
                "release": True,
            },
            headers={"X-CSRF-Token": f1_csrf},
        )
        self.assertEqual(grade_res.status_code, 200)
        self.assertEqual(grade_res.json()["status"], "released")
        self.assertEqual(grade_res.json()["final_score"], 9.0)

        # Verify announcement, feedback, analytics & CSV export parity
        f1.post(
            "/api/faculty/classrooms/cls_std10_a/announcements",
            json={"title": "PackageE Notice", "body": "Review released scores"},
            headers={"X-CSRF-Token": f1_csrf},
        )
        f1.post(
            "/api/faculty/classrooms/cls_std10_a/feedback",
            json={"student_id": "usr_student1", "subject_id": "mathematics", "message": "PackageE great job on Pythagoras"},
            headers={"X-CSRF-Token": f1_csrf},
        )
        an = f1.get("/api/faculty/classrooms/cls_std10_a/analytics").json()
        s1_row = next(r for r in an["students"] if r["student_id"] == "usr_student1")
        csv_text = f1.get("/api/faculty/classrooms/cls_std10_a/analytics/export").text
        rows = list(csv.DictReader(io.StringIO(csv_text)))
        csv_s1 = next(r for r in rows if r["student_id"] == "usr_student1")
        self.assertEqual(float(csv_s1["assessment_marks_earned"]), float(s1_row["assessment_marks_earned"]))


if __name__ == "__main__":
    unittest.main(verbosity=2)
