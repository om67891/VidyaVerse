"""
VidyaVerse Step 3 Comprehensive Test & Verification Suite
=========================================================
Tests:
1. Navigation & Catalog Reachability (N1-N9, Journey A for all 8 subjects)
2. Vectorstore Integrity across all 9 ChromaDB collections
3. Four Core History Personas (Jijamata, Shivaji, Shahaji, Tanaji) & Permissions (HTTP 403/200)
4. Dynamic Action Recommendation Engine (Allowlist, Contextual Variations, Evidence Awareness)
5. Historical Accuracy, Citations & Cross-Subject Boundary Enforcement (Zero citations on refusals)
6. Mathematics Diagram Generation & Schema Validity
7. Security, Prompt Leakage Suppression & Model Non-Thinking Mode
8. Multi-turn Session & Action Execution Continuity
"""

import sys
import os
import json
import time
from pathlib import Path

# Root directory configuration
ROOT_DIR = Path(r"c:\Users\spyte\Desktop\ChatBot_POC")
sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import chromadb
from chromadb.config import Settings
from backend.services.catalog import get_all_subjects, get_subject_by_id, get_chapter
from backend.services.persona_manager import get_persona_manager
from backend.services.rag import (
    classify_query_domain,
    route_intent,
    generate_math_visualization,
    filter_supporting_sources,
)
from backend.services.recommendation_service import (
    ALLOWLISTED_ACTION_IDS,
    get_recommendations_for_response,
)
from backend.services.history_service import (
    get_or_create_session,
    process_lesson_action,
    handle_custom_question,
    get_persona_info,
)
from backend.services.history_map import get_lesson, get_all_lessons

test_results = {}
test_details = []

def run_test(test_id: str, desc: str, fn):
    print(f"\n[{test_id}] {desc}...")
    t0 = time.time()
    try:
        fn()
        elapsed = time.time() - t0
        print(f"  ✓ {test_id} PASSED ({elapsed:.3f}s)")
        test_results[test_id] = "PASSED"
        test_details.append({"id": test_id, "desc": desc, "status": "PASSED", "time_sec": round(elapsed, 3)})
    except AssertionError as e:
        elapsed = time.time() - t0
        print(f"  ✗ {test_id} FAILED: {e}")
        test_results[test_id] = f"FAILED: {e}"
        test_details.append({"id": test_id, "desc": desc, "status": "FAILED", "error": str(e), "time_sec": round(elapsed, 3)})
    except Exception as e:
        elapsed = time.time() - t0
        print(f"  ✗ {test_id} ERROR: {e}")
        test_results[test_id] = f"ERROR: {e}"
        test_details.append({"id": test_id, "desc": desc, "status": "ERROR", "error": str(e), "time_sec": round(elapsed, 3)})


# ── TEST SUITE EXECUTION ──────────────────────────────────────────────────────

print("=" * 80)
print("STARTING VIDYAVERSE STEP 3 COMPREHENSIVE VERIFICATION SUITE")
print("=" * 80)

# T01: All 8 Subjects & Chapter Manifest Reachability
def test_all_subjects():
    subs = get_all_subjects()
    sub_map = {s.subject_id: s for s in subs}
    expected = ["history", "mathematics", "evs", "geography", "science_1", "science_2", "hindi", "marathi"]
    for sid in expected:
        assert sid in sub_map, f"Subject {sid} missing from catalog"
        s = sub_map[sid]
        assert s.available is True, f"Subject {sid} marked unavailable"
        assert len(s.chapters) > 0, f"Subject {sid} has 0 chapters"
    print(f"    Verified {len(subs)} subjects with 100% availability.")
run_test("T01_SUBJECT_CATALOG", "Verify all 8 subjects and chapter manifests", test_all_subjects)


# T02: Vectorstore Collections & Integrity
def test_vectorstore():
    client = chromadb.PersistentClient(
        path=str(ROOT_DIR / "vectorstore" / "class5_chatbot"),
        settings=Settings(anonymized_telemetry=False)
    )
    colls = client.list_collections()
    coll_names = [c.name for c in colls]
    expected_colls = [
        "history_master", "mathematics_master", "class5_evs_chapters",
        "geography_master", "science1_master", "science2_master",
        "hindi_master", "marathi_master", "class5_history_chapter1"
    ]
    for cname in expected_colls:
        assert cname in coll_names, f"ChromaDB collection {cname} missing"
        count = client.get_collection(cname).count()
        assert count > 0, f"Collection {cname} is empty"
        print(f"    Collection {cname:24}: {count} chunks")
run_test("T02_VECTORSTORE_INTEGRITY", "Verify all 9 ChromaDB collections and records", test_vectorstore)


# T03: Four Core History Personas Registry & Hierarchy
def test_history_personas():
    pm = get_persona_manager()
    personas = pm.list_personas(subject_id="history")
    p_ids = [p.persona_id for p in personas]
    expected_ids = {"jijamata", "shivaji_maharaj", "shahaji_raje", "tanaji_malusare"}
    
    # Must contain exactly the 4 approved personas
    assert set(p_ids) == expected_ids, f"Expected History personas {expected_ids}, got {set(p_ids)}"
    
    # Check General Tutor vs Chapter Characters
    jijamata = pm.get_persona("jijamata")
    assert jijamata["persona_type"] == "general_tutor"
    assert len(jijamata["relevant_chapter_ids"]) == 18, "Jijamata must cover all 18 history chapters"
    
    shivaji = pm.get_persona("shivaji_maharaj")
    assert shivaji["persona_type"] == "chapter_specific"
    assert "history_chapter_04" in shivaji["relevant_chapter_ids"]
    assert "history_chapter_01" not in shivaji["relevant_chapter_ids"]
    
    shahaji = pm.get_persona("shahaji_raje")
    assert shahaji["persona_type"] == "chapter_specific"
    assert "history_chapter_03" in shahaji["relevant_chapter_ids"]
    assert "history_chapter_07" not in shahaji["relevant_chapter_ids"]
    
    tanaji = pm.get_persona("tanaji_malusare")
    assert tanaji["persona_type"] == "chapter_specific"
    assert "history_chapter_14" in tanaji["relevant_chapter_ids"]
    assert "history_chapter_01" not in tanaji["relevant_chapter_ids"]
    
    # Check avatar paths exist
    for pid in expected_ids:
        p = pm.get_persona(pid)
        av_path = p.get("avatar_path", "")
        clean_av = av_path.lstrip("/")
        full_av_path = ROOT_DIR / "frontend" / "public" / clean_av
        assert full_av_path.exists(), f"Avatar file missing for {pid}: {full_av_path}"
run_test("T03_HISTORY_PERSONAS", "Verify Four Core History Personas & Avatar Files", test_history_personas)


# T04: Server-Side Persona Permission Enforcement (HTTP 403 / 200)
def test_persona_permissions():
    pm = get_persona_manager()
    
    # 1. Jijamata (General Tutor) allowed everywhere in History
    ok, _, code = pm.validate_persona_authorization("jijamata", "history", "history_chapter_01")
    assert ok and code == 200, "Jijamata should be authorized in Ch 1"
    ok, _, code = pm.validate_persona_authorization("jijamata", "history", "history_chapter_14")
    assert ok and code == 200, "Jijamata should be authorized in Ch 14"
    
    # 2. Shivaji Maharaj restricted: Allowed Ch 4-18, Forbidden Ch 1-3
    ok, _, code = pm.validate_persona_authorization("shivaji_maharaj", "history", "history_chapter_01")
    assert not ok and code == 403, f"Shivaji should be 403 in Ch 1, got code={code}"
    ok, _, code = pm.validate_persona_authorization("shivaji_maharaj", "history", "history_chapter_04")
    assert ok and code == 200, f"Shivaji should be 200 in Ch 4, got code={code}"
    
    # 3. Shahaji Raje restricted: Allowed Ch 3, Forbidden Ch 1, 2, 7+
    ok, _, code = pm.validate_persona_authorization("shahaji_raje", "history", "history_chapter_03")
    assert ok and code == 200, f"Shahaji should be 200 in Ch 3, got code={code}"
    ok, _, code = pm.validate_persona_authorization("shahaji_raje", "history", "history_chapter_10")
    assert not ok and code == 403, f"Shahaji should be 403 in Ch 10, got code={code}"
    
    # 4. Tanaji Malusare restricted: Allowed Ch 6 & 14, Forbidden Ch 1-5, 7-13
    ok, _, code = pm.validate_persona_authorization("tanaji_malusare", "history", "history_chapter_14")
    assert ok and code == 200, f"Tanaji should be 200 in Ch 14, got code={code}"
    ok, _, code = pm.validate_persona_authorization("tanaji_malusare", "history", "history_chapter_01")
    assert not ok and code == 403, f"Tanaji should be 403 in Ch 1, got code={code}"
    
    # 5. Cross-subject persona rejection
    ok, _, code = pm.validate_persona_authorization("aryabhata", "history", "history_chapter_01")
    assert not ok and code == 403, "Aryabhata must be rejected in History"
run_test("T04_PERSONA_PERMISSIONS", "Verify Server-Side HTTP 403/200 Persona Authorization", test_persona_permissions)


# T05: Dynamic Follow-Up Recommendations & Catalogue Allowlist
def test_dynamic_recommendations():
    # 1. Military strategy scenario
    rec_strat = get_recommendations_for_response(
        query="What strategy did Shivaji use at Pratapgad against Afzalkhan?",
        answer="Shivaji Maharaj chose the dense jawali forest and Pratapgad fort to neutralize Afzalkhan's superior artillery and cavalry.",
        subject_id="history",
        persona={"persona_id": "shivaji_maharaj"},
        sources=[{"chapter_title": "Pratapgad makes History", "page_number": 33}],
    )
    assert rec_strat.heading in ["Strategic Choices & Next Steps", "Explore This Event"]
    action_ids_strat = [a.action_id for a in rec_strat.actions]
    assert "explore_causes" in action_ids_strat or "what_happened_next" in action_ids_strat
    assert "view_textbook_evidence" in action_ids_strat, "Must include evidence review when sources exist"
    
    # Validate every action_id is in allowlist
    for a in rec_strat.actions:
        assert a.action_id in ALLOWLISTED_ACTION_IDS, f"Invalid action_id: {a.action_id}"
        assert len(a.label) > 0 and len(a.prompt) > 0
    
    # 2. Uncertainty / folklore scenario without evidence
    rec_uncert = get_recommendations_for_response(
        query="Is the exact conversation between Shivaji and Jijabai recorded?",
        answer="Private conversations are unrecorded in contemporary historical documents.",
        subject_id="history",
        persona={"persona_id": "jijamata"},
        sources=[],
    )
    action_ids_uncert = [a.action_id for a in rec_uncert.actions]
    assert "view_textbook_evidence" not in action_ids_uncert, "Must NOT offer evidence review when sources are empty"
    assert rec_uncert.heading in ["Explore the Evidence", "Check Your Understanding", "Reflections on Swaraj"]
    
    # 3. Consecutive-turn variation
    rec_turn2 = get_recommendations_for_response(
        query="What strategy did Shivaji use?",
        answer="He prepared ambush routes.",
        subject_id="history",
        persona={"persona_id": "shivaji_maharaj"},
        sources=[{"chapter_title": "Pratapgad", "page_number": 34}],
        recent_action_ids=["explore_causes", "what_happened_next"],
    )
    # The first action should avoid immediate recent duplicates
    turn2_first = rec_turn2.actions[0].action_id
    assert turn2_first not in ["explore_causes", "what_happened_next"], f"Turn 2 repeated recent action: {turn2_first}"
run_test("T05_DYNAMIC_RECOMMENDATIONS", "Verify Recommendation Catalogue, Dynamic Heading & De-duplication", test_dynamic_recommendations)


# T06: Action Execution in History Guided Experience
def test_action_execution():
    session = get_or_create_session("test_exec_sess_1")
    
    # Process a choice mapped to an allowlisted action
    state = process_lesson_action(
        session_id=session.session_id,
        action={
            "action_type": "choice",
            "choice_id": "explore_causes",
        }
    )
    assert state.current_stage == "CUSTOM_ANSWER"
    assert len(state.narration) > 20, "Narration must contain generated answer"
    assert len(state.choices) > 0, "Must provide follow-up choices"
    
    # Test return to lesson
    return_state = process_lesson_action(
        session_id=session.session_id,
        action={
            "action_type": "return_to_lesson",
            "choice_id": "return",
        }
    )
    assert return_state.current_stage in ("INTRO", "STORY", "CHOICE", "STAGE_1"), f"Expected return to story stage, got {return_state.current_stage}"
run_test("T06_ACTION_EXECUTION", "Verify Recommended Action Execution and Return Flow", test_action_execution)


# T07: Domain Boundary Enforcement & Zero Citations on Refusal
def test_domain_boundaries():
    # 1. Ask Mathematics question in History
    intent, passages, _, flags = route_intent(
        message="Calculate the square root of 144 using prime factorization",
        history=[],
        chapter_id="history_chapter_01",
        chapter_title="Maharashtra before Shivaji",
        subject_id="history",
    )
    assert intent == "cross_subject_refusal", f"Expected cross_subject_refusal, got {intent}"
    assert flags.get("cross_subject_refusal") is True
    
    # Filter citations on refusal
    sources = filter_supporting_sources(passages, intent, flags)
    assert len(sources) == 0, f"Cross-subject refusal must have exactly 0 citations, got {len(sources)}"
    
    # 2. Ask Science question in History
    intent2, passages2, _, flags2 = route_intent(
        message="What is photosynthesis and how do chlorophyll molecules capture sunlight?",
        history=[],
        chapter_id="history_chapter_04",
        chapter_title="Shivaji’s Childhood",
        subject_id="history",
    )
    assert intent2 == "cross_subject_refusal", f"Expected cross_subject_refusal, got {intent2}"
    sources2 = filter_supporting_sources(passages2, intent2, flags2)
    assert len(sources2) == 0, f"Cross-subject refusal must have exactly 0 citations, got {len(sources2)}"
run_test("T07_DOMAIN_BOUNDARIES", "Verify Cross-Subject Refusal and 0 Citation Enforcement", test_domain_boundaries)


# T08: Mathematical Visualizations Generation & Schema
def test_math_diagrams():
    # Right triangle / Pythagoras
    vis_pyth = generate_math_visualization(
        "Find hypotenuse of right triangle with legs 3 and 4 using Pythagoras theorem",
        "By Pythagoras theorem, c^2 = a^2 + b^2 = 9 + 16 = 25, so c = 5.",
        "mathematics_chapter_02"
    )
    assert len(vis_pyth) == 1, "Must generate right_triangle visualization"
    assert vis_pyth[0].type == "right_triangle"
    assert vis_pyth[0].data.get("a") == 3
    assert vis_pyth[0].data.get("b") == 4
    assert vis_pyth[0].data.get("c") == 5
    
    # Coordinate geometry
    vis_coord = generate_math_visualization(
        "Find distance between point A(2, 3) and point B(6, 7)",
        "Use distance formula d = sqrt((x2-x1)^2 + (y2-y1)^2)",
        "mathematics_chapter_05"
    )
    assert len(vis_coord) == 1
    assert vis_coord[0].type == "coordinate_plane"
    
    # Non-visual math question
    vis_none = generate_math_visualization(
        "What is the definition of a rational number?",
        "A rational number is any number that can be expressed as p/q.",
        "mathematics_chapter_01"
    )
    assert len(vis_none) == 0, "Non-geometric math query must produce 0 diagrams"
run_test("T08_MATH_DIAGRAMS", "Verify Mathematical Visualization Schemas & Allowlist", test_math_diagrams)


# T09: Prompt Leakage & Internal Reasoning Suppression
def test_prompt_leakage():
    pm = get_persona_manager()
    sys_prompt = pm.build_system_prompt(
        persona_id="shivaji_maharaj",
        subject_name="History",
        chapter_name="Pratapgad makes History",
        context_str="Afzalkhan came to Pratapgad.",
    )
    
    # System prompt should be positive, direct, English-only
    assert "ENGLISH ONLY" in sys_prompt
    assert "MANDATORY TUTORING CONTRACT" not in sys_prompt, "Do not include meta rubric labels in prompt"
    assert "You are Chhatrapati Shivaji Maharaj" in sys_prompt
    
    # Check cleaning utility
    from backend.services.history_service import _clean_output_text
    raw_output = "<think>The student wants to know about Afzalkhan.</think>Shivaji: We met below Pratapgad."
    clean = _clean_output_text(raw_output)
    assert "<think>" not in clean and "</think>" not in clean
    assert not clean.startswith("Shivaji:")
    assert "We met below Pratapgad." in clean
run_test("T09_PROMPT_LEAKAGE", "Verify System Prompt Quality & Reasoning Leakage Suppression", test_prompt_leakage)


# T10: Navigation Route Inventory Verification
def test_navigation_routes():
    route_paths = [
        ROOT_DIR / "frontend" / "app" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "subjects" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "subjects" / "[subjectId]" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "chat" / "[chapterId]" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "chat" / "subject" / "[subjectId]" / "page.tsx",
        ROOT_DIR / "frontend" / "app" / "subjects" / "history" / "story" / "page.tsx",
        ROOT_DIR / "frontend" / "components" / "history" / "HistoryExperience.tsx",
        ROOT_DIR / "frontend" / "components" / "personas" / "PersonaSelectionModal.tsx",
        ROOT_DIR / "frontend" / "components" / "VisualLearning" / "MathDiagramRenderer.tsx",
        ROOT_DIR / "frontend" / "components" / "VisualLearning" / "InteractiveMathExplorer.tsx",
    ]
    for rp in route_paths:
        assert rp.exists(), f"Route file missing: {rp}"
    print(f"    Verified {len(route_paths)} critical navigation routes and components exist.")
run_test("T10_NAVIGATION_ROUTES", "Verify Frontend Route Inventory & Component Existence", test_navigation_routes)


print("\n" + "=" * 80)
print("STEP 3 COMPREHENSIVE TEST RESULTS SUMMARY:")
print("=" * 80)
all_passed = True
for td in test_details:
    status = td["status"]
    if status != "PASSED":
        all_passed = False
    print(f"  {td['id']:30}: {status} ({td['time_sec']}s)")

print("=" * 80)
if all_passed:
    print(f"ALL {len(test_details)} TESTS PASSED WITH 100% SUCCESS!")
else:
    print("SOME TESTS FAILED! Inspect errors above.")

# Save results json
results_path = ROOT_DIR / "reports" / "step3_test_results.json"
results_path.write_text(json.dumps(test_details, indent=2), encoding="utf-8")
print(f"Detailed test report written to: {results_path}")
