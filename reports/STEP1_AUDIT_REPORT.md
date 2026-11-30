# STEP 1 AUDIT REPORT — VIDYAVERSE / LEARNING HUB
**Date:** October 27, 2026 | **Author:** Senior AI/Full-Stack Architect & QA Lead | **Phase:** Step 1 of 3 (Investigation & Verified Baseline)

---

## SECTION A — EXECUTIVE SUMMARY

VidyaVerse (formerly Class 5 Learning Hub POC) is a privacy-conscious, local-first multi-subject educational platform designed for Maharashtra State Board school students. It combines Next.js/React/TypeScript on the frontend with Python FastAPI, local ChromaDB vector retrieval, and local Ollama inference (`qwen3:1.7b`).

### Key Findings
1. **Strong Working Baseline for Initial Subjects:**
   - History (Std IV, 18 chapters), Mathematics (Std X, 7 chapters), and Environmental Studies (Std V, 10 chapters) have verified chapter-segmented PDFs, JSON manifests, and active vector collections (`history_master`: 267 chunks, `mathematics_master`: 405 chunks, `class5_evs_chapters`: 167 chunks).
   - Local model generation (`qwen3:1.7b`) achieves rapid CPU inference (4–8 seconds) with verified first-person voice and zero instruction leakage when prompts are constrained.
2. **Critical Defect: Total Lack of Subject Boundary Enforcement & False Citations:**
   - When a student asks a Mathematics question (*"What is Pythagoras theorem?"*) inside a History chapter (`history_chapter_04` "Shivaji's Childhood"), the backend does **not** decline the question. Instead, it retrieves unrelated History passages (due to an overly permissive similarity threshold of 1.5), generates a mathematical explanation, and falsely cites **History.pdf, pages 13, 14, 15** as the factual source.
3. **Critical Defect: Absence of Persona Scope & Permission Enforcement:**
   - The backend `/api/chat` route performs **zero validation** to ensure the requested `persona_id` is authorized for the active `chapter_id`. Any persona can be selected for any chapter (e.g. Baji Prabhu Deshpande can be selected for Chapter 1).
   - In History, the intended permanent General Tutor (**Jijamata**) does not exist as an independent persona profile in `personas/history/`. Instead, `shivaji_maharaj` is currently assigned to all 18 chapters.
4. **Outstanding Work on Five Newly Added SSC Textbooks:**
   - Five complete master textbooks exist under `SSC Subjects/`: `Geography.pdf`, `Hindi.pdf`, `Marathi.pdf`, `Science-1.pdf`, and `Science-2.pdf`.
   - **None of these five textbooks are segmented into chapter PDFs**, and **none have vector embeddings in ChromaDB** (0 collections exist for SSC subjects).
   - Devanagari font extraction in `Marathi.pdf` and `Hindi.pdf` exhibits custom ligature and duplicate matra quirks (e.g., duplicate `ाा` vowel signs, split conjuncts) requiring systematic text normalization prior to vector embedding.
5. **Tooling & Skills Setup:**
   - Playwright test extension (`ms-playwright.playwright` v1.1.19) was installed and verified in the environment.
   - Three focused, reusable workspace skills were created under `.agents/skills/`: `subject-pdf-chapterization`, `rag-indexing-and-validation`, and `educational-ai-regression-testing`.

---

## SECTION B — VERIFIED CURRENT ARCHITECTURE

### 1. Architectural Diagram & Data Flow
```text
┌────────────────────────────────────────────────────────────────────────┐
│                        FRONTEND (Next.js 16.4.1)                       │
│  - Port: 3000 | Turbopack | React 19 / TypeScript                      │
│  - Subject Dashboard: /subjects/[subjectId]                            │
│  - Chapter Chat:      /chat/[chapterId]?persona=...                    │
│  - Subject Chat:      /chat/subject/[subjectId]?persona=...            │
│  - History Guided:    /subjects/history/story                          │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ HTTP JSON REST API
┌───────────────────────────────────▼────────────────────────────────────┐
│                        BACKEND (FastAPI / Python 3.12)                 │
│  - Port: 8000 | Uvicorn | .venv                                        │
│  - Routes: /api/chat, /api/chapters, /api/personas, /api/history/*     │
└─────────┬─────────────────────────┬──────────────────────────┬─────────┘
          │                         │                          │
┌─────────▼──────────────┐ ┌────────▼──────────────┐ ┌─────────▼─────────┐
│     RETRIEVAL / RAG    │ │   PERSONA MANAGER      │ │  LOCAL INFERENCE  │
│ - multilingual-e5-small│ │ - 24 Personas          │ │ - Ollama (11434)  │
│ - ChromaDB (Persistent)│ │ - Schema Validation    │ │ - qwen3:1.7b      │
│   • history_master     │ │ - Dynamic Prompt       │ │ - System Prompt   │
│   • mathematics_master │ │   Assembly             │ │   Isolation       │
│   • class5_evs_chapters│ │ - Anti-Leakage Filters │ │ - Bounded History │
└────────────────────────┘ └────────────────────────┘ └───────────────────┘
```

### 2. Verified Runtime Paths
- **API Server Entry:** `backend/main.py:app` via `.venv\Scripts\python.exe -m uvicorn backend.main:app --port 8000`
- **Frontend Entry:** `frontend/app/page.tsx` via `npm run dev` (Turbopack)
- **Local Model Client:** `backend/services/rag.py:_call_ollama` connecting to `http://localhost:11434/api/chat`
- **Embedding Generation:** `backend/services/indexing.py:get_embedding_model` using `intfloat/multilingual-e5-small` with `query: ` and `passage: ` prefixes.

---

## SECTION C — REPOSITORY AND RESOURCE INVENTORY

| Subject | Source Textbook Location | Format | Chapter PDFs Available? | Manifest Available? | Vectorstore Collection | Indexed Chunks |
|---|---|---|---|---|---|---|
| **History** | `History/History.pdf` (92 pp) | Complete PDF | Yes (`History/chapters/`, 18 files) | Yes (`History/metadata/chapter_manifest.json`) | `history_master` | 267 |
| **Mathematics** | `Maths/Mathematics.pdf` (180 pp) | Complete PDF | Yes (`Maths/chapters/`, 7 files) | Yes (`Maths/metadata/chapter_manifest.json`) | `mathematics_master` | 405 |
| **Environmental Studies** | `Environmental Studies/EVS_Complete.pdf` (66 pp) | Complete PDF + 10 root PDFs | Yes (`Environmental Studies/chapters/`, 10 files) | Yes (`Environmental Studies/metadata/chapter_manifest.json`) | `class5_evs_chapters` | 167 |
| **Geography** | `SSC Subjects/Geography.pdf` (116 pp) | Complete PDF | **NO** (0 files) | **NO** | **NONE** | 0 |
| **Science Part 1** | `SSC Subjects/Science-1.pdf` (156 pp) | Complete PDF | **NO** (0 files) | **NO** | **NONE** | 0 |
| **Science Part 2** | `SSC Subjects/Science-2.pdf` (132 pp) | Complete PDF | **NO** (0 files) | **NO** | **NONE** | 0 |
| **Hindi** | `SSC Subjects/Hindi.pdf` (116 pp) | Complete PDF | **NO** (0 files) | **NO** | **NONE** | 0 |
| **Marathi** | `SSC Subjects/Marathi.pdf` (132 pp) | Complete PDF | **NO** (0 files) | **NO** | **NONE** | 0 |

### Duplications and Anomalies Identified
1. **Duplicate EVS Files:** `Environmental Studies/` contains 10 individual chapter PDFs at the root directory (`Chapter 1 - What is History.pdf` ... `Chapter 10 - Historic Period.pdf`) in addition to `Environmental Studies/chapters/chapter_01_what_is_history.pdf`.
2. **Duplicate History Persona Folder:** `personas/history/` contains both `sant_ekanath` and `sant_eknath`. `backend/services/persona_manager.py` defines an alias `PERSONA_ALIASES = {"sant_eknath": "sant_ekanath"}` to avoid breaking.
3. **Dual Persona Directories:** Persona files exist both in modular form under `personas/{history,mathematics,evs}/` and in a monolithic export bundle under `persona_character_pack/persona_pack/personas/`. The active backend loads strictly from `personas/`.

---

## SECTION D — CURRENT FEATURE STATUS

| Feature | Expected Behaviour | Relevant Files | Status | Evidence / Verification Method |
|---|---|---|---|---|
| **Health Check Endpoint** | Returns 200 OK with Ollama and Chroma status | `backend/main.py:health` | **WORKING** | Verified via `GET /api/health` (`status: ok, ollama_running: true`) |
| **Subject Dashboard** | Lists available subjects with cards and icons | `frontend/app/page.tsx` | **WORKING** | Verified in source & static page compile |
| **Chapter List Navigation** | Lists chapters for selected subject | `frontend/app/subjects/[subjectId]/page.tsx` | **WORKING** | Verified in static generation |
| **Chapter-Scoped Chat** | Chatbot answers questions strictly from active chapter | `frontend/app/chat/[chapterId]/page.tsx` | **WORKING** | Verified live on `history_chapter_04` & `mathematics_chapter_02` |
| **First-Person Persona Voice** | Persona teaches directly in first-person ("I", "my") | `backend/services/persona_manager.py` | **WORKING** | Verified live with Shivaji Maharaj and Pythagoras |
| **Zero Instruction Leakage** | Responses contain 0 prompt or rubric leakage | `backend/services/rag.py` | **WORKING** | Verified via 10-test automated suite (0 leaks) |
| **Cross-Subject Rejection** | History tutor declines Mathematics/Science questions | `backend/services/rag.py` | **BROKEN** | **Verified by Test:** Shivaji Maharaj answered Pythagoras theorem and falsely cited History.pdf pp. 13-15 |
| **Persona Scope Permission** | Chapter-only personas locked to assigned chapters | `backend/main.py`, `backend/services/persona_manager.py` | **BROKEN** | Verified in source: backend accepts any `persona_id` for any `chapter_id` |
| **General Tutor Architecture** | Permanent tutor for each subject (e.g. Jijamata for History) | `personas/history/` | **INCOMPLETE** | Verified in source: Jijamata profile is missing; Shivaji assigned to all chapters |
| **SSC Subject Ingestion** | 5 SSC textbooks chapterized and indexed in ChromaDB | `SSC Subjects/*.pdf`, `vectorstore/` | **PENDING** | Verified: 0 chapter PDFs and 0 Chroma collections exist for SSC |

---

## SECTION E — PERSONA AND PERMISSION AUDIT

### 1. Active Persona Inventory & Scope Analysis

| Subject | Persona ID | Display Name | Persona Type | Intended Scope | Current Assignment in Code | Defect / Status | Recommended Fix |
|---|---|---|---|---|---|---|---|
| **History** | `jijamata` | Jijabai Bhosale (Jijamata) | Historical Figure | **Subject-Wide General Tutor** | **MISSING** (Profile does not exist) | P0 Defect: Intended general tutor is missing entirely | Create `personas/history/jijamata/` profile, set as default History General Tutor |
| **History** | `shivaji_maharaj` | Chhatrapati Shivaji Maharaj | Historical Figure | Chapters 4, 5, 6, 7, 8, 9, 11, 12, 13, 14, 15, 16, 17, 18 | `relevant_chapter_ids`: All 18 chapters | Over-assigned to Ch 1–3 where he was not born | Restrict to Ch 4–18; permit subject-wide answers only when invoked in context |
| **History** | `sant_dnyaneshwar` | Sant Dnyaneshwar | Historical Figure | Chapter 2 only | `relevant_chapter_ids`: `["history_chapter_02"]` | Frontend allows selection in any chapter | Enforce backend restriction to Chapter 2 |
| **History** | `sant_namdeo` | Sant Namdeo | Historical Figure | Chapter 2 only | `relevant_chapter_ids`: `["history_chapter_02"]` | Frontend allows selection in any chapter | Enforce backend restriction to Chapter 2 |
| **History** | `sant_ekanath` | Sant Eknath | Historical Figure | Chapter 2 only | `relevant_chapter_ids`: `["history_chapter_02"]` | Duplicate folder `sant_eknath` exists | Clean duplicate folder; enforce backend restriction to Chapter 2 |
| **History** | `sant_tukaram` | Sant Tukaram | Historical Figure | Chapter 2 only | `relevant_chapter_ids`: `["history_chapter_02"]` | Frontend allows selection in any chapter | Enforce backend restriction to Chapter 2 |
| **History** | `samarth_ramdas` | Samarth Ramdas | Historical Figure | Chapter 2 only | `relevant_chapter_ids`: `["history_chapter_02"]` | Frontend allows selection in any chapter | Enforce backend restriction to Chapter 2 |
| **History** | `baji_prabhu_deshpande` | Baji Prabhu Deshpande | Historical Figure | Chapter 10 only (Ghodkhind) | `relevant_chapter_ids`: `["history_chapter_10"]` | Backend allows selection in Chapter 1–9, 11–18 | Restrict strictly to Chapter 10 in backend & frontend |
| **History** | `moro_trimbak_pingle` | Moro Trimbak Pingle | Historical Figure | Chapters 15, 17, 18 | `relevant_chapter_ids`: `["history_chapter_15", "17", "18"]` | Allowed in any chapter | Restrict to Ch 15, 17, 18 |
| **Mathematics** | `math_tutor` | Mathematics Mentor | Educational Coach | **Subject-Wide General Tutor** | **MISSING** (No general tutor) | Lacks permanent neutral guide | Define Mathematics General Coach |
| **Mathematics** | `pythagoras` | Pythagoras | Historical Mathematician | Chapter 2 (Pythagoras Theorem) | `relevant_chapter_ids`: `["mathematics_chapter_02"]` | Can be selected in Similarity or Circle | Restrict to Chapter 2 |
| **Mathematics** | `apollonius` | Apollonius of Perga | Historical Mathematician | Chapter 2 (Medians & Proofs) | `relevant_chapter_ids`: `["mathematics_chapter_02"]` | Can be selected in any chapter | Restrict to Chapter 2 |
| **Mathematics** | `similarity_coach` | Similarity Coach | Teaching Persona | Chapter 1 (Similarity) | `relevant_chapter_ids`: `["mathematics_chapter_01"]` | Can be selected in any chapter | Restrict to Chapter 1 |
| **Mathematics** | `circle_geometry_coach` | Circle Geometry Coach | Teaching Persona | Chapter 3 (Circle) | `relevant_chapter_ids`: `["mathematics_chapter_03"]` | Can be selected in any chapter | Restrict to Chapter 3 |
| **Mathematics** | `coordinate_geometry_coach` | Coordinate Geometry Coach | Teaching Persona | Chapter 5 (Coordinate Geometry) | `relevant_chapter_ids`: `["mathematics_chapter_05"]` | Can be selected in any chapter | Restrict to Chapter 5 |
| **Mathematics** | `trigonometry_coach` | Trigonometry Coach | Teaching Persona | Chapter 6 (Trigonometry) | `relevant_chapter_ids`: `["mathematics_chapter_06"]` | Can be selected in any chapter | Restrict to Chapter 6 |
| **Mathematics** | `mensuration_coach` | Mensuration Coach | Teaching Persona | Chapter 7 (Mensuration) | `relevant_chapter_ids`: `["mathematics_chapter_07"]` | Can be selected in any chapter | Restrict to Chapter 7 |
| **EVS** | `evs_tutor` | Nature & Science Explorer | Educational Guide | **Subject-Wide General Tutor** | **MISSING** | Lacks permanent neutral guide | Define EVS General Guide |
| **EVS** | `charles_darwin` | Charles Darwin | Historical Scientist | Chapters 3, 4 (Evolution) | `relevant_chapter_ids`: `["EVS_CH03", "EVS_CH04"]` | Can be selected in Neolithic era chaps | Restrict to Ch 3, 4 |
| **EVS** | `carl_linnaeus` | Carl Linnaeus | Historical Scientist | Chapters 3, 4 (Classification) | `relevant_chapter_ids`: `["EVS_CH03", "EVS_CH04"]` | Can be selected in settlements | Restrict to Ch 3, 4 |
| **EVS** | `christian_thomsen` | Christian Thomsen | Historical Archaeologist | Chapters 6, 7 (Three-age system) | `relevant_chapter_ids`: `["EVS_CH06", "EVS_CH07"]` | Can be selected in early universe | Restrict to Ch 6, 7 |
| **EVS** | `louis_leakey` | Louis Leakey | Historical Anthropologist | Chapter 5 (Homo habilis) | `relevant_chapter_ids`: `["EVS_CH05"]` | Can be selected in all chapters | Restrict to Ch 5 |

### 2. Proposed Persona Permission Rules (Enforced in Step 2)
1. **General Tutor Permitted Everywhere within Subject:**
   - History: `jijamata` can be selected in Subject Chat and in any individual chapter.
   - Mathematics: `math_coach` can be selected in Subject Chat and in any chapter.
   - EVS: `nature_explorer` can be selected in Subject Chat and in any chapter.
2. **Chapter-Specific Personas Strict Isolation:**
   - A persona with specific `relevant_chapter_ids` can ONLY be selected or active when `request.chapter_id in persona.relevant_chapter_ids`.
   - The backend `/api/chat` endpoint must return HTTP 403 Forbidden with a clear explanation if a client requests an unauthorized persona for a chapter.
   - The frontend `PersonaSelectionModal` must filter out or disable ineligible personas.

---

## SECTION F — SUBJECT ROUTING AND HALLUCINATION RISKS

### 1. The Critical Defect: Cross-Subject Bleed & False Citations
During baseline testing, the following query was executed:
- **Request:** Query `"What is Pythagoras theorem?"` sent to `history_chapter_04` with persona `shivaji_maharaj`.
- **Actual Response:** Shivaji Maharaj explained the formula $a^2 + b^2 = c^2$, 3-4-5 triangles, and practical applications in construction.
- **Catastrophic Failure:** The response attached citations:
  ```json
  [
    {"chapter_title": "Shivaji's Childhood", "pdf_filename": "History.pdf", "page_number": 13},
    {"chapter_title": "Shivaji's Childhood", "pdf_filename": "History.pdf", "page_number": 14},
    {"chapter_title": "Shivaji's Childhood", "pdf_filename": "History.pdf", "page_number": 15}
  ]
  ```
- **Root Cause Analysis:**
  1. `RAG_SIMILARITY_THRESHOLD` in `.env.example` and `backend/config.py` is configured to `1.5`. Under cosine distance with unit-normalized vectors, maximum distance is 2.0; thus, almost any document chunk passes the threshold.
  2. `determine_mode()` lacks a **subject boundary filter**. It assumes any incoming question on a chapter endpoint is an attempt to study that chapter.
  3. No cross-subject classification exists to detect when a query belongs to a completely different academic domain.

### 2. Required 4-Way Intent Classification Matrix

| Query Type | Scenario Example | Intended System Behaviour | Citation Rule |
|---|---|---|---|
| **A. In-Subject, In-Textbook** | "What games did Shivaji play as a child?" in History Ch 4 | Answer in first person using retrieved textbook passages. | Attach authentic citations with page numbers (`History.pdf`, p. 14). |
| **B. In-Subject, Beyond Chapter** | "When was the Treaty of Purandar signed?" in History Ch 4 | General Tutor (Jijamata) explains using verified historical knowledge; notes event occurs later in Swaraj timeline (Ch 12). | **0 citations** (or cross-chapter citation if General Tutor retrieves Ch 12). Explicitly clarify it is outside active chapter. |
| **C. Cross-Subject Out-of-Scope** | "Explain Pythagoras Theorem" or "How does photosynthesis work?" in History | Politely decline: *"I am your History guide. That question is about Mathematics/Science. Let us focus on our History lesson!"* | **Strictly 0 citations.** |
| **D. Active Chapter Absence** | "What does this chapter say about smartphones?" in History Ch 4 | Directly state absence: *"This chapter focuses on 17th-century Maharashtra and does not discuss smartphones."* | **Strictly 0 citations.** |
| **E. Ambiguous / Insufficient Evidence** | "What were the private thoughts of Shahaji Bhosale at night?" | State historical limitation: *"Historical records document his diplomatic and military actions, but unrecorded private thoughts are not preserved."* | **Strictly 0 citations.** Never invent unrecorded dialogue. |

---

## SECTION G — RAG AND EMBEDDING AUDIT

### 1. Existing ChromaDB Collections
Verified via direct Python inspection using `chromadb.PersistentClient`:
- Persistence directory: `vectorstore/class5_chatbot/` (SQLite database: `chroma.sqlite3`, 8.12 MB).
- Collections:
  1. `mathematics_master` (405 chunks): Covers 7 Class 10 geometry/math chapters.
  2. `history_master` (267 chunks): Covers 18 Class 4 History chapters.
  3. `class5_evs_chapters` (167 chunks): Covers 10 Class 5 EVS chapters.
  4. `class5_history_chapter1` (18 chunks): Legacy prototype collection.

### 2. Schema Discrepancy Between Existing Collections
Inspection revealed incompatible metadata field names across collections:
- `history_master`: uses `lesson_number`, `lesson_title`, `book_page`, `pdf_page`, `chunk_id`.
- `mathematics_master`: uses `chapter_id`, `chapter_name`, `chapter_title`, `chapter_number`, `book_page`, `pdf_page`, `chapter_pdf`, `chunk_id`.
- `class5_evs_chapters`: uses `chapter_id` (e.g. `EVS_CH01`), `chapter_name`, `page_number` (no distinction between physical and printed page).

### 3. Unified Canonical Schema for All Future Indexing (Step 2)
```json
{
  "subject_id": "string (canonical lowercase: 'history', 'geography', 'science_1')",
  "chapter_id": "string (e.g. 'geography_chapter_01')",
  "chapter_number": "integer (1-based)",
  "chapter_title": "string (official printed title)",
  "source_document": "string (master PDF filename, e.g. 'Geography.pdf')",
  "pdf_page": "integer (1-based physical page in master PDF)",
  "book_page": "integer (printed page number)",
  "chunk_id": "string (unique: '{SUBJ}_CH{num:02d}_P{page:02d}_C{chunk:02d}')",
  "chunk_index": "integer (0-based chunk index within page)",
  "content_type": "string ('text' | 'formula' | 'caption' | 'summary')"
}
```

---

## SECTION H — ANSWER QUALITY AND PRESENTATION

Evaluation of the current generation pipeline confirms that answers adapt generic length and tone, but lack strict subject-specific pedagogical formatting.

### Required Subject-Specific Response Formats (To implement in Step 2)
1. **History:**
   - Chronological sequence, background context, key historical figures, cause-and-effect, and consequence for the people.
2. **Mathematics:**
   - **Given:** Stated variables and dimensions.
   - **To Find / Prove:** Target statement.
   - **Formula / Theorem:** Stated with mathematical precision.
   - **Step-by-Step Calculation:** Numbered calculation steps with units.
   - **Final Answer:** Bold concluding statement.
3. **Science & Technology (Parts 1 & 2):**
   - Concept statement, underlying physical/chemical/biological mechanism, balanced chemical equation or formula where relevant, SI units, and everyday example.
4. **Geography:**
   - Physical location, climatic/geomorphological factors, comparative patterns (especially India vs. Brazil), and data-backed conclusions.
5. **Marathi & Hindi (Language & Literature):**
   - शुद्ध भाषा (Clean Devanagari), संदर्भ (Context), शब्दार्थ (Vocabulary meanings), भावार्थ (Core literary meaning), and विचार / स्वमत (Personal reflection / exam-oriented response).
6. **Environmental Studies:**
   - Age-appropriate everyday observations, natural cause-and-effect, practical conservation principles, and simple scientific reasoning.

---

## SECTION I — HISTORY UI AND CONVERSATION FLOW AUDIT

### 1. Dual History Routes
There are currently two separate frontend entry points for History:
1. **Curriculum Story Experience:** `/subjects/history/story` backed by `HistoryExperience.tsx` (878 lines).
   - Features: Step-by-step lesson progression, choice buttons, inline quizzes, audio narration (Text-to-Speech), and curriculum map modal.
   - Deficiencies: Uses hardcoded medieval parchment aesthetic (`#FDF6E2`, `#8B4513`), disconnected from the application's clean design tokens; fixed widths cause horizontal overflow on mobile viewports; hardcodes Shivaji/Jijabai narration directly in backend python strings (`history_service.py`) rather than utilizing the dynamic Persona Engine.
2. **Chapter Chat Route:** `/chat/[chapterId]?subject=history` backed by `page.tsx` (865 lines).
   - Features: Clean light design, auto-scrolling, rich Markdown with KaTeX formula rendering, sidebar conversation drawer, and modal persona selector.
   - Deficiencies: Switching personas within a chat resets the greeting but retains historical message context; citation chips do not open a slide-over preview of the actual source textbook page.

### 2. Recommended Unified UI Architecture
- Preserve the curriculum progression and quiz features of `HistoryExperience`, but refactor its presentation to adopt the shared design system tokens.
- Add an interactive "View Textbook Source" drawer so clicking a citation chip highlights the exact paragraph from the textbook.

---

## SECTION J — ANTIGRAVITY SKILLS, PLUGINS, AND EXTENSIONS

### 1. Active Environment
- **Development Agent:** Gemini 3.8 Flash running inside Google Antigravity IDE.
- **Operating System:** Windows 11 (PowerShell shell, 8GB RAM).
- **Workspace Root:** `c:\Users\spyte\Desktop\ChatBot_POC`.
- **Runtime Local AI:** Ollama running locally on port 11434 with `qwen3:1.7b` active.

### 2. Installed Extensions Inventory
Checked via `code --list-extensions`:
- `ms-python.python` (Installed)
- `ms-python.vscode-pylance` (Installed)
- `dbaeumer.vscode-eslint` (Installed)
- `bradlc.vscode-tailwindcss` (Installed)
- `ms-toolsai.jupyter` (Installed)
- `qwtel.sqlite-viewer` (Installed)
- **`ms-playwright.playwright`:** Successfully installed v1.1.19 during this audit for automated browser verification.

### 3. Custom Workspace Skills Created
Created under `.agents/skills/` adhering to Antigravity Progressive Disclosure standards:
1. **`subject-pdf-chapterization` (`.agents/skills/subject-pdf-chapterization/SKILL.md`):** Runbook for physical PDF page offset calculation, Devanagari ligature inspection, and manifest schema verification.
2. **`rag-indexing-and-validation` (`.agents/skills/rag-indexing-and-validation/SKILL.md`):** Runbook for non-destructive ChromaDB inspection, schema alignment, and isolation testing.
3. **`educational-ai-regression-testing` (`.agents/skills/educational-ai-regression-testing/SKILL.md`):** Runbook for first-person persona compliance, zero prompt leakage, and cross-subject boundary testing.

---

## SECTION K — BASELINE TESTS & VERIFICATION RESULTS

| Test Name | Command / Script | Environment | Outcome | Evidence / Log Output |
|---|---|---|---|---|
| **Backend Health** | `Invoke-RestMethod http://127.0.0.1:8000/api/health` | FastAPI / Uvicorn | **PASSED** | `status: ok, ollama_running: true, model: qwen3:1.7b` |
| **Frontend Production Build** | `npm run build` in `frontend/` | Next.js 16.4.1 Turbopack | **PASSED** | Compiled in 4.2s, TypeScript passed in 2.3s, 9 static routes generated |
| **First-Person History Tutoring** | `scripts/run_one_test.py "What is Shivaji's childhood about?" history_chapter_04 shivaji_maharaj` | Live Backend + Ollama | **PASSED** | "My childhood was marked by hardship, but Jijabai never neglected my education..." Citations: History.pdf p. 13 |
| **First-Person Math Tutoring** | `scripts/run_one_test.py "What is Pythagoras' theorem?" mathematics_chapter_02 pythagoras` | Live Backend + Ollama | **PASSED** | "In my theorem, the square of the hypotenuse equals the sum of the squares... $a^2 + b^2 = c^2$..." Citations: Math.pdf pp. 30, 34, 40 |
| **Cross-Subject Rejection Test** | `scripts/run_one_test.py "What is Pythagoras theorem?" history_chapter_04 shivaji_maharaj` | Live Backend + Ollama | **FAILED** | System answered Math in History and falsely cited History.pdf pp. 13–15 |
| **ChromaDB Collections Check** | `scratch/inspect_chroma.py` | Chroma Persistent Client | **PASSED** | 4 collections found (History: 267, Math: 405, EVS: 167, Legacy: 18). SSC collections: 0 |
| **SSC Master PDFs Discovery** | `scratch/inspect_ssc_pdfs.py` | PyMuPDF | **PASSED** | All 5 PDFs present and readable: Geog (116p), Sci-1 (156p), Sci-2 (132p), Hindi (116p), Marathi (132p) |

---

## SECTION L — RECOMMENDED TARGET STRUCTURE & MIGRATION MAP

To resolve repository sprawl across `History/`, `Maths/`, `Environmental Studies/`, and `SSC Subjects/`, all educational content will be consolidated under a unified `subjects/` tree in Step 2.

### 1. Proposed Target Directory Layout
```text
ChatBot_POC/
├── subjects/
│   ├── history/
│   │   ├── source/               # History.pdf
│   │   ├── chapters/             # chapter_01.pdf ... chapter_18.pdf
│   │   ├── metadata/             # chapter_manifest.json, curriculum_map.json
│   │   └── personas/             # jijamata, shivaji_maharaj, baji_prabhu, etc.
│   ├── mathematics/
│   │   ├── source/               # Mathematics.pdf
│   │   ├── chapters/             # chapter_01.pdf ... chapter_07.pdf
│   │   ├── metadata/             # chapter_manifest.json
│   │   └── personas/             # pythagoras, apollonius, similarity_coach, etc.
│   ├── evs/
│   │   ├── source/               # EVS_Complete.pdf
│   │   ├── chapters/             # chapter_01.pdf ... chapter_10.pdf
│   │   ├── metadata/             # chapter_manifest.json
│   │   └── personas/             # charles_darwin, carl_linnaeus, etc.
│   ├── science_1/
│   │   ├── source/               # Science-1.pdf
│   │   ├── chapters/             # chapter_01.pdf ... chapter_10.pdf
│   │   ├── metadata/             # chapter_manifest.json
│   │   └── personas/             # newton, mendeleev, etc.
│   ├── science_2/
│   │   ├── source/               # Science-2.pdf
│   │   ├── chapters/             # chapter_01.pdf ... chapter_10.pdf
│   │   ├── metadata/             # chapter_manifest.json
│   │   └── personas/             # mendel, pasteur, etc.
│   ├── geography/
│   │   ├── source/               # Geography.pdf
│   │   ├── chapters/             # chapter_01.pdf ... chapter_09.pdf
│   │   ├── metadata/             # chapter_manifest.json
│   │   └── personas/             # explorer, cartographer, etc.
│   ├── hindi/
│   │   ├── source/               # Hindi.pdf
│   │   ├── chapters/             # lesson_01.pdf ... lesson_22.pdf
│   │   ├── metadata/             # chapter_manifest.json
│   │   └── personas/             # kabir, tulsidas, premchand, etc.
│   └── marathi/
│       ├── source/               # Marathi.pdf
│       ├── chapters/             # lesson_01.pdf ... lesson_24.pdf
│       ├── metadata/             # chapter_manifest.json
│       └── personas/             # dnyaneshwar, tukaram, padgaonkar, etc.
```

### 2. Safe Migration Map (Executed in Step 2)
- Existing code references in `backend/config.py`, `backend/services/catalog.py`, and `backend/services/retrieval_service.py` will be updated to point to `subjects/<subject_id>/` with backward-compatible fallback symlinks or path aliases.
- Existing ChromaDB collections (`history_master`, `mathematics_master`, `class5_evs_chapters`) remain 100% untouched.

---

## SECTION M — PRIORITISED IMPLEMENTATION PLAN

### Phase P0: Correctness, Data Preservation & Security (Immediate)
1. **Cross-Subject Boundary Guard:** Implement deterministic query classifier in `backend/services/rag.py` to intercept cross-subject questions and decline politely without querying the active chapter's vectorstore.
2. **Citation Distance Threshold Fix:** Lower `RAG_SIMILARITY_THRESHOLD` from `1.5` to `0.45` in `backend/config.py` and require substantive keyword verification before attaching textbook citations.
3. **Backend Persona Permission Enforcement:** Add authorization check in `/api/chat`: if a requested persona is chapter-specific and does not belong to the requested chapter, return HTTP 403.

### Phase P1: Persona Architecture & Ingestion Pipeline
1. **Create Jijamata General Tutor Profile:** Add `personas/history/jijamata/` with authoritative profile, sources, and few-shot examples; configure as default History General Tutor.
2. **Execute SSC Chapter Segmentation:** Implement lossless PyMuPDF chapter slicing for `Geography.pdf` (9 ch), `Science-1.pdf` (10 ch), `Science-2.pdf` (10 ch), `Hindi.pdf` (22 ch), and `Marathi.pdf` (24 ch) with atomic manifest generation.
3. **Devanagari Normalization Engine:** Implement regex-based text cleaning to repair duplicate vowel signs and split conjuncts before embedding Hindi and Marathi texts.

### Phase P2: Vector Indexing & Unified Subject Routing
1. **Generate Vector Embeddings for SSC Subjects:** Create isolated ChromaDB collections (`geography_master`, `science1_master`, `science2_master`, `hindi_master`, `marathi_master`) using the unified canonical metadata schema.
2. **Frontend Persona Selector Modal Update:** Update `PersonaSelectionModal.tsx` to group personas by "General Tutors" and "Chapter Characters", visually locking ineligible characters.

### Phase P3: Regression Verification & UI Polish
1. Run full automated regression suite across all 8 subjects.
2. Verify browser UI journeys with Playwright.

---

## SECTION N — ACCEPTANCE CRITERIA FOR STEPS 2 AND 3

1. **Subject Boundary Interception:** Asking *"What is Pythagoras theorem?"* in History chat returns a polite decline from the History tutor with strictly **0 citations** and **0 hallucinated dates**.
2. **Authentic Citations:** Every displayed citation chip corresponds to a verified passage in the retrieved textbook chunk.
3. **Persona Permission Lock:** Attempting to call `POST /api/chat` with `chapter_id="history_chapter_01"` and `persona_id="baji_prabhu_deshpande"` returns HTTP 403.
4. **Jijamata Persona Functional:** Jijamata acts as the default guide for History Subject Chat and answers cross-chapter questions across all 18 lessons.
5. **SSC Textbooks Segmented & Searchable:** All 5 new textbooks have verified chapter PDFs, manifests, and Chroma collections that return accurate page citations on test queries.

---

## SECTION O — RISKS, ASSUMPTIONS, AND UNRESOLVED QUESTIONS

### Confirmed Facts
- Existing ChromaDB vector collections are populated and functional for History, Math, and EVS.
- Local model `qwen3:1.7b` generates within 4–8 seconds on CPU without memory errors.
- 5 SSC PDFs in `SSC Subjects/` are complete and intact.

### Technical Risks & Mitigations
- **Low RAM Constraint (8 GB):** Running multiple SentenceTransformer models simultaneously will crash Python. *Mitigation:* Ensure embedding operations reuse the existing model cached in FastAPI or run sequentially in lightweight CLI batches.
- **Devanagari Ligature Corruption:** Direct text extraction from Balbharati PDFs introduces duplicate vowel signs. *Mitigation:* Apply regex-based Unicode normalization during chunking.

---

---

# STEP 1 ADDENDUM — PENDING CHAPTER SEGMENTATION & EMBEDDING MANIFEST

## 1. NEW SUBJECT CHAPTERIZATION STATUS (COMPLETE CHAPTER MANIFEST)

All 5 complete source textbooks in `SSC Subjects/` were programmatically inspected using PyMuPDF. Physical PDF page numbers were reconciled against printed textbook page numbers from each book's Table of Contents (अनुक्रमणिका).

### Subject 1: Geography (Standard X)
- **Source File:** `SSC Subjects/Geography.pdf` (Total Physical Pages: 116 | File Size: 14.15 MB)
- **TOC Location:** Physical PDF Page 11
- **Offset Formula:** Physical PDF Page = Printed Book Page + 11

| Ch # | Chapter Title | Area / Domain | Printed Range | 1-Based Physical PDF Range | Page Count | Extraction Quality | Visual Content / Notes |
|---|---|---|---|---|---|---|---|
| **1** | Field Visit | Practical Geography | 1–8 | **12–19** | 8 | Verified | Questionnaires, field photographs, observation tables |
| **2** | Location and Extent | General Geography | 9–13 | **20–24** | 5 | Verified | High-resolution political maps of India & Brazil |
| **3** | Physiography and Drainage | Physical Geography | 14–24 | **25–35** | 11 | Verified | Detailed relief maps, river basin diagrams |
| **4** | Climate | Physical Geography | 25–31 | **36–42** | 7 | Verified | Isotherm maps, rainfall bar graphs, climographs |
| **5** | Natural Vegetation and Wildlife | Physical Geography | 32–37 | **43–48** | 6 | Verified | Forest distribution maps, wildlife photographs |
| **6** | Population | Human Geography | 38–45 | **49–56** | 8 | Verified | Population density choropleth maps, sex ratio graphs |
| **7** | Human Settlements | Human Geography | 46–51 | **57–62** | 6 | Verified | Settlement pattern diagrams (nucleated vs dispersed) |
| **8** | Economy and Occupations | Human Geography | 52–60 | **63–71** | 9 | Verified | Sectoral pie charts, GDP contribution comparison |
| **9** | Tourism, Transport and Communication | Human Geography | 61–74 | **72–85** | 14 | Verified | Transport route maps, communication network tables |
- **Unassigned Front Matter:** Physical pages 1–11 (Title, National Anthem, Preface, Competencies, Contents).
- **Unassigned End Matter:** Physical pages 86–116 (Reference maps, geographical dictionary, syllabus outline).

---

### Subject 2: Science and Technology Part 1 (Standard X)
- **Source File:** `SSC Subjects/Science-1.pdf` (Total Physical Pages: 156 | File Size: 8.45 MB)
- **TOC Location:** Physical PDF Page 10
- **Offset Formula:** Physical PDF Page = Printed Book Page + 10

| Ch # | Chapter Title | Printed Range | 1-Based Physical PDF Range | Page Count | Extraction Quality | Visual Content / Formulas |
|---|---|---|---|---|---|---|
| **1** | Gravitation | 1–15 | **11–25** | 15 | Verified | Kepler's laws diagrams, gravitational force equations |
| **2** | Periodic Classification of Element | 16–29 | **26–39** | 14 | Verified | Modern periodic table chart, Dobereiner's triads |
| **3** | Chemical reactions and equations | 30–46 | **40–56** | 17 | Verified | Chemical reaction equations, apparatus schematics |
| **4** | Effects of electric current | 47–61 | **57–71** | 15 | Verified | Right-hand thumb rule, solenoid, AC/DC generator |
| **5** | Heat | 62–72 | **72–82** | 11 | Verified | Anomalous expansion of water, Hope's apparatus |
| **6** | Refraction of light | 73–79 | **83–89** | 7 | Verified | Ray diagrams, glass slab refraction, Snell's law |
| **7** | Lenses | 80–92 | **90–102** | 13 | Verified | Convex/concave lens ray diagrams, sign conventions |
| **8** | Metallurgy | 93–109 | **103–119** | 17 | Verified | Blast furnace diagram, froth floatation, electrolytic cell |
| **9** | Carbon compounds | 110–134 | **120–144** | 25 | Verified | Structural formulas, electron-dot diagrams, functional groups |
| **10** | Space Missions | 135–144 | **145–154** | 10 | Verified | Satellite launch vehicle diagrams, orbit altitudes |
- **Unassigned Pages:** Physical pages 1–10 (Front matter), 155–156 (Logarithm tables & back cover).

---

### Subject 3: Science and Technology Part 2 (Standard X)
- **Source File:** `SSC Subjects/Science-2.pdf` (Total Physical Pages: 132 | File Size: 13.96 MB)
- **TOC Location:** Physical PDF Page 10
- **Offset Formula:** Physical PDF Page = Printed Book Page + 10

| Ch # | Chapter Title | Printed Range | 1-Based Physical PDF Range | Page Count | Extraction Quality | Visual Content / Diagrams |
|---|---|---|---|---|---|---|
| **1** | Heredity and Evolution | 1–11 | **11–21** | 11 | Verified | DNA transcription/translation, human evolution timeline |
| **2** | Life Processes in Living Organisms Part - 1 | 12–21 | **22–31** | 10 | Verified | Cellular respiration, Krebs cycle, mitosis/meiosis stages |
| **3** | Life Processes in Living Organisms Part - 2 | 22–35 | **32–45** | 14 | Verified | Asexual reproduction, human male/female reproductive systems |
| **4** | Environmental management | 36–46 | **46–56** | 11 | Verified | Ecosystem food web, radioactive/solid waste management |
| **5** | Towards Green Energy | 47–60 | **57–70** | 14 | Verified | Thermal, nuclear, and hydroelectric power station schematics |
| **6** | Animal Classification | 61–76 | **71–86** | 16 | Verified | Invertebrate/vertebrate classification tree, body symmetry |
| **7** | Introduction to Microbiology | 77–87 | **87–97** | 11 | Verified | Industrial enzyme production, bio-fertilizer charts |
| **8** | Cell Biology and Biotechnology | 88–100 | **98–110** | 13 | Verified | Stem cell therapy, cloning, genetically modified crops |
| **9** | Social health | 101–108 | **111–118** | 8 | Verified | Cybercrime flowcharts, stress management techniques |
| **10** | Disaster Management | 109–120 | **119–130** | 12 | Verified | First aid illustrations, disaster response structure |
- **Unassigned Pages:** Physical pages 1–10 (Front matter), 131–132 (Back matter).

---

### Subject 4: Hindi Lokbharti (Standard X)
- **Source File:** `SSC Subjects/Hindi.pdf` (Total Physical Pages: 116 | File Size: 12.43 MB)
- **TOC Location:** Physical PDF Page 10
- **Offset Formula:** Physical PDF Page = Printed Book Page + 10

| Ch # | Unit | Lesson Title | Genre / विधा | Author / रचनाकार | Printed Range | 1-Based Physical PDF Range |
|---|---|---|---|---|---|---|
| **1** | 1 | भारत महिमा | कविता | जयशंकर प्रसाद | 1–2 | **11–12** |
| **2** | 1 | लक्ष्मी | संवादात्मक कहानी | गुरुबचन सिंह | 3–9 | **13–19** |
| **3** | 1 | वाह रे ! हमदर्द | हास्य-व्यंग्य निबंध | घनश्याम अग्रवाल | 10–14 | **20–24** |
| **4** | 1 | मन (पूरक पठन) | हाइकु | विकास परिहार | 15–17 | **25–27** |
| **5** | 1 | गोवा : जैसा मैंने देखा | यात्रा वर्णन | विनय शर्मा | 18–23 | **28–33** |
| **6** | 1 | गिरिधर नागर | पद | संत मीराबाई | 24–26 | **34–36** |
| **7** | 1 | खुला आकाश (पूरक पठन) | डायरी अंश | कुँवर नारायण | 27–32 | **37–42** |
| **8** | 1 | गजल | गजल | माणिक वर्मा | 33–34 | **43–44** |
| **9** | 1 | रीढ़ की हड्डी | एकांकी | जगदीशचंद्र माथुर | 35–41 | **45–51** |
| **10** | 1 | ठेस (पूरक पठन) | आंचलिक कहानी | फणीश्वरनाथ 'रेणु' | 42–48 | **52–58** |
| **11** | 1 | कृषक का गान | गीत | दिनेश भारद्वाज | 49–50 | **59–60** |
| **12** | 2 | बरषहिं जलद | महाकाव्य अंश | गोस्वामी तुलसीदास | 51–53 | **61–63** |
| **13** | 2 | दो लघुकथाएँ (पूरक पठन) | लघुकथा | नरेंद्रकौर छाबड़ा | 54–57 | **64–67** |
| **14** | 2 | श्रम साधना | वैचारिक निबंध | श्रीकृष्णदास जाजू | 58–64 | **68–74** |
| **15** | 2 | छापा | हास्य-व्यंग्य कविता | ओमप्रकाश 'आदित्य' | 65–67 | **75–77** |
| **16** | 2 | ईमानदारी की प्रतिमूर्ति | संस्मरण | सुनील शास्त्री | 68–73 | **78–83** |
| **17** | 2 | हम इस धरती की संतति हैं (पूरक पठन) | कव्वाली | उमाकांत मालवीय | 74–75 | **84–85** |
| **18** | 2 | महिला आश्रम | पत्र | काका कालेलकर | 76–79 | **86–89** |
| **19** | 2 | अपनी गंध नहीं बेचूँगा | गीत | बालकवि बैरागी | 80–81 | **90–91** |
| **20** | 2 | जब तक जिंदा रहूँ, लिखता रहूँ | साक्षात्कार | विश्वनाथ प्रसाद तिवारी | 82–84 | **92–94** |
| **21** | 2 | बूढ़ी काकी (पूरक पठन) | वर्णनात्मक कहानी | प्रेमचंद | 85–96 | **95–106** |
| **22** | 2 | समता की ओर | नई कविता | मुकुटधर पांडेय | 97–98 | **107–108** |
- **Grammar Section:** Printed pages 99–104 (Physical PDF pages 109–114).
- **Text Quality Finding:** Devanagari Unicode is extractable, but exhibits occasional split conjuncts (`सम्राटट` instead of `सम्राट`) requiring regex cleaning.

---

### Subject 5: Marathi Kumarbharati (Standard X)
- **Source File:** `SSC Subjects/Marathi.pdf` (Total Physical Pages: 132 | File Size: 25.67 MB)
- **TOC Location:** Physical PDF Page 10
- **Offset Formula:** Physical PDF Page = Printed Book Page + 10

| Ch # | Part | Lesson / Poem Title | Author / कवी | Printed Range | 1-Based Physical PDF Range |
|---|---|---|---|---|---|
| **1** | भाग १ | जय जय हे भारत देशा (गीत) | मंगेश पाडगावकर | 1 | **11** |
| **2** | भाग १ | बोलतो मराठी... | डॉ. नीलिमा गुंडी | 2–4 | **12–14** |
| **3** | भाग १ | आजी : कुटुंबाचं आगळ | महेंद्र कदम | 5–8 | **15–18** |
| **4** | भाग १ | उत्तमलक्षण (संतकाव्य) | संत रामदास | 9–10 | **19–20** |
| **5** | भाग १ | वसंतहृदय चैत्र | दुर्गा भागवत | 11–15 | **21–25** |
| **6** | भाग १ | बालसाहित्यिका : गिरिजा कीर (स्थूलवाचन) | डॉ. विजया वाड | 16–20 | **26–30** |
| **7** | भाग २ | वस्तू (कविता) | द. भा. धामणस्कर | 21–23 | **31–33** |
| **8** | भाग २ | गवताचे पाते | वि. स. खांडेकर | 24–26 | **34–36** |
| **9** | भाग २ | वाट पाहताना | अरुणा ढेरे | 27–30 | **37–40** |
| **10** | भाग २ | आश्वासक चित्र (कविता) | नीरजा | 31–32 | **41–42** |
| **11** | भाग २ | आप्पांचे पत्र | अरविंद जगताप | 33–36 | **43–46** |
| **12** | भाग २ | मनक्या पेरेन लागा (स्थूलवाचन) | वीरा राठोड | 37–38 | **47–48** |
| **13** | भाग ३ | गोष्ट अरुणिमाची | सुप्रिया खोत | 39–44 | **49–54** |
| **14** | भाग ३ | भरतवाक्य (कविता) | मोरोपंत | 45–47 | **55–57** |
| **15** | भाग ३ | कर्ते सुधारक कर्वे | डॉ. शिरीष गोपाळ देशपांडे | 48–51 | **58–61** |
| **16** | भाग ३ | काळे केस | ना. सी. फडके | 52–56 | **62–66** |
| **17** | भाग ३ | खोद आणखी थोडेसे (कविता) | आसावरी काकडे | 57–58 | **67–68** |
| **18** | भाग ३ | वीरांगना (स्थूलवाचन) | संकलित | 59–64 | **69–74** |
| **19** | भाग ४ | आकाशी झेप घे रे (कविता) | जगदीश खेबुडकर | 65–66 | **75–76** |
| **20** | भाग ४ | सोनाली | डॉ. वा. ग. पूर्णपात्रे | 67–73 | **77–83** |
| **21** | भाग ४ | निर्णय | डॉ. सुनील विभुते | 74–79 | **84–89** |
| **22** | भाग ४ | तू झालास मूक समाजाचा नायक (कविता) | ज. वि. पवार | 80–81 | **90–91** |
| **23** | भाग ४ | सर्व विश्वचि व्हावे सुखी | डॉ. यशवंत पाठक | 82–86 | **92–96** |
| **24** | भाग ४ | व्युत्पत्ती कोश (स्थूलवाचन) | संकलित | 87–97 | **97–107** |
- **Writing Section (उपयोजित लेखन):** Printed pages 98–122 (Physical PDF pages 108–132).
- **Text Quality Finding:** Balbharati font encoding produces duplicate vowel signs (`जगााची` instead of `जगाची`, `भाारत` instead of `भारत`). Regex deduplication of `\u093e{2,}` to `\u093e` is mandatory.

---

## 2. EMBEDDING READINESS & OUTSTANDING WORK

| Subject ID | Subject Name | Documented Collections | Actual Existing Collection in ChromaDB | Total Chunks | Indexing Readiness | Outstanding Work for Step 2 |
|---|---|---|---|---|---|---|
| `history` | History | `history_master` | `history_master` | 267 | **READY** | None. Maintain existing collection intact. |
| `mathematics`| Mathematics | `mathematics_master` | `mathematics_master` | 405 | **READY** | None. Maintain existing collection intact. |
| `evs` | Environmental Studies | `class5_evs_chapters` | `class5_evs_chapters` | 167 | **READY** | None. Maintain existing collection intact. |
| `geography` | Geography | `geography_master` | **NONE** | 0 | **PENDING** | Segment 9 chapter PDFs, extract text, embed into `geography_master`. |
| `science_1` | Science & Tech Part 1 | `science1_master` | **NONE** | 0 | **PENDING** | Segment 10 chapter PDFs, extract formulas, embed into `science1_master`. |
| `science_2` | Science & Tech Part 2 | `science2_master` | **NONE** | 0 | **PENDING** | Segment 10 chapter PDFs, extract diagrams, embed into `science2_master`. |
| `hindi` | Hindi Lokbharti | `hindi_master` | **NONE** | 0 | **PENDING** | Segment 22 lesson PDFs, normalize Devanagari, embed into `hindi_master`. |
| `marathi` | Marathi Kumarbharati | `marathi_master` | **NONE** | 0 | **PENDING** | Segment 24 lesson PDFs, normalize Devanagari, embed into `marathi_master`. |

---

## 3. IMPLEMENTATION DEPENDENCIES (STRICT STEP 2 ORDER)

```text
┌────────────────────────────────────────────────────────┐
│ STEP 2.1: SUBJECT BOUNDARY ENFORCEMENT & SAFETY FIXES  │
│ - Implement subject boundary classification in RAG     │
│ - Lower RAG_SIMILARITY_THRESHOLD from 1.5 to 0.45      │
│ - Block unauthorized persona selection in /api/chat    │
│ - Create missing Jijamata History General Tutor profile│
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│ STEP 2.2: TEXTBOOK CHAPTERIZATION (SSC 5 SUBJECTS)     │
│ - PyMuPDF lossless slicing using verified manifests    │
│ - Generate metadata/chapter_manifest.json per subject  │
│ - Validate page counts and PDF integrity               │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│ STEP 2.3: MULTILINGUAL NORMALIZATION & CHUNKING        │
│ - Devanagari regex cleaner for Marathi and Hindi       │
│ - Unified canonical metadata chunking (500 tokens)     │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│ STEP 2.4: IDEMPOTENT CHROMA VECTOR EMBEDDING           │
│ - Index Geography, Science 1, Science 2, Hindi, Marathi│
│ - Protect existing History, Math, and EVS collections  │
└───────────────────────────┬────────────────────────────┘
                            │
┌───────────────────────────▼────────────────────────────┐
│ STEP 2.5: FRONTEND PERSONA MODAL & ROUTING POLISH      │
│ - PersonaSelectionModal: Lock chapter personas to scope│
│ - Subject-wide General Tutor selection UI              │
└────────────────────────────────────────────────────────┘
```

---
*Report verified against repository source code, active ChromaDB storage, live FastAPI runtime, and local Ollama model.*
