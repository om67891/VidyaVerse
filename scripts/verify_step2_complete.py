"""
Comprehensive Verification Suite for Step 2 of 3.
Tests:
1. Subject Directory & Catalog Integrity (all 8 subjects load with available: True)
2. Vectorstore Integrity (all 9 collections in ChromaDB with total chunk counts)
3. Persona Authorization Checks (HTTP 403 Forbidden on unauthorized personas)
4. Domain Intent Routing & Citation Boundary Enforcement (zero citations for cross-subject queries)
5. Mathematical Visualizations (allowlisted schemas: right_triangle, coordinate_plane, circle, mensuration)
6. Retrieval on New SSC Subjects (geography, science_1, science_2, hindi, marathi)
7. History Guided Experience Persona Hierarchy (Jijamata in Ch 1-3, 5; Shivaji in Ch 4, 6-18)
"""
import sys
import os
from pathlib import Path
from pprint import pprint

# Set up project root
ROOT_DIR = Path(r"c:\Users\spyte\Desktop\ChatBot_POC")
sys.path.insert(0, str(ROOT_DIR))

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import chromadb
from chromadb.config import Settings
from backend.services.catalog import get_all_subjects, get_subject_by_id
from backend.services.persona_manager import get_persona_manager
from backend.services.rag import (
    classify_query_domain,
    route_intent,
    generate_math_visualization,
    filter_supporting_sources,
)
from backend.services.retrieval_service import get_retrieval_service
from backend.services.history_service import (
    get_or_create_session,
    process_lesson_action,
    get_persona_info,
)
from backend.services.history_map import get_lesson

results = {}

print("=" * 80)
print("RUNNING STEP 2 VERIFICATION SUITE")
print("=" * 80)

# ── 1. Catalog & Subject Integrity ───────────────────────────────────────────
print("\n[TEST 1] Catalog & Subject Integrity for All 8 Subjects...")
all_subs = get_all_subjects()
sub_ids = [s.subject_id for s in all_subs]
print(f"Loaded {len(all_subs)} subjects: {sub_ids}")

expected_subs = [
    "history", "mathematics", "evs",
    "geography", "science_1", "science_2", "hindi", "marathi"
]
missing_subs = [s for s in expected_subs if s not in sub_ids]
assert not missing_subs, f"Missing subjects: {missing_subs}"

for s in all_subs:
    assert s.available is True, f"Subject {s.subject_id} available is False"
    assert len(s.chapters) > 0, f"Subject {s.subject_id} has 0 chapters"
    print(f"  ✓ {s.subject_id:22}: {len(s.chapters)} chapters, available={s.available}")

results["catalog_integrity"] = "PASSED"

# ── 2. Vectorstore Integrity ──────────────────────────────────────────────────
print("\n[TEST 2] Vectorstore Integrity in ChromaDB...")
client = chromadb.PersistentClient(
    path=str(ROOT_DIR / "vectorstore" / "class5_chatbot"),
    settings=Settings(anonymized_telemetry=False)
)
colls = client.list_collections()
coll_names = [c.name for c in colls]
print(f"Found {len(colls)} collections in ChromaDB: {coll_names}")

expected_colls = [
    "history_master", "mathematics_master", "class5_evs_chapters",
    "geography_master", "science1_master", "science2_master",
    "hindi_master", "marathi_master", "class5_history_chapter1"
]
missing_colls = [c for c in expected_colls if c not in coll_names]
assert not missing_colls, f"Missing collections: {missing_colls}"

total_chunks = 0
for c_name in expected_colls:
    c = client.get_collection(c_name)
    count = c.count()
    total_chunks += count
    print(f"  ✓ {c_name:24}: {count} chunks")

assert total_chunks >= 2900, f"Total chunks {total_chunks} less than expected ~2987"
results["vectorstore_integrity"] = f"PASSED ({total_chunks} total chunks)"

# ── 3. Persona Authorization Checks (HTTP 403 / 200) ─────────────────────────
print("\n[TEST 3] Persona Authorization Enforcement...")
test_cases = [
    ("jijamata", "history", "history_chapter_01", False, True, "Jijamata in History Ch 1 (General Tutor)"),
    ("jijamata", "history", None, True, True, "Jijamata in History Subject Chat (General Tutor)"),
    ("shivaji_maharaj", "history", "history_chapter_01", False, False, "Shivaji in History Ch 1 (Unauthorized, Ch 4-18 only)"),
    ("shivaji_maharaj", "history", "history_chapter_04", False, True, "Shivaji in History Ch 4 (Authorized)"),
    ("shivaji_maharaj", "history", None, True, False, "Shivaji in Subject Chat (Unauthorized for subject chat)"),
    ("baji_prabhu_deshpande", "history", "history_chapter_01", False, False, "Baji Prabhu in Ch 1 (Unauthorized)"),
    ("baji_prabhu_deshpande", "history", "history_chapter_10", False, True, "Baji Prabhu in Ch 10 (Authorized)"),
    ("pythagoras", "history", "history_chapter_01", False, False, "Pythagoras in History (Wrong Subject)"),
    ("aryabhata", "mathematics", "mathematics_chapter_01", False, True, "Aryabhata in Math Ch 1 (General Tutor)"),
    ("geography_guide", "geography", "geography_chapter_01", False, True, "Geography Guide in Geo Ch 1 (General Tutor)"),
]

pm = get_persona_manager()
for pid, sid, cid, is_sub_chat, expect_valid, desc in test_cases:
    valid, reason, code = pm.validate_persona_authorization(
        persona_id=pid,
        subject_id=sid,
        chapter_id=cid,
        is_subject_chat=is_sub_chat,
    )
    assert valid == expect_valid, f"Failed: {desc} (got valid={valid}, reason={reason})"
    status_label = "200 ALLOWED" if valid else f"{code} FORBIDDEN ({reason})"
    print(f"  ✓ {desc:55} -> {status_label}")

results["persona_authorization"] = "PASSED"

# ── 4. Cross-Subject Boundary Enforcement & Zero Citation Policy ─────────────
print("\n[TEST 4] Cross-Subject Boundary Routing & Citation Enforcement...")
cross_queries = [
    ("State Pythagoras theorem and formula for right triangle", "history", "mathematics"),
    ("Explain the process of photosynthesis and chlorophyll in plants", "history", "science"),
    ("What are the rivers and climate of Brazil", "history", "geography"),
    ("How did Chhatrapati Shivaji Maharaj build the Swaraj?", "history", None),
]

for query, active_sub, expected_target in cross_queries:
    inferred_domain = classify_query_domain(query)
    route_name, passages, eff_q, flags = route_intent(
        message=query,
        history=[],
        chapter_id="history_chapter_01",
        chapter_title="Maharashtra before Shivaji",
        requested_mode="study",
        subject_id=active_sub,
    )
    intent = route_name
    print(f"  Query: '{query[:45]}...'")
    print(f"    Inferred domain: {inferred_domain} | Intent: {intent}")

    if expected_target:
        assert intent == "cross_subject_refusal", f"Expected cross_subject_refusal, got {intent}"
        # Test zero citations
        passages = [
            {"source": "History.pdf", "page_number": 15, "chapter_name": "History", "distance": 0.15, "text": "Unrelated text"}
        ]
        sources = filter_supporting_sources(passages, intent, flags={})
        assert len(sources) == 0, f"Expected 0 sources for cross_subject_refusal, got {len(sources)}"
        print(f"    ✓ Zero citations verified: {sources}")
    else:
        assert intent != "cross_subject_refusal", f"In-subject query falsely rejected as {intent}"
        print(f"    ✓ In-subject accepted: {intent}")

results["boundary_enforcement"] = "PASSED"

# ── 5. Mathematical Visualizations ───────────────────────────────────────────
print("\n[TEST 5] Mathematical Diagram Generation Architecture...")
diagram_tests = [
    ("Explain Pythagoras theorem for right angled triangle with sides 3, 4, 5", "mathematics_chapter_02", "right_triangle"),
    ("Plot points A(2, 3) and B(-1, 4) in coordinate plane geometry", "mathematics_chapter_05", "coordinate_plane"),
    ("Explain tangent to a circle from an external point with radius", "mathematics_chapter_03", "circle"),
    ("Calculate the total surface area and volume of a cylinder and cone", "mathematics_chapter_07", "mensuration"),
]

for q, ch_id, expected_type in diagram_tests:
    vis_list = generate_math_visualization(q, "Sample explanation", ch_id)
    assert len(vis_list) > 0, f"Expected visualization for '{q}', got 0"
    v = vis_list[0]
    assert v.type == expected_type, f"Expected diagram type {expected_type}, got {v.type}"
    assert v.kind in ("geometry", "coordinate", "mensuration", "graph")
    assert isinstance(v.data, dict)
    print(f"  ✓ Diagram '{v.type}' generated successfully: kind={v.kind}, title='{v.title}'")

results["math_diagrams"] = "PASSED"

# ── 6. Retrieval on New SSC Subjects ─────────────────────────────────────────
print("\n[TEST 6] Multi-Subject Retrieval Testing across All 8 Subjects...")
ssc_retrieval_tests = [
    ("geography", "field visit preparation questionnaire", "geography_master"),
    ("science_1", "gravitation universal law Kepler", "science1_master"),
    ("science_2", "heredity evolution Darwin natural selection", "science2_master"),
    ("hindi", "जब तक जिंदा रहूँ लिखता रहूँ", "hindi_master"),
    ("marathi", "संतवाणी अंकिला मी दास तुझा", "marathi_master"),
]

rs = get_retrieval_service()
for sid, q, expected_coll in ssc_retrieval_tests:
    res = rs.retrieve(
        subject_id=sid,
        query=q,
        chat_scope="subject",
        top_k=2,
    )
    assert len(res.evidences) > 0, f"No evidences retrieved for {sid}: '{q}' (status={res.status}, msg={res.message})"
    top_p = res.evidences[0]
    print(f"  ✓ {sid:12} -> retrieved {len(res.evidences)} passages from {top_p.source_document} (P.{top_p.pdf_page})")
    print(f"     Snippet: {top_p.content[:90]}...")

results["ssc_retrieval"] = "PASSED"

# ── 7. History Guided Experience Persona Hierarchy ───────────────────────────
print("\n[TEST 7] History Guided Experience Persona Hierarchy...")
l1 = get_lesson("HIST_L01")
p1_key, p1_name, p1_avatar, p1_role = get_persona_info(l1)
assert p1_key == "JIJAMATA", f"Lesson 1 persona expected JIJAMATA, got {p1_key}"
assert "jijamata" in p1_avatar.lower()
print(f"  ✓ Lesson 1 (Background): Persona = {p1_name} ({p1_avatar})")

l4 = get_lesson("HIST_L04")
p4_key, p4_name, p4_avatar, p4_role = get_persona_info(l4)
assert p4_key == "SHIVAJI", f"Lesson 4 persona expected SHIVAJI, got {p4_key}"
assert "shivaji" in p4_avatar.lower()
print(f"  ✓ Lesson 4 (Swaraj): Persona = {p4_name} ({p4_avatar})")

results["history_persona_hierarchy"] = "PASSED"

print("\n" + "=" * 80)
print("ALL STEP 2 VERIFICATION TESTS COMPLETED SUCCESSFULLY!")
pprint(results)
print("=" * 80)
