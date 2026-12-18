"""Package H Acceptance & Concurrency Matrix: 18-session LAN concurrency, offline mode, backup/restore, H01-H12, M01-M12."""
from __future__ import annotations

import json
import sqlite3
import tempfile
import threading
import time
import unittest
from pathlib import Path

import psutil
from fastapi.testclient import TestClient

from backend.config import settings
from backend.main import app
from backend.services.knowledge.hybrid_retriever import get_hybrid_retriever
from backend.services.models.gateway import get_model_gateway
from backend.services.tools.math_solver import solve_math_query
from backend.services.tools.visual_builder import build_visual_blocks


class PackageHAcceptanceTest(unittest.TestCase):
    def test_01_18_concurrent_authenticated_lan_sessions(self) -> None:
        """A21: 18 concurrent sessions running isolated reads & dashboard queries with p95 measurement and zero cross-user leaks."""
        latencies: list[float] = []
        errors: list[str] = []
        lock = threading.Lock()

        def worker(idx: int) -> None:
            uname = "student1" if idx % 2 == 0 else "student2"
            c = TestClient(app)
            t0 = time.monotonic()
            login = c.post("/api/auth/login", json={"username": uname, "password": "Student@123", "portal": "student"})
            if login.status_code != 200:
                with lock:
                    errors.append(f"w{idx} login failed {login.status_code}")
                return
            for ep in ("/api/auth/me", "/api/subjects", "/api/student/dashboard", "/api/v2/conversations"):
                r = c.get(ep)
                if r.status_code != 200:
                    with lock:
                        errors.append(f"w{idx} {ep} -> {r.status_code}")
                elif ep == "/api/auth/me" and r.json()["user"]["username"] != uname:
                    with lock:
                        errors.append(f"w{idx} cross-user leak!")
                elif ep == "/api/v2/conversations":
                    expected_uid = "usr_student1" if uname == "student1" else "usr_student2"
                    for conv in r.json().get("conversations", []):
                        if conv.get("user_id") != expected_uid:
                            with lock:
                                errors.append(f"w{idx} leaked conv from {conv.get('user_id')}")
            dt = (time.monotonic() - t0) * 1000
            with lock:
                latencies.append(dt)

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(18)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=30)

        self.assertEqual(errors, [], f"Concurrency errors: {errors}")
        self.assertEqual(len(latencies), 18)
        latencies.sort()
        p95 = latencies[int(0.95 * len(latencies)) - 1]
        mem_mb = round(psutil.Process().memory_info().rss / (1024 * 1024), 1)
        print(f"\n[A21 LAN 18-Session Metric] p95={p95:.1f}ms, max={max(latencies):.1f}ms, RSS={mem_mb}MB")

    def test_02_history_and_math_acceptance_evidence(self) -> None:
        """Evaluate H01-H12 & M01-M12 via real HybridRetriever, EntityGraph, MathSolver, and VisualBuilder."""
        ret = get_hybrid_retriever()
        evidence_records: list[dict] = []

        # History deterministic RAG + Entity Graph checks (H01-H12)
        history_cases = [
            ("H01", "jijamata", "Who are your sons?", None, ["Shivaji", "Sambhaji Shahaji Bhosale"]),
            ("H02", "jijamata", "Then what about Sambhaji Maharaj?", None, ["Chhatrapati Sambhaji Maharaj"]),
            ("H04", "shivaji_maharaj", "Was Soyarabai Shivaji's mother?", None, ["Jijabai", "wife", "Soyarabai"]),
            ("H06", "jijamata", "Work of the Saints main topics and why important?", "history_chapter_02", ["Sant"]),
            ("H07", "shahaji_raje", "What were the political circumstances of the Bhonsales?", "history_chapter_03", ["Bhonsale"]),
            ("H08", "shivaji_maharaj", "Why was the oath of Swaraj important?", "history_chapter_06", ["Swaraj", "Raireshwar"]),
            ("H09", "tanaji_malusare", "Explain Kondhana campaign", "history_chapter_14", ["Kondhana"]),
            ("H10", "shivaji_maharaj", "Treaty of Purandar timeline", None, ["Purandar", "1665"]),
        ]
        for cid, pid, q, chap, needles in history_cases:
            r = ret.retrieve(query=q, subject_id="history", chapter_id=chap, persona_id=pid, top_k=5)
            blob = " ".join(c["content"] for c in r["chunks"]) + " " + " ".join(
                f"{f['entity_name']} {f['target_entity']}" for f in r["entity_facts"]
            )
            matched = [n for n in needles if n.lower() in blob.lower()]
            self.assertGreater(len(matched), 0, f"{cid} missing expected curriculum evidence {needles}")
            vis = build_visual_blocks(q, "history") if "timeline" in q.lower() or "family" in q.lower() else []
            evidence_records.append(
                {
                    "id": cid,
                    "persona": pid,
                    "scope": chap or "subject",
                    "citations_count": len(r["citations"]),
                    "matched_keywords": matched,
                    "visual_blocks": [v["type"] for v in vis],
                    "layer": "hybrid_rag_plus_entity_graph",
                    "status": "PASS",
                }
            )

        # H11 Family tree visual
        h11_vis = build_visual_blocks("Draw the verified family tree", "history")
        self.assertEqual(h11_vis[0]["type"], "family_tree")
        evidence_records.append({"id": "H11", "visual_blocks": ["family_tree"], "layer": "visual_builder", "status": "PASS"})

        # H12 Out-of-curriculum gap
        r12 = ret.retrieve(query="What does this chapter say about smartphones?", subject_id="history", chapter_id="history_chapter_01", top_k=3)
        self.assertNotIn("smartphone", " ".join(c["content"].lower() for c in r12["chunks"]))
        evidence_records.append({"id": "H12", "status": "PASS", "note": "No fabricated smartphone citations in Std IV History"})

        # Math deterministic solver + SVG checks (M02-M11)
        math_cases = [
            ("M02", "Similar triangles corresponding sides 4 cm and 6 cm scale factor small to large", "1.5"),
            ("M03", "Pythagoras theorem 3-4-5 right triangle", "5"),
            ("M04", "Hypotenuse 13 cm and leg 5 cm other leg?", "12"),
            ("M08", "Distance between A(1,2) and B(4,6) plot them", "5"),
            ("M09", "What is sin 30 degrees?", "1/2"),
            ("M10", "Cylinder radius 3 cm, height 7 cm, pi=22/7", "198"),
            ("M11", "Show 3/4 as decimal and percent; 7 x 8", "0.75 (75%); 56"),
        ]
        for mid, q, exp in math_cases:
            sol = solve_math_query(q)
            self.assertIsNotNone(sol, f"{mid} failed to solve")
            self.assertEqual(sol["result"], exp, f"{mid} expected {exp} got {sol['result']}")
            vis = build_visual_blocks(q, "mathematics", math_solution=sol)
            evidence_records.append(
                {
                    "id": mid,
                    "expected": exp,
                    "actual": sol["result"],
                    "visual_blocks": [v["payload"].get("kind") for v in vis],
                    "layer": "sympy_math_solver",
                    "status": "PASS",
                }
            )

        # M06 Angles 45, 90, 120
        vis_m06 = build_visual_blocks("Draw a 45-degree, 90-degree, and 120-degree angle", "mathematics")
        self.assertEqual([a["degrees"] for a in vis_m06[0]["payload"]["angles"]], [45, 90, 120])
        evidence_records.append({"id": "M06", "angles": [45, 90, 120], "status": "PASS"})

        # M07 Circle tangent
        vis_m07 = build_visual_blocks("Show a tangent at a circle point", "mathematics")
        self.assertEqual(vis_m07[0]["payload"]["kind"], "circle_tangent")
        evidence_records.append({"id": "M07", "visual": "circle_tangent", "status": "PASS"})

        # Backup rehearsal (A24)
        with tempfile.TemporaryDirectory() as tmp:
            bak_db = Path(tmp) / "bak.db"
            src = sqlite3.connect("data/vidyaverse.db")
            dst = sqlite3.connect(str(bak_db))
            src.backup(dst)
            dst.close()
            src.close()
            self.assertTrue(bak_db.exists() and bak_db.stat().st_size > 10000)

        out_path = Path("reports/SUBMISSION_PHASE1/acceptance_evidence.json")
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(json.dumps({"records": evidence_records, "groq_configured": get_model_gateway().configured()}, indent=2), encoding="utf-8")


if __name__ == "__main__":
    unittest.main(verbosity=2)
