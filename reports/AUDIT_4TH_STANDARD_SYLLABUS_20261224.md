# Complete Audit — `4th_standard_syllabus` Branch

**Date:** 2026-12-24  
**Branch:** `4th_standard_syllabus` (tracking `origin/4th_standard_syllabus`)  
**HEAD Commit:** `c8209e808c94418363c76320a943d92872c6f62b` (`Features:Slide Added`, 2026-12-24 15:09:26 +0530, author `Prasad-College`)  
**Parent Commit:** `53d14c3` (`Integrate VidyaVerse tutoring, classroom workflows and illustrated setup guide`)

---

## 1. Safe Branch Switch & Backup Status

| Item | Status | Details |
|---|---|---|
| Previous local work (`Prasad`) | Preserved | Saved 539 modified/staged/untracked entries in `git stash` as `stash@{0}: On Prasad: prasad-uncommitted-backup-20261224` |
| SQLite DB backup | Preserved | Copied `data/vidyaverse.db` to `data/vidyaverse.db.bak-20261224` before any checks |
| `.env` (gitignored) | Untouched | Preserves `LLM_PROVIDER=groq`, `GROQ_MODEL=openai/gpt-oss-120b`, `KIMI_ONLY_MODE=false`, and stored inactive Cloudflare entries |
| Working tree after audit | Clean | `reports/SUBMISSION_PHASE1/corpus.json` removed and `vectorstore/class5_chatbot/chroma.sqlite3` restored |

---

## 2. Executive Summary

`4th_standard_syllabus` represents a **major functional pivot** from the earlier 8-subject (Std IV–X) prototype to a **Standard IV Balbharati-first platform** featuring:
- **5 Std IV subjects** (`english`, `marathi`, `mathematics`, `evs1`, `history`) totaling **108 chapters** (defined in `backend/services/standard4/importer.py`).
- **9 canonical personas** (5 History + 4 subject guides) wired to PNG avatars in `frontend/public/avatars/vidyaverse/`.
- **10-slide interactive chapter decks** with server-owned slide progress (`9%` per unique slide, max `90%` without quiz, `100%` on quiz completion).
- **Slide-derived 10-MCQ chapter quizzes** with **server-enforced global chat lock** during active quiz attempts.
- **YouTube Data API v3 verification & watch tracking** (`Made for Kids` / `unknown` compliance gate).
- **Vakyam AI (Raaga v1) TTS** with male/female persona voice routing (`backend/services/vakyam_tts.py`, `backend/routers/tts_router.py`).
- **Multilingual child-safe content guardrails** (English, Hindi, Marathi, Romanized) applied before LLM calls and on outputs (`backend/services/safety/content_guardrail.py`).
- **Strict chapter-wise embedding cache** (`backend/services/knowledge/chapter_context_cache.py`) loading approved vectors from `vidyaverse_v2_cosine`.
- **Groq-only LLM gateway** (`backend/services/models/gateway.py`) replacing legacy Kimi/Gemini/Cloudflare/Ollama transports.

### Bottom Line: Ready to Run?
**Not yet out-of-the-box on this machine** due to **3 missing runtime artifacts/dependencies** (not git-committed):
1. `data/textbooks/standard-4/` and `data/textbooks/standard-4/manifest.json` do not exist locally.
2. `vectorstore/v2_cosine/` (`vidyaverse_v2_cosine` ChromaDB store) does not exist locally.
3. `python-pptx` (required by `ppt_importer.py`) and `easyocr` (required by `scripts/ocr_marathi_std4.py`) are missing from `.venv` and `requirements.txt`.

Meanwhile, the **frontend builds cleanly (`17/17` routes, `0` lint/TS errors)**, the **Groq API key is live with `openai/gpt-oss-120b` available**, and **SQLite migrations `003` & `004` are ready** to apply on backend startup.

---

## 3. Diff Scope (`53d14c3..c8209e8`)

- **139 files changed**, **`+13,696` insertions**, **`-1,969` deletions**.
- **New Backend Modules:**
  - Migrations: `m003_standard4_syllabus.py`, `m004_user_gender.py` (registered in `runner.py`).
  - Routers: `standard4_router.py` (506 lines), `tts_router.py` (75 lines).
  - Services: `backend/services/standard4/` (`analytics_service.py`, `catalog_std4.py`, `deck_service.py`, `importer.py`, `ppt_importer.py`, `quiz_lock_service.py`, `youtube_service.py`), `backend/services/safety/content_guardrail.py`, `backend/services/knowledge/chapter_context_cache.py`, `backend/services/vakyam_tts.py`.
  - Scripts: `scripts/ocr_marathi_std4.py`, `scripts/populate_youtube_videos.py`.
  - Tests: `tests/test_std4_syllabus.py`, `tests/test_chapter_embeddings_and_guardrails.py`.
- **New Frontend Routes & Components:**
  - Route: `frontend/app/student/tests/page.tsx` (total 14 `page.tsx` files, 17 Next.js built routes including `_not-found` and dynamic routes).
  - Components: `GlobalSidebar.tsx`, `NotificationBell.tsx`, `QuizLockBanner.tsx`, and `frontend/components/std4/` (`CelebrationConfetti.tsx`, `ChapterQuizRunner.tsx`, `FacultyStd4Panel.tsx`, `SlideDeckExperience.tsx`, `VideoPlayerSection.tsx`).
  - Extracted slide images: `frontend/public/slides/std4/history_chapter_01/` (11 images, `4.07 MB`).

---

## 4. Environment, Credentials & Dependency Audit

### 4.1 LLM & External Service Configuration

| Service | Code/Config Status | Local `.env` / Runtime Status | Notes |
|---|---|---|---|
| **Groq LLM** (`gateway.py`) | Wired (`openai/gpt-oss-120b`, `reasoning_effort="low"`, strict `json_schema`) | **PASS** — Key set; `GET /openai/v1/models` returned `HTTP 200` (11 models, `openai/gpt-oss-120b` present) | Only `https://api.groq.com/openai/v1` accepted (`INVALID_ENDPOINT` otherwise) |
| **Vakyam AI TTS** (`vakyam_tts.py`) | Wired (no browser TTS fallback!) | **UNSET** (`VAKYAM_API_KEY` empty) | Missing from `.env.example` as well; `/api/tts/speak` will fail without key |
| **YouTube Data API v3** (`youtube_service.py`) | Wired (server-side compliance verification) | **UNSET** (`YOUTUBE_API_KEY` empty) | Present in `.env.example`; tracking stays disabled unless verified & `madeForKids == false` |
| **Legacy LLM flags** (`config.py`) | Stale | `kimi_only_mode: bool = True` and Kimi/Grok/Gemini/Ollama config fields remain alongside Groq-only `gateway.py` | Clean up stale comments/flags to avoid confusion |

### 4.2 Python Dependencies vs. Code Imports

| Package | Imported By | In `requirements.txt`? | Installed in `.venv`? |
|---|---|---|---|
| `python-pptx` (`pptx`) | `backend/services/standard4/ppt_importer.py` | **No** | **No** (`MISSING: pptx`) |
| `easyocr` | `scripts/ocr_marathi_std4.py` | **No** | **No** (`MISSING: easyocr`) |
| `pypdf` | Checked during audit | No | No (`pymupdf`/`fitz` IS installed) |
| `pytesseract` | Checked during audit | No | No |
| `pymupdf`, `langgraph`, `sympy`, `Pillow`, `httpx`, `chromadb`, `sentence-transformers` | Core backend | Yes | **Yes** |

*(Also note deprecation warning: `The fitz API is deprecated and will be removed in future. Use import pymupdf instead.`)*

### 4.3 Data, Vectorstore & Database State

| Artifact | Status | Details |
|---|---|---|
| `data/textbooks/standard-4/` | **MISSING** | Directory and `manifest.json` do not exist locally (gitignored). Must run `python -m backend.services.standard4.importer` (and `scripts/ocr_marathi_std4.py` for Marathi Devanagari OCR) to generate them. |
| `vectorstore/v2_cosine/` | **MISSING** | Only `vectorstore/class5_chatbot` exists locally. `ChapterEmbeddingCache` expects `vidyaverse_v2_cosine` inside `vectorstore/v2_cosine`. |
| `data/vidyaverse.db` migrations | **Pending 2** | Applied: `001_product_foundation`, `002_prototype_demo_seed`. Pending: `003_standard4_syllabus`, `004_user_gender` (auto-run on FastAPI startup). Note `m003` updates demo account `usr_demo_student` from **Std X -> Std IV** and seeds `cls_demo_std4`. |

---

## 5. Build & Test Verification Results

### 5.1 Frontend (`frontend/`)
- **`npm run lint` (`eslint`):** **PASS** (exit `0`, 0 errors/warnings).
- **`npx tsc --noEmit`:** **PASS** (exit `0`).
- **`npm run build` (`Next.js 16.5.1` Turbopack):** **PASS** (`17/17` routes compiled in `980ms`).
- **Assets & SVG XML Check:**
  - All `frontend/public/avatars/**/*.svg` passed strict XML parsing (`invalid_svgs: 0`).
  - All 11 `frontend/public/avatars/vidyaverse/*.png` avatar files exist and are compressed (`8.09 MB` total across all 48 avatar files).
  - **1 missing reference:** `/avatars/default.svg` does not exist in `frontend/public/avatars/`.

### 5.2 Backend (`unittest discover -s tests -p "test_*.py" -v`)
Executed against an isolated copy of `data/vidyaverse.db` (`scratch/audit_test.db`):
- **Total:** `49` tests in `35.838s`
- **Passed:** `29`
- **Failed:** `16`
- **Errors:** `3`
- **Skipped:** `1` (`test_phase1.Submission.test_material` — requires `scripts/phase1_test.py`)

#### Breakdown of Failures & Errors by Root Cause

1. **Missing `data/textbooks/standard-4/manifest.json` & `vectorstore/v2_cosine/` (Expected until importer runs):**
   - `test_std4_syllabus`:
     - `test_01_branch_and_five_subject_cards_and_all_108_chapters` (FAIL — returned legacy 8 subjects because `manifest.json` is absent)
     - `test_04_slide_progress_unlock_and_video_tracking_rules` (ERROR — `KeyError: 'progress'`)
     - `test_05_quiz_lock_enforcement_resume_and_idempotent_double_submit` (FAIL — `404 Chapter not found.`)
     - `test_06_faculty_rbac_progress_and_question_attribution` (FAIL — student row absent in empty Std 4 catalog report)
   - `test_chapter_embeddings_and_guardrails`:
     - `test_03_chapter_embedding_cache_loads_all_vectors_and_isolates_chapter` (FAIL — `0 != 13`, no `vidyaverse_v2_cosine` vectors)
     - `test_04_preload_endpoint_and_strict_chapter_chat_flow` (FAIL — `'generated' != 'loaded'`)
   - `test_package_b_gate` (`test_03`, `test_04`, `test_05`), `test_package_h_acceptance` (`test_02`), `test_phase1` (`test_corpus` — 109 chapters missing vectors; `test_render_and_scope` — `KeyError: 'blocks'`), `test_package_final_consolidation` (`test_04`).

2. **Intentional Pivot from 8-Subject / 34-Persona to Std IV / 9-Persona (Stale legacy tests):**
   - `test_package_d_gate`:
     - `test_01_core_personas_subject_tutors_and_alias_dedup` (FAIL — `Missing core persona: aryabhata`)
     - `test_02_persona_scope_lock_and_validation` (FAIL — `authorized` is `False`)
   - `test_package_a_gate.test_03` & `test_package_c_gate.test_04` (FAIL — `400 != 200`, legacy scope/persona assumptions).
   - `test_phase1.test_transport` (FAIL — expected `llm_ready=False`, but `.env` now has a live Groq key so `llm_ready=True`!).
   - `test_phase1.test_draft_and_revision` (FAIL — `422 != 503`).

3. **Notable Passing Suites on This Branch:**
   - Child-safe guardrails (`test_01`, `test_02`, `test_05` in `test_chapter_embeddings_and_guardrails.py`): **ALL PASS**.
   - Std IV History whole-book thread (`test_02`) & EN/HI/MR mid-thread switching (`test_03`): **PASS**.
   - Full assessment lifecycle & RBAC (`test_package_e_gate`): **PASS**.
   - Visual builders, worksheet upload RBAC, media job honesty (`test_package_f_gate`): **PASS**.
   - 18-concurrent-session LAN test (`test_package_h_acceptance.test_01`): **PASS** (`p95=3609.0ms`, `RSS=1070.8MB`).
   - Groq gateway schema, cosine rule, science follow-up, story restore (`test_phase1`): **PASS**.

---

## 6. Bugs, Risks & Technical Debt Identified

1. **High — Over-aggressive response wipe in `gateway.py` line 50:**
   `strip_reasoning_artifacts()` returns `""` whenever *any* line starts with `Student:`, `Tutor:`, `Assistant:`, `System:`, `Tool:`, `Policy:`, or `Internal Reasoning:`. Legitimate dialogue-style school explanations (e.g., `Student: Why did...` / `Tutor: Because...`) get silently erased.
2. **High — Missing dependencies in `requirements.txt`:**
   `python-pptx` and `easyocr` are not declared in `requirements.txt` or installed in `.venv`.
3. **High — No graceful fallback for Vakyam TTS (`vakyam_tts.py`):**
   `tts_router.py` explicitly disables browser fallback; if `VAKYAM_API_KEY` is unset (as it currently is in `.env`), every "Listen" / read-aloud button returns an error.
4. **Medium — Repo bloat from raw PNG assets:**
   - `Vidya-Verse-Avatars/` at repo root: 11 raw PNGs totaling **`71.82 MB`** (unused at runtime; compressed copies already exist in `frontend/public/avatars/vidyaverse/`).
   - `frontend/public/covers/`: 13 PNGs totaling **`38.78 MB`** (12 files `>1 MB`, e.g., `evs_cover.png` `4.55 MB`, `marathi_cover.png` `4.43 MB`, `std4_history.png` `3.35 MB`). Converting to WebP/compressed PNG would dramatically improve load speed.
   - `vectorstore/class5_chatbot/chroma.sqlite3` (`43 MB`) and `.bak` (`32.7 MB`) tracked in Git.
5. **Medium — Stale config & missing `.env.example` documentation:**
   - `backend/config.py` still carries `# Kimi-Only Prototype Mode` and `kimi_only_mode: bool = True` even though `gateway.py` is Groq-only.
   - `.env.example` omits `VAKYAM_API_KEY`, `VAKYAM_BASE_URL`, `VAKYAM_MODEL_ID`, `VAKYAM_MALE_VOICE`, `VAKYAM_FEMALE_VOICE`.
6. **Low — Minor asset & naming defects:**
   - Missing `/avatars/default.svg` referenced in codebase.
   - Filename typos in `Vidya-Verse-Avatars/` (`Baji-Prabhu-Deshpade-avatar.png`, `Marathi-Balbharti-Guide.png`, `Tanhaji-Malusare-avatar.png`).
   - Mixed book title spelling in `importer.py` Marathi config (`"शिकू मराठी आनंदाने"` vs `"शिका मराठी आनंदाने"` in description).
   - `backend/services/standard4/analytics_service.py` passed security review: parameterized SQL throughout, classroom RBAC enforced via `assert_classroom_access()`, zero student transcript leakage.

---

## 7. Recommended Next Steps (Action Order)

1. Install missing dependencies & update `requirements.txt`: add `python-pptx` (and `easyocr` if running Marathi OCR locally).
2. Run the Standard IV textbook importer (`python -m backend.services.standard4.importer`) to populate `data/textbooks/standard-4/`, `manifest.json`, and `vectorstore/v2_cosine/` (note Marathi OCR requires `easyocr` or cached OCR JSON).
3. Decide on **Vakyam AI TTS**: add `VAKYAM_API_KEY` to `.env` (and document in `.env.example`), **or** re-enable browser `speechSynthesis` fallback when unconfigured.
4. Decide on **YouTube Data API v3**: add `YOUTUBE_API_KEY` to `.env` if you want video verification and watch tracking enabled.
5. Fix the `strip_reasoning_artifacts()` regex in `backend/services/models/gateway.py` line 50 so dialogue examples starting with `Student:` / `Tutor:` are not wiped to empty strings.
6. Remove or ignore duplicate raw `Vidya-Verse-Avatars/` (`71.82 MB`) and compress `frontend/public/covers/` (`38.78 MB`) to WebP/optimized PNGs.
7. Re-run `tests/test_std4_syllabus.py` and `tests/test_chapter_embeddings_and_guardrails.py` once `data/textbooks/standard-4/` and `vectorstore/v2_cosine/` exist, and update or archive legacy Std 5/10 tests (`test_package_a..d`, `test_phase1`).
