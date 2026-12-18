"""Package F Gate Tests: Visual Builders, Safe SymPy, Worksheet Upload/RBAC, Image Cache Replay & Video Unavailability Gating."""
from __future__ import annotations

import base64
import json
import unittest
from unittest.mock import patch

import pymupdf
from fastapi.testclient import TestClient

from backend.config import settings
from backend.database.connection import get_db_connection
from backend.main import app
from backend.services.tools.math_solver import safe_eval_sympy
from backend.services.tools.visual_builder import build_visual_blocks


class _FakeImgResponse:
    status_code = 200
    text = "{}"

    def json(self) -> dict:
        png_1x1 = base64.b64encode(
            b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc```\x00\x00\x00\x04\x00\x01\xf6\x178U\x00\x00\x00\x00IEND\xaeB`\x82"
        ).decode("ascii")
        return {"data": [{"b64_json": png_1x1}]}


class PackageFGateTest(unittest.TestCase):
    @classmethod
    def tearDownClass(cls) -> None:
        with get_db_connection() as conn:
            conn.execute("DELETE FROM media_jobs WHERE prompt_or_spec LIKE 'PackageF%'")
            conn.execute("DELETE FROM attachments WHERE filename LIKE 'packagef%'")
            conn.commit()

    def test_01_visual_builders_and_safe_sympy(self) -> None:
        # Unsafe eval rejected
        self.assertIsNone(safe_eval_sympy("__import__('os').system('echo hi')"))
        ev = safe_eval_sympy("(3^2 + 4^2)")
        self.assertIsNotNone(ev)
        self.assertEqual(float(ev["numeric"]), 25.0)

        # Visual builders M06, M07, H10, H11, History map, Geo weather, Science periodic table
        b_angles = build_visual_blocks("Draw 45-degree, 90-degree, and 120-degree angles", "mathematics")
        self.assertEqual(b_angles[0]["type"], "svg_diagram")
        self.assertEqual(len(b_angles[0]["payload"]["angles"]), 3)

        b_tan = build_visual_blocks("Show a tangent at a circle point", "mathematics")
        self.assertEqual(b_tan[0]["payload"]["kind"], "circle_tangent")

        b_tree = build_visual_blocks("Draw the verified family tree", "history")
        self.assertEqual(b_tree[0]["type"], "family_tree")
        self.assertGreaterEqual(len(b_tree[0]["payload"]["nodes"]), 6)

        b_map = build_visual_blocks("Show the fort map of Kondhana and Raigad", "history")
        self.assertEqual(b_map[0]["type"], "map_view")
        self.assertEqual(b_map[0]["payload"]["kind"], "history_map")

        b_geo = build_visual_blocks("Demonstrate wind and pressure belt", "geography")
        self.assertEqual(b_geo[0]["payload"]["kind"], "weather_simulation")

        b_sci = build_visual_blocks("Show periodic classification table", "science_1")
        self.assertEqual(b_sci[0]["type"], "science_diagram")

    def test_02_worksheet_upload_security_and_cross_user_rbac(self) -> None:
        s1 = TestClient(app)
        s1_csrf = s1.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"}).json()["csrf_token"]
        s2 = TestClient(app)
        s2.post("/api/auth/login", json={"username": "student2", "password": "Student@123", "portal": "student"})

        # Reject unsafe HTML MIME
        bad = s1.post(
            "/api/attachments/upload",
            files={"file": ("packagef_xss.html", b"<script>alert(1)</script>", "text/html")},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(bad.status_code, 400)

        # Build a genuine tiny 1-page PDF in memory and extract cleanly via PyMuPDF
        doc = pymupdf.open()
        p = doc.new_page()
        p.insert_text((72, 72), "Pythagoras theorem: a^2 + b^2 = c^2 for a=5, b=12.")
        pdf_bytes = doc.tobytes()
        doc.close()

        ok_pdf = s1.post(
            "/api/attachments/upload",
            files={"file": ("packagef_worksheet.pdf", pdf_bytes, "application/pdf")},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(ok_pdf.status_code, 200)
        body = ok_pdf.json()
        self.assertIn("Pythagoras theorem", body["extracted_text"])
        att_id = body["attachment_id"]

        # Student2 forbidden from reading Student1's worksheet attachment
        self.assertEqual(s2.get(f"/api/attachments/{att_id}").status_code, 403)
        self.assertEqual(s1.get(f"/api/attachments/{att_id}").status_code, 200)

    def test_03_media_jobs_cache_and_honest_unavailability(self) -> None:
        s1 = TestClient(app)
        s1_csrf = s1.post("/api/auth/login", json={"username": "student1", "password": "Student@123", "portal": "student"}).json()["csrf_token"]

        # Narrated video when ffmpeg missing -> honest 'unavailable' + storyboard caption file
        vid = s1.post(
            "/api/media/jobs",
            json={"job_type": "video_narrated", "prompt_or_spec": "PackageF Monsoon wind circulation"},
            headers={"X-CSRF-Token": s1_csrf},
        )
        self.assertEqual(vid.status_code, 200)
        self.assertEqual(vid.json()["status"], "unavailable")
        self.assertIn("FFmpeg", vid.json()["error_message"])

        # Phase 1 must not transmit student prompts even with old credentials.
        with patch.object(settings,"xai_api_key","test-only"), patch("httpx.Client.post") as post:
            for _ in range(2):
                image = s1.post("/api/media/jobs", json={"job_type":"image_gen","prompt_or_spec":"Raigad Fort schematic"},
                                headers={"X-CSRF-Token":s1_csrf})
                self.assertEqual(image.status_code, 200)
                self.assertEqual(image.json()["status"], "unavailable")
                self.assertFalse(image.json()["replayed_from_cache"])
            post.assert_not_called()
        self.assertTrue(s1.get(vid.json()["asset_path"]).json()["caption_track"])
        self.assertEqual(TestClient(app).get(vid.json()["asset_path"]).status_code,401)


if __name__ == "__main__":
    unittest.main(verbosity=2)
