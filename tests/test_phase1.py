"""All provider outputs in this module are explicit test fixtures."""
import json
import os
import time
import unittest
from pathlib import Path
from unittest.mock import patch
import httpx
import pymupdf
from fastapi.testclient import TestClient
from backend.config import settings
from backend.main import app
from backend.services.models.gateway import ModelGateway, ModelGatewayError, get_model_gateway
from backend.services.orchestrator import _learner_text
from backend.services.catalog import get_all_subjects
from backend.services.knowledge.hybrid_retriever import get_hybrid_retriever

def login(role):
    c=TestClient(app)
    r=c.post("/api/auth/login",json=dict(username=role,password=role.capitalize()+"@123",portal=role))
    c.headers["X-CSRF-Token"]=r.json()["csrf_token"]
    return c

class Submission(unittest.TestCase):
    def test_science_followup(self):
        from backend.services.models.planner import resolve_standalone_query
        recent = [{"role":"user","content":"Explain gravitation"},{"role":"user","content":"Give its equation"}]
        self.assertIn("gravitation",resolve_standalone_query("Show a numerical example", recent)[0])

    def test_story_reading_restore(self):
        from backend.services.history_service import _SESSIONS, _reading_stages, get_all_lessons
        for lesson in get_all_lessons():
            stages=_reading_stages(lesson)
            self.assertGreaterEqual(len({x.stage_id for x in stages}),5)
        c=login("student")
        start="/api/history/session/start"
        sid=c.get(start).json()["session_id"]
        def act(kind="choice",**params):
            r=c.post("/api/history/action",json=dict(session_id=sid,action_type=kind,**params))
            self.assertEqual(r.status_code,200)
            self.assertNotIn("correct_index",r.text)
            return r.json()
        self.assertNotIn("correct_index",c.get("/api/history/map").text)
        lesson=act("select_lesson",lesson_id="HIST_L10")
        stage=act(choice_id=lesson["choices"][0]["id"])
        self.assertNotEqual(lesson["narration"],stage["narration"])
        self.assertTrue(stage["citations"])
        self.assertEqual(c.post("/api/history/ask",json=dict(session_id=sid,question="hello")).status_code,200)
        _SESSIONS.pop(sid,None)
        restored=act("return_to_lesson")
        self.assertEqual(restored["narration"],stage["narration"])
        self.assertEqual(restored["choices"],stage["choices"])
        quiz=act(choice_id="quiz")
        self.assertTrue(quiz["quiz"]["options"])
        self.assertNotIn("explanation",quiz["quiz"])
        self.assertTrue(act("quiz_answer",selected_index=0)["quiz_feedback"])

    def test_cosine_rule(self):
        from backend.services.tools.math_solver import solve_math_query
        for angle, square in [(60,13),(90,25),(120,37)]:
            solution=solve_math_query(f"3 cm and 4 cm with an included angle of {angle}°")
            self.assertAlmostEqual(float(solution["result"])**2,square,places=4)

    def test_final_format(self):
        self.assertEqual(_learner_text(r"\(AB^{2} = 4 \times 5\)【EV_2】"), "AB² = 4 × 5[EV_2]")
        from backend.services.tools.math_solver import solve_math_query
        self.assertEqual(solve_math_query("Draw Apollonius median theorem")["result"],"AM = √17")

    def test_language_override(self):
        from backend.services.models.planner import _detect_language
        self.assertEqual(_detect_language("Translate into English", "hi"),"en")
        self.assertEqual(_detect_language("या धड्याचा सारांश सांगा"),"mr")

    def test_groq_schema(self):
        response=httpx.Response(200,json={"choices":[{"message":{"content":json.dumps({"answer":"Hello!"})},"finish_reason":"stop"}]})
        with patch.object(settings,"groq_api_key","fixture-only"),patch.object(settings,"groq_model","openai/gpt-oss-120b"),patch.object(httpx.Client,"post",return_value=response) as send:
            self.assertEqual(ModelGateway().generate([{"role":"user","content":"Hi"}]).content,"Hello!")
            self.assertTrue(send.call_args.kwargs["json"]["response_format"]["json_schema"]["strict"])
            send.side_effect=[httpx.Response(400,json={"error":{"code":"json_validate_failed"}}),response]
            self.assertEqual(ModelGateway().generate([{"role":"user","content":"Hi"}]).content,"Hello!")
            self.assertEqual(send.call_count,3)

    def test_transport(self):
        messages=[{"role":"user","content":"Hello"}]
        self.assertFalse(TestClient(app).get("/api/health").json()["llm_ready"])
        with patch.object(settings,"groq_api_key","fixture-only"),patch.object(settings,"groq_model","fixture-model"):
            for status,code in [(401,"AUTH_INVALID"),(403,"AUTH_INVALID"),(404,"MODEL_UNAVAILABLE"),(429,"QUOTA_EXHAUSTED"),(503,"UPSTREAM_ERROR"),(200,"MALFORMED_OUTPUT"),(0,"TIMEOUT")]:
                with patch.object(httpx.Client,"post",return_value=httpx.Response(status,json={}),side_effect=httpx.TimeoutException("timeout") if not status else None) as send:
                    with self.assertRaises(ModelGatewayError) as error:
                        ModelGateway().generate(messages)
                    self.assertEqual(error.exception.code,code)
                    self.assertEqual(send.call_count,2 if status==503 else 1)
                    self.assertEqual(send.call_args.args[0],"https://api.groq.com/openai/v1/chat/completions")
                    self.assertEqual(send.call_args.kwargs["json"]["messages"],messages)
                    self.assertEqual(send.call_args.kwargs["json"]["model"],"fixture-model")
            for legacy in ("kimi","grok","gemini","ollama","cloudflare"):
                with self.assertRaises(ModelGatewayError) as failure:
                    ModelGateway().generate(messages,provider=legacy)
                self.assertEqual(failure.exception.code,"PROVIDER_DISABLED")

    def test_render_and_scope(self):
        from backend.services.models.gateway import NormalizedModelResponse
        c=login("student")
        for bad in ("<think>unfinished",'<svg onload="x"></svg>',"System: private",'{"unknown":1}', '{"answer":'):
            self.assertFalse(_learner_text(bad))
        self.assertEqual(_learner_text('{"answer":"नमस्कार!"}'),"नमस्कार!")
        def fixture(text):
            return NormalizedModelResponse(content=text,model_id="fixture",provider="groq")
        req=dict(scope={"subject_id":"history"},text="Hello",persona_id="shivaji_maharaj")
        with patch.object(get_model_gateway(),"generate",side_effect=[fixture('{"bad":'),fixture("Hello! How can I help?")]) as gen:
            r=c.post("/api/v2/chat",json=req).json()
            self.assertEqual(gen.call_count,2)
            self.assertEqual([m["role"] for m in gen.call_args_list[0].kwargs["messages"]],["system","user"])
            self.assertFalse(r["citations"] or r["actions"])
            self.assertEqual(r["blocks"][0]["payload"]["markdown"],"Hello! How can I help?")
        bad=dict(req,conversation_id=r["conversation_id"],persona_id="jijamata")
        self.assertEqual(c.post("/api/v2/chat",json=bad).status_code,403)
        bad=dict(req,scope=dict(subject_id="history",chapter_id="mathematics_chapter_01"))
        self.assertIn(c.post("/api/v2/chat",json=bad).status_code,[400,403])
        q=dict(scope={"subject_id":"mathematics"},text="Find the hypotenuse if legs are 6 and 8 cm",persona_id="maths_guide")
        r=c.post("/api/v2/chat",json=q).json()
        self.assertEqual(r["blocks"][2]["payload"]["hypotenuse"],10)
        self.assertEqual(r["blocks"][1]["payload"]["steps"][1],"c² = 6² + 8² = 100")
        hint=c.post("/api/v2/chat",json=dict(q,text="Hint only: "+q["text"])).json()
        self.assertEqual(len(hint["blocks"]),1)
        self.assertNotIn("10",hint["blocks"][0]["payload"]["markdown"])
        cid=r["conversation_id"]
        path="/api/v2/conversations/"+cid
        self.assertTrue(c.patch(path,json={"title":"Triangle revision"}).is_success)
        self.assertIn(cid,[x["conversation_id"] for x in c.get("/api/v2/conversations?q=Triangle%20revision").json()["conversations"]])
        self.assertEqual(c.get(path).json()["messages"][-1]["blocks"],r["blocks"])
        self.assertEqual(c.delete(path).status_code,200)
        self.assertEqual(c.get(path).status_code,404)
        self.assertEqual(c.post("/api/auth/logout").status_code,200)
        self.assertEqual(c.get("/api/student/dashboard").status_code,401)

    def test_corpus(self):
        rows=[]
        ret=get_hybrid_retriever()
        for book in get_all_subjects():
            for ch in book.chapters:
                start=time.perf_counter()
                r=ret.retrieve(ch.title,book.subject_id,ch.chapter_id,"maharashtra_ssc",book.standard,top_k=4)
                rows.append(dict(chapter=ch.chapter_id,title=ch.title,ms=round(1000*(time.perf_counter()-start)),
                    pages=[c.physical_page for c in r["citations"]], degraded=r["retrieval_degraded"],
                    scoped=all(c.chapter_id==ch.chapter_id for c in r["citations"]),available=ch.available))
        Path("reports/SUBMISSION_PHASE1/corpus.json").write_text(json.dumps(rows,indent=2,ensure_ascii=False),encoding="utf8")
        self.assertEqual(len(rows),108)
        self.assertEqual([r["chapter"] for r in rows if not (r["available"] and r["pages"] and all(r["pages"]) and r["scoped"] and not r["degraded"])],[])

    def test_material(self):
        if settings.database_path.name!="test.db":
            self.skipTest("Use scripts/phase1_test.py with copied data.")
        f=login("faculty")
        c=login("student")
        with pymupdf.open() as doc:
            doc.new_page().insert_text((50,80),"Practice notes. The diagonal of a rectangle is the hypotenuse of a right triangle. "*3)
            pdf=doc.tobytes()
        files={"file":("revision.pdf",pdf,"application/pdf")}
        attachment=c.post("/api/attachments/upload",files=files)
        self.assertIn("hypotenuse",attachment.json()["extracted_text"])
        self.assertEqual(c.post("/api/attachments/upload",files={"file":("bad.pdf",b"x","application/pdf")}).status_code,400)
        r=f.post("/api/faculty/upload",data=dict(subject_id="mathematics",class_number=4,chapter_number=2,chapter_name="Revision notes",background="false",classroom_id="cls_demo_std4"),files=files)
        self.assertEqual(r.status_code,200,r.text[:250])
        self.assertEqual(r.json()["status"],"indexed",r.json()["message"])
        self.assertEqual(r.json()["resource"]["chapter_id"],"mathematics_chapter_02")
        rid=r.json()["resource"]["resource_id"]
        def search(user):
            hits=get_hybrid_retriever().retrieve("diagonal of a rectangle hypotenuse", "mathematics","mathematics_chapter_02",user_id=user,top_k=5)
            return [c for c in hits["citations"] if c.source_id==rid]
        self.assertFalse(search("usr_demo_student"))
        def review(status):
            response=f.post("/api/faculty/uploads/"+rid+"/review",json={"review_status":status})
            self.assertEqual(response.status_code,200)
        review("approved")
        hits=search("usr_demo_student")
        self.assertTrue(hits)
        self.assertFalse(search("unknown"))
        self.assertEqual(c.get(hits[0].preview_url).status_code,200)
        review("revoked")
        self.assertFalse(search("usr_demo_student"))
        self.assertEqual(c.get(hits[0].preview_url).status_code,403)

    def test_draft_and_revision(self):
        from backend.services.models.gateway import NormalizedModelResponse
        f=login("faculty")
        c=login("student")
        path="/api/faculty/question-bank/draft"
        req={"subject_id":"mathematics","chapter_id":"mathematics_chapter_02"}
        self.assertEqual(f.post(path,json=req).status_code,503)
        self.assertEqual(c.post(path,json=req).status_code,403)
        fixture=dict(question="Which is the longest side of a right triangle?",options=["Hypotenuse","Shorter leg"],
                     correct_index=0,explanation="The hypotenuse lies opposite the right angle.",evidence=1)
        gw=get_model_gateway()
        with patch.object(gw,"configured",return_value=True),patch.object(gw,"generate",return_value=NormalizedModelResponse(
             content=json.dumps(fixture),provider="groq",model_id="test-only")):
            draft=f.post(path,json=req)
            self.assertEqual(draft.status_code,200,draft.text[:160])
            self.assertEqual(draft.json()["citation"]["chapter_id"],req["chapter_id"])
        chat=c.post("/api/v2/chat",json=dict(scope=req,persona_id="maths_guide",text="Quiz me")).json()
        self.assertEqual(chat["blocks"][-1]["type"],"quiz")
        path="/api/student/revision/"+req["chapter_id"]
        item=c.get(path).json()["items"][0]
        self.assertNotIn("key",item)
        for choice in item["choices"]:
            grade=c.post(path,json=dict(stage=item["stage"],choice=choice)).json()
            if grade["correct"]:break
        self.assertIn(item["stage"],c.get(path).json()["visited"])
        self.assertTrue(c.post("/api/student/recall",json=dict(a=3,b=4,operation="percent",answer="75")).json()["correct"])
        self.assertFalse(c.post("/api/student/recall",json=dict(a=7,b=8,operation="multiply",answer="54")).json()["correct"])
