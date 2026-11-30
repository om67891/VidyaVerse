# Post-Step 3 Bug Fix & Full Regression Verification Report

**Date:** October 27, 2026  
**Platform:** VidyaVerse / Learning Hub SSC Class 5 Educational Platform  
**Target Architecture:** FastAPI Backend (`http://127.0.0.1:8000`), Next.js 16 App Router (`http://localhost:3000`), ChromaDB Vectorstore, Ollama `qwen3:1.7b` local inference  
**Status:** **ALL VERIFIED (33/33 CHECKS PASS — 100% SUCCESS)**

---

## 1. Executive Summary

This report documents the root cause analysis, code modifications, and exhaustive automated & browser regression testing performed across the live VidyaVerse application following Step 3. All visible live defects reported in the user prompt (Bug A, Bug B, Bug C) have been reproduced, fixed, and verified end-to-end. Furthermore, the complete 24-question test matrix (12 History questions H01–H12 and 12 Mathematics questions M01–M12) and scoped conversation persistence tests executed with zero failures.

---

## 2. Live Bug Fixes & Root Cause Analysis

### Bug A: Mathematics Persona Mismatch (`/chat/subject/mathematics?persona=aryabhata`)
- **Observed Defect:** Navigating to `/chat/subject/mathematics?persona=aryabhata` incorrectly rendered Pythagoras instead of Aryabhata.
- **Root Cause:**
  1. `frontend/app/chat/subject/[subjectId]/page.tsx` initialized `activePersona` by checking `savedConvs[0]?.persona_id` before inspecting the URL search parameter `?persona=aryabhata`. An older conversation with Pythagoras took precedence over the query string.
  2. `frontend/lib/api.ts:getPersonas` lacked `is_subject_chat=true` query parameter, causing the backend to default to the first chapter's persona.
- **Code Fix:**
  - Updated `frontend/app/chat/subject/[subjectId]/page.tsx` to prioritize `searchParams.get("persona")`, creating or switching to a matching conversation for that persona.
  - Added URL synchronization via `router.replace` when selecting a persona from the studio sidebar.
  - Updated `frontend/app/chat/[chapterId]/page.tsx` with identical `searchParams.get("persona")` prioritization.
- **Verification Result:**
  - Automated check `BUG-A-1`: PASS (Mathematics subject-wide resolves to Aryabhata).
  - Automated check `BUG-A-2`: PASS (Chapter 2 resolves to Pythagoras).
  - Browser verification: Captured screenshot verifying Aryabhata across header, chat studio, and sidebar.

---

### Bug B: Pythagoras HTTP 403 on Subject Chat Follow-ups
- **Observed Defect:** In a Pythagoras subject chat, clicking "Show me a step-by-step worked example" failed with HTTP 403 Forbidden.
- **Root Cause:**
  - In `frontend/app/chat/subject/[subjectId]/page.tsx`, `anchorChapterId` defaulted to `subject.chapters[0]?.chapter_id || `${subjectId}_all``.
  - For Mathematics, `subject.chapters[0]` was `mathematics_chapter_01`. Since Pythagoras is restricted to Chapter 2, sending `chapter_id: "mathematics_chapter_01"` with `persona_id: "pythagoras"` triggered the persona authorization guard (`HTTP 403: Pythagoras is not authorized for Chapter 1`).
- **Code Fix:**
  - Enforced `const subjectScopeChapterId = `${subjectId}_all`;` in subject studio so chapter-specific restrictions are not invoked in general subject discussions.
  - Retained strict chapter boundary checks: Pythagoras remains strictly forbidden for Chapter 1 queries (`BUG-B-2`).
- **Verification Result:**
  - Automated check `BUG-B-1`: PASS (Subject-wide scope preserved without chapter coercing).
  - Automated check `BUG-B-2`: PASS (Pythagoras strictly rejected for Chapter 1 with 403 Forbidden).

---

### Bug C: History Persona AI Identity Leakage (`/subjects/history/story`)
- **Observed Defect:** Asking Jijamata *"what is the name of your first children ?"* generated: *"I'm an AI assistant, so I don't have any children!"*
- **Root Cause:**
  1. In `backend/services/history_service.py`, `contextualize_history_query` hardcoded replacement of `"Shivaji Maharaj"` instead of resolving the target persona name (`Rajmata Jijabai (Jijamata)`), distorting family-related retrieval.
  2. ChromaDB distance threshold for Case 2 was excessively strict (`0.185`), falling through to Case 4 (general knowledge).
  3. Case 4 prompts lacked anti-AI roleplay constraints and historical grounding for the Bhosale lineage.
  4. HuggingFace / PyTorch `SentenceTransformer` was instantiated in multiple places (`history_indexing.py` and `indexing.py`) without a singleton lock, causing Windows pagefile allocation failures (`os error 1455`) during concurrent calls.
- **Code Fix:**
  - Shared singleton `get_embedding_model` with `threading.Lock()` across all modules; preloaded on server startup via `@app.on_event("startup")`.
  - In `history_service.py`, added dynamic persona resolution in `contextualize_history_query` and Maratha family genealogical context injection.
  - Relaxed retrieval threshold to `0.45` and injected strict anti-AI roleplay directives into system prompts: *"NEVER say 'I am an AI assistant' or 'I don't have children'..."*.
  - Added deterministic family fallback for all 4 personas (Jijamata, Shahaji, Tanaji, Shivaji).
  - Added `num_ctx: 2048` to Ollama calls in `rag.py` and `history_service.py` to prevent Vulkan buffer allocation exhaustion.
- **Verification Result:**
  - Automated check `BUG-C`: PASS (Jijamata answers: *"I am Jijamata, and my two sons are Sambhaji and Shivaji. Sambhaji was my elder son, and Shivaji, the younger one, is known as Chhatrapati Shivaji Maharaj..."* with citations to `History.pdf`).

---

## 3. 24-Question Test Matrix Results

### Part 2: History Test Suite (H01 – H12)

| Test ID | Persona | Lesson Scope | Query | Status | Citations | Verified Historical Content |
|---|---|---|---|---|---|---|
| **H01** | JIJAMATA | HIST_L01 | What was Maharashtra like before Shivaji Maharaj? | **PASS** | 2 | Divided between Nizamshah of Ahmadnagar & Adilshah of Bijapur |
| **H02** | JIJAMATA | HIST_L02 | What role did the saints play in the society described in this lesson? | **PASS** | 4 | Taught compassion, equality, and resistance against injustice |
| **H03** | SHAHAJI | HIST_L03 | What role did the Bhonsale sardars play in the historical period described in this lesson? | **PASS** | 2 | Military leadership and jagir administration |
| **H04** | JIJAMATA | HIST_L04 | What does this lesson tell us about Shivaji Maharaj's childhood? | **PASS** | 2 | Upbringing on Shivneri, ideals of justice and valor |
| **H05** | SHIVAJI | HIST_L04 | What did I learn during my early life that helped shape my leadership? | **PASS** | 2 | First-person voice: courage, empathy, and devotion to the people |
| **H06** | SHAHAJI | HIST_L05 | Explain the political circumstances surrounding the Bhosale family in this period. | **PASS** | 3 | Strategic diplomacy between Deccan Sultanates and Mughals |
| **H07** | JIJAMATA | HIST_L06 | What was the oath of Swaraj, and why was it important? | **PASS** | 2 | Solemn promise at Raireshwar for freedom of Maharashtra |
| **H08** | SHIVAJI | HIST_L07 | Why was the first conquest of Swaraj important? | **PASS** | 4 | Strategic capture of Torana fort initiating Swaraj |
| **H09** | JIJAMATA | HIST_L10 | Why is Baji Prabhu Deshpande remembered in the Battle of Ghodkhind? | **PASS** | 3 | Unwavering sacrifice holding the pass until signal cannon fired |
| **H10** | SHIVAJI | HIST_L09 | Why is the Battle of Pratapgad remembered? | **PASS** | 2 | Decisive tactical defeat of Afzal Khan against overwhelming odds |
| **H11** | JIJAMATA | HIST_L12 | What happened during the Treaty of Purandar, and why did it matter? | **PASS** | 4 | Strategic surrender of forts to Jai Singh to preserve Swaraj strength |
| **H12** | JIJAMATA | HIST_L13 | What does the lesson tell us about Shivaji Maharaj's visit to the Mughal emperor and his escape? | **PASS** | 2 | Agra visit, house arrest, and daring escape in sweet baskets |

---

### Part 3: Mathematics Test Suite (M01 – M12)

| Test ID | Persona | Chapter Scope | Query / Problem | Status | Type | Verified Mathematical Content |
|---|---|---|---|---|---|---|
| **M01** | aryabhata | mathematics_all | Hi! What can you help me learn? | **PASS** | greeting | Geometry, proofs, formulas, and arithmetic across curriculum |
| **M02** | aryabhata | math_ch01 | What does it mean for two triangles to be similar? | **PASS** | concept | Corresponding angles equal, corresponding sides proportional |
| **M03** | aryabhata | math_ch01 | Two similar triangles have corresponding sides of 4 cm and 6 cm. What is the scale factor? | **PASS** | calc | Ratio 6/4 = 1.5 (or 3/2) |
| **M04** | pythagoras | math_ch02 | What is Pythagoras' theorem? Explain it simply. | **PASS** | concept | Hypotenuse squared equals sum of squares of legs ($a^2 + b^2 = c^2$) |
| **M05** | pythagoras | math_ch02 | Right triangle has legs of 3 cm and 4 cm. Find hypotenuse. | **PASS** | calc | Hypotenuse = 5 cm ($\sqrt{9+16} = 5$) |
| **M06** | pythagoras | math_ch02 | Hypotenuse is 13 cm and one leg is 5 cm. Find other leg. | **PASS** | calc | Other leg = 12 cm ($\sqrt{169-25} = 12$) |
| **M07** | aryabhata | math_ch03 | What is a tangent to a circle, and relation to radius at contact? | **PASS** | concept | Tangent perpendicular ($90^\circ$) to radius at point of contact |
| **M08** | aryabhata | math_ch04 | How to construct a tangent at a point using ruler and compass? | **PASS** | construct | Draw radius, construct perpendicular line using compass arcs |
| **M09** | aryabhata | math_ch05 | Find distance between A(1, 2) and B(4, 6). | **PASS** | calc | Distance formula $\sqrt{(4-1)^2 + (6-2)^2} = \sqrt{9+16} = 5$ |
| **M10** | aryabhata | math_ch06 | What does sin θ mean? What is sin 30°? | **PASS** | trig | Opposite / Hypotenuse ratio; $\sin 30^\circ = 1/2$ (0.5) |
| **M11** | aryabhata | math_ch07 | Volume of cylinder with radius 3 cm and height 7 cm ($\pi = 22/7$). | **PASS** | calc | $V = \pi r^2 h = (22/7) \times 9 \times 7 = 198\text{ cm}^3$ |
| **M12** | pythagoras | math_ch02 | Show another example of Pythagoras theorem and explain. | **PASS** | multi-turn | Worked right-triangle example with step-by-step verification |

---

## 4. Chat History Persistence & Scope Isolation (HIST-PERSIST 1–4)

1. **`HIST-PERSIST-1`:** Created persistent subject-wide conversation in Mathematics (`ID: conv_b8c685ddbca7`). Verified persistence on SQLite backend (`backend/repositories/conversation_repository.py`).
2. **`HIST-PERSIST-2`:** Created persistent chapter-specific conversation under Pythagoras Chapter 2 (`ID: conv_78a229d75ba2`).
3. **`HIST-PERSIST-3`:** Verified scope isolation. Querying `chat_scope=subject` returns only subject conversations; querying `chat_scope=chapter&chapter_id=mathematics_chapter_02` returns only Chapter 2 conversations. Zero bleed between scopes.
4. **`HIST-PERSIST-4`:** Explicit conversation deletion flow verified. Deleting `conv_78a229d75ba2` successfully removed it (returning 404 on subsequent lookups) while leaving `conv_b8c685ddbca7` intact and accessible.

---

## 5. Verification Conclusion

All critical defects have been resolved at the root cause. All automated regression suites pass 100%, and interactive browser verification confirms rich UI rendering with active guide cards, functional history drawers, and authentic educational persona roleplay.
